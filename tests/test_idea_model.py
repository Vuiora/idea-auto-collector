"""Exercise daily discovery against simulated Responses API results, offline."""

import io
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from idea_collector.config import CATEGORIES, TOPICS
from idea_collector.model import discover, public_model_config, validate_openrouter_key

CONTEXT = {"today": "2026-01-05", "topics": ["技术研究"], "titles": ["自动化流程"]}
IDEA = {
    "title": "流程回放",
    "detail": "在离线环境回放流程，比较重复步骤的变化。",
    "query": "workflow automation",
    "category": "技术研究",
    "source_url": "https://example.org/release/1",
    "source_date": "2025-12-23",
}


def response(ideas, urls=(), citations=()):
    search = {
        "type": "web_search_call",
        "status": "completed",
        "action": {
            "type": "search",
            "sources": [{"type": "url", "url": url} for url in urls],
        },
    }
    output = {
        "type": "output_text",
        "text": json.dumps({"ideas": ideas}),
        "annotations": [{"type": "url_citation", "url": url} for url in citations],
    }
    message = {"type": "message", "content": [output]}
    return {"status": "completed", "output": [search, message]}


@patch.dict(os.environ, {}, clear=True)
class ModelSetupTests(unittest.TestCase):
    @patch("idea_collector.model._router_profile", return_value=None)
    def test_status_matches_manual_collection_without_returning_secrets(self, profile):
        self.assertFalse(public_model_config()["configured"])
        os.environ["OPENAI_API_KEY"] = "other-provider"
        self.assertEqual(
            public_model_config(),
            dict(configured=True, openrouter_configured=False, session=False),
        )
        expected = dict(configured=True, openrouter_configured=True, session=False)
        for name in ("OPENAI_API_KEY", "OPENROUTER_API_KEY"):
            with patch.dict(os.environ, {name: "sk-or-test"}):
                self.assertEqual(public_model_config(), expected)
        profile.return_value = ("sk-or-profile", "openai/example", "low")
        self.assertEqual(public_model_config(), expected)
        profile.side_effect = RuntimeError("Bad profile")
        self.assertFalse(public_model_config()["configured"])
        self.assertEqual(public_model_config("sk-or-temporary"), dict(expected, session=True))

    @patch("idea_collector.model.urlopen")
    def test_validation_is_local_and_keeps_keys_out_of_environment(self, send):
        key = "sk-or-v1-" + "a0" * 32
        self.assertEqual(validate_openrouter_key(f"  {key}\n"), key)
        for invalid in (
            None, 7, {}, " ", "sk-or-", "sk-invalid", "sk-or-" + "x" * 510,
            "sk-or-a b", "sk-or-x\ny", "sk-or-abc\x00", "sk-or-密钥",
            key[:-1], key + "0", key[:-1] + "z", "OPENROUTER_API_KEY=" + key,
        ):
            with self.subTest(value=invalid), self.assertRaisesRegex(ValueError, "完整密钥"):
                validate_openrouter_key(invalid)
        os.environ["OPENAI_BASE_URL"] = "https://api.openai.com/v1"
        with self.assertRaisesRegex(ValueError, "OPENAI_BASE_URL"):
            validate_openrouter_key(key)
        self.assertNotIn("OPENROUTER_API_KEY", os.environ)
        send.assert_not_called()


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            OPENAI_API_KEY="test-key",
            OPENROUTER_API_KEY="",
            OPENAI_BASE_URL="",
            IDEA_COLLECTOR_MODEL="test",
            IDEA_COLLECTOR_REASONING="",
        )
        env.start()
        self.addCleanup(env.stop)
        opener = patch("idea_collector.model.urlopen")
        self.open = opener.start()
        self.addCleanup(opener.stop)

    def run_response(self, data, **extra):
        self.open.return_value = io.BytesIO(json.dumps(data).encode())
        return discover(dict(CONTEXT, private_notes="local only", **extra))

    def test_source_or_inline_citation_from_completed_search_is_required(self):
        link = IDEA["source_url"]
        new = dict(
            IDEA, title="回放误差检查", source_url=link + "2", source_date="2026-01-05"
        )
        fabricated = dict(IDEA, title="未引用的建议", source_url=link + "3")
        data = response([fabricated, new, IDEA], [link], [new["source_url"]])
        self.assertEqual(self.run_response(data), [new, IDEA])
        req = self.open.call_args.args[0]
        payload = json.loads(req.data)
        self.assertEqual(req.full_url, "https://api.openai.com/v1/responses")
        self.assertNotIn("Authorization", req.headers)
        self.assertEqual(req.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(payload["model"], "test")
        self.assertEqual(payload["tool_choice"], "required")
        self.assertEqual(
            payload["tools"], [{"type": "web_search", "external_web_access": True}]
        )
        self.assertIn("web_search_call.action.sources", payload["include"])
        self.assertFalse(payload["store"])
        self.assertEqual(json.loads(payload["input"]), CONTEXT)
        self.assertNotIn(b"test-key", req.data)
        data["output"][0]["status"] = "failed"
        with self.assertRaisesRegex(RuntimeError, "联网搜索"):
            self.run_response(data)

    @patch.dict(os.environ, OPENAI_API_KEY="sk-or-test")
    def test_router_joins_answer_parts_without_losing_spaces_or_citations(self):
        data = response([IDEA], citations=[IDEA["source_url"]])
        data["output"].insert(0, {
            "type": "message",
            "content": [{"type": "output_text", "text": "Looking for updates."}],
        })
        parts = data["output"][-1]["content"]
        text = parts[0]["text"]
        split = text.index("workflow ") + len("workflow ")
        parts[0]["text"] = text[:split]
        parts.append({"type": "output_text", "text": text[split:]})
        self.assertEqual(self.run_response(data, round=2), [IDEA])
        parts[0]["annotations"].clear()
        self.assertEqual(self.run_response(data, round=3), [])

    def test_rejects_old_future_or_invalid_evidence(self):
        for change in (
            {"source_date": "2025-12-22"},
            {"source_date": "2026-01-06"},
            {"source_date": "2025-12-32"},
            {"source_date": "20260105"},
            {"source_url": "http://example.org"},
            {"source_url": "https://trusted.org@example.org"},
            {"source_url": "javascript:alert(1)"},
            {"title": "自动化 流程！"},
            {"title": "___"},
            {"title": "长" * 61},
            {"detail": "长" * 501},
            {"query": "workflow"},
            {"query": "12 34"},
            {"query": "workflow automation NOT fork"},
            {"category": "未分类"},
        ):
            with self.subTest(change=change):
                item = dict(IDEA, **change)
                data = response([item], [item["source_url"]])
                self.assertEqual(self.run_response(data), [])

    def test_known_commit_cannot_be_redated_by_model(self):
        link = IDEA["source_url"]
        event = dict(kind="commit", url=link, at="2021-07-16")
        data = response([IDEA], [link])
        self.assertEqual(self.run_response(data, recent=[event]), [])
        event["at"] = IDEA["source_date"]
        self.assertEqual(self.run_response(data, recent=[event]), [IDEA])

    def test_duplicate_sources_and_titles_do_not_count_toward_three(self):
        ideas = [
            dict(IDEA, title=f"测试 {i}", source_url=f"https://example.org/{i}")
            for i in range(5)
        ]
        duplicate = dict(ideas[1], title=ideas[0]["title"])
        reused = dict(ideas[0], title="重复链接")
        batch = [ideas[0], duplicate, reused, *ideas[1:]]
        data = response(batch, [item["source_url"] for item in ideas])
        self.assertEqual(self.run_response(data), ideas[:3])

    def test_empty_search_and_bad_response_differ(self):
        self.assertEqual(self.run_response(response([])), [])
        for result in (
            response({}),
            {},
            {"status": "incomplete"},
            {"status": "completed"},
        ):
            with self.assertRaises(RuntimeError):
                self.run_response(result)

    def test_connection_errors_do_not_disclose_credentials(self):
        for error in (
            TimeoutError("test-key"),
            HTTPError("", 401, "test-key", {}, None),
        ):
            self.open.side_effect = error
            with self.assertRaises(RuntimeError) as caught:
                discover(CONTEXT)
            self.assertNotIn("test-key", str(caught.exception))

    def test_missing_key_does_not_make_a_request(self):
        with patch.dict(os.environ, OPENAI_API_KEY=" "):
            with self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
                discover(CONTEXT)
        self.open.assert_not_called()

    @patch("idea_collector.model._router_profile", return_value=("sk-or-test", "openai/gpt-6.3-astra", "low"))
    def test_manual_search_uses_router_profile_and_round(self, profile):
        self.open.return_value = io.BytesIO(json.dumps(response([])).encode())
        self.assertEqual(discover(dict(CONTEXT, round=2), manual=True), [])
        req = self.open.call_args.args[0]
        payload = json.loads(req.data)
        self.assertEqual(req.full_url, "https://openrouter.ai/api/v1/responses")
        self.assertEqual(payload["reasoning"], {"effort": "low"})
        self.assertEqual(payload["model"], "openai/gpt-6.3-astra")
        self.assertIn("第 2 轮", payload["instructions"])
        self.assertNotIn("sk-or-test", str(payload))

    @patch("idea_collector.model._router_profile")
    def test_dashboard_key_overrides_profile_for_manual_discovery_only(self, profile):
        self.open.return_value = io.BytesIO(json.dumps(response([])).encode())
        discover(CONTEXT, manual=True, router_key="sk-or-dashboard")
        request = self.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://openrouter.ai/api/v1/responses")
        self.assertEqual(request.get_header("Authorization"), "Bearer sk-or-dashboard")
        self.assertNotIn(b"sk-or-dashboard", request.data)
        self.run_response(response([]))
        self.assertEqual(self.open.call_args.args[0].get_header("Authorization"), "Bearer test-key")
        profile.assert_not_called()

    def test_defaults_and_private_titles(self):
        duplicate = dict(IDEA, title="未发布的标题")
        data = response([duplicate], [IDEA["source_url"]])
        for key in ("test-key", "sk-or-test"):
            with patch.dict(os.environ, OPENAI_API_KEY=key, IDEA_COLLECTOR_MODEL=""):
                self.assertEqual(
                    self.run_response(
                        data, topics=[], titles=["未发布的标题"], public_titles=["公开"]
                    ),
                    [],
                )
                payload = json.loads(self.open.call_args.args[0].data)
                self.assertEqual(json.loads(payload["input"])["titles"], ["公开"])
                self.assertNotIn("未发布的标题", str(payload))
                for term in (*TOPICS, *CATEGORIES):
                    self.assertIn(term, payload["instructions"])
                if key.startswith("sk-or-"):
                    self.assertEqual(payload["model"], "openai/gpt-6.3-astra")
                    self.assertEqual(payload["reasoning"], {"effort": "low"})
                else:
                    self.assertEqual(payload["model"], "gpt-5.4-mini")
                    self.assertNotIn("reasoning", payload)

    @patch.dict(os.environ, OPENROUTER_API_KEY="sk-or-test", IDEA_COLLECTOR_MODEL="")
    def test_router_environment_key_takes_precedence(self):
        self.run_response(response([]))
        request = self.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://openrouter.ai/api/v1/responses")
        self.assertEqual(request.get_header("Authorization"), "Bearer sk-or-test")
        payload = json.loads(request.data)
        self.assertEqual(payload["model"], "openai/gpt-6.3-astra")
        self.assertEqual(payload["reasoning"], {"effort": "low"})

    def test_endpoint_must_match_credential_before_network_access(self):
        for key, endpoint in (
            ("test-key", "https://openrouter.ai/api/v1"),
            ("test-key", "https://api.openai.com.example.org/v1"),
            ("sk-or-test", "https://api.openai.com/v1"),
            ("sk-or-test", "http://openrouter.ai/api/v1"),
            ("sk-or-test", "https://openrouter.ai@example.org/api/v1"),
            ("sk-or-test", "https://openrouter.ai/api/v1?redirect=1"),
        ):
            with (
                self.subTest(endpoint=endpoint),
                patch.dict(os.environ, OPENAI_API_KEY=key, OPENAI_BASE_URL=endpoint),
                self.assertRaisesRegex(RuntimeError, "OPENAI_BASE_URL"),
            ):
                discover(CONTEXT)
        self.open.assert_not_called()

    @patch.dict(os.environ, OPENAI_API_KEY="sk-or-test")
    def test_router_search_and_usage_require_citations(self):
        link = IDEA["source_url"]
        unrelated = dict(IDEA, title="缺少证据", source_url=link + "2")
        data = response([unrelated, IDEA], citations=[link])
        data["output"][0] = {"type": "openrouter:web_search", "status": "completed"}
        self.assertEqual(self.run_response(data), [IDEA])
        req = self.open.call_args.args[0]
        self.assertEqual(req.full_url, "https://openrouter.ai/api/v1/responses")
        self.assertNotIn("Authorization", req.headers)
        self.assertNotIn(b"sk-or-", req.data)
        payload = json.loads(req.data)
        self.assertEqual(payload["tools"][0]["type"], "openrouter:web_search")
        self.assertNotIn("include", payload)
        self.assertNotIn("tool_choice", payload)
        self.assertEqual(payload["model"], "openai/test")
        data["output"].pop(0)
        with self.assertRaisesRegex(RuntimeError, "联网搜索"):
            self.run_response(data)
        data["usage"] = {"server_tool_use_details": {"web_search_requests": 1}}
        with patch.dict(
            os.environ,
            OPENAI_BASE_URL="https://openrouter.ai/api/v1/",
            IDEA_COLLECTOR_MODEL="vendor/model",
        ):
            self.assertEqual(self.run_response(data), [IDEA])
            payload = json.loads(self.open.call_args.args[0].data)
            self.assertEqual(payload["model"], "vendor/model")

    @patch.dict(os.environ, OPENAI_API_KEY="sk-or-test")
    def test_router_references_require_a_recent_dated_permalink_and_live_search(self):
        link = "https://github.com/example/tool/commit/" + "b" * 40
        homepage = "https://github.com/example/tool/releases"
        event = dict(at=IDEA["source_date"], kind="commit", url=link)
        recent = [
            dict(event, url=homepage),
            dict(event, at="2021-01-01", url=link[:-1] + "d"),
            event,
        ]
        data = response(
            [
                dict(IDEA, source_url=homepage),
                dict(IDEA, source_url="G0", source_date=CONTEXT["today"]),
                dict(IDEA, source_url="G0"),
            ],
            citations=[homepage],
        )
        self.assertEqual(
            self.run_response(data, recent=recent), [dict(IDEA, source_url=link)]
        )
        payload = json.loads(self.open.call_args.args[0].data)
        self.assertEqual(
            json.loads(payload["input"])["recent"], [dict(event, ref="G0")]
        )
        data["output"][0]["status"] = "failed"
        with self.assertRaisesRegex(RuntimeError, "联网搜索"):
            self.run_response(data, recent=recent)

    @patch.dict(os.environ, OPENAI_API_KEY="sk-or-test")
    def test_router_quota_failure_is_sanitized(self):
        self.open.side_effect = HTTPError("", 402, "sk-or-test", {}, None)
        with self.assertRaisesRegex(RuntimeError, "OpenRouter.*额度") as caught:
            discover(CONTEXT)
        self.assertNotIn("sk-or-test", str(caught.exception))

    def test_custom_topics_and_categories_are_forwarded_and_validated(self):
        item = dict(IDEA, category="产品研究")
        data = response([item], [item["source_url"]])
        context = dict(
            CONTEXT,
            topics=["边缘计算", "数据分析"],
            categories=["产品研究", "部署运维"],
        )
        self.open.return_value = io.BytesIO(json.dumps(data).encode())
        self.assertEqual(discover(context), [item])
        payload = json.loads(self.open.call_args.args[0].data)
        self.assertIn("边缘计算", payload["instructions"])
        self.assertIn("产品研究", payload["instructions"])
        self.assertEqual(json.loads(payload["input"]), context)

        invalid = dict(context, categories=["产品研究", "产品研究"])
        with self.assertRaisesRegex(RuntimeError, "研究类别"):
            discover(invalid)
