"""Exercise daily discovery against simulated Responses API results, offline.

Adapted from Tianshu for Idea Auto Collector.
"""

import io
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from idea_collector.model import discover

CONTEXT = {"today": "2026-01-05", "topics": ["仿真验证"], "titles": ["PX4 离线巡检"]}
IDEA = {
    "title": "多机巡检航线回放",
    "detail": "在仿真环境中回放航线，比较重复覆盖面积的变化。",
    "query": "drone mission simulation",
    "category": "仿真验证",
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


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ, OPENAI_API_KEY="test-key", IDEA_COLLECTOR_MODEL="test"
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

    def test_rejects_old_future_or_invalid_evidence(self):
        for change in (
            {"source_date": "2025-12-22"},
            {"source_date": "2026-01-06"},
            {"source_date": "2025-12-32"},
            {"source_date": "20260105"},
            {"source_url": "http://example.org"},
            {"source_url": "https://trusted.org@example.org"},
            {"source_url": "javascript:alert(1)"},
            {"title": "PX4离线 巡检！"},
            {"title": "___"},
            {"title": "长" * 61},
            {"detail": "长" * 501},
            {"query": "drone"},
            {"query": "12 34"},
            {"query": "drone mission NOT fork"},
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

    def test_custom_topics_and_categories_are_forwarded_and_validated(self):
        item = dict(IDEA, category="硬件研究")
        data = response([item], [item["source_url"]])
        context = dict(
            CONTEXT,
            topics=["水下机器人", "边缘视觉"],
            categories=["硬件研究", "部署运维"],
        )
        self.open.return_value = io.BytesIO(json.dumps(data).encode())
        self.assertEqual(discover(context), [item])
        payload = json.loads(self.open.call_args.args[0].data)
        self.assertIn("水下机器人", payload["instructions"])
        self.assertIn("硬件研究", payload["instructions"])
        self.assertEqual(json.loads(payload["input"]), context)

        invalid = dict(context, categories=["硬件研究", "硬件研究"])
        with self.assertRaisesRegex(RuntimeError, "研究类别"):
            discover(invalid)
