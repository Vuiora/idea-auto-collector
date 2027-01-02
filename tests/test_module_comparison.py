import json
import os
import unittest
from unittest.mock import patch

from idea_collector.model import analyze_modules


def reply(data):
    content = {"type": "output_text", "text": json.dumps(data)}
    return {
        "status": "completed",
        "output": [{"type": "message", "content": [content]}],
    }


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(
            provider="OpenRouter",
            brief="跟踪灵感",
            modules=[dict(name="看板", terms=["kanban"])],
            projects=["demo/test"],
        )
        self.projects = [
            dict(
                full_name="demo/test",
                description="raw project",
                events=[],
                ideas=["secret"],
            )
        ]
        self.summary = dict(
            local="追踪进展。", projects=[dict(id=0, summary="管理任务。")]
        )
        profile = patch(
            "idea_collector.model._router_profile",
            return_value=("sk-or-test", "openai/gpt-6.3-astra", "low"),
        )
        profile.start()
        self.addCleanup(profile.stop)

    @patch("idea_collector.model._responses")
    def test_summary_then_comparison(self, send):
        send.side_effect = [
            reply(self.summary),
            reply(dict(results=[dict(id=0, level=2, reason="任务跟踪", matches=[])])),
        ]
        result = analyze_modules(self.data, self.projects)
        self.assertEqual(result["comparisons"]["demo/test"]["level"], 2)
        first, second = [c.args[-1] for c in send.call_args_list]
        self.assertNotIn("secret", first["input"])
        for payload in (first, second):
            self.assertEqual(payload["reasoning"], {"effort": "low"})
        self.assertNotIn("raw project", second["input"])
        self.assertNotIn("kanban", second["input"])
        self.assertIn("管理任务。", second["input"])

    @patch("idea_collector.model._responses")
    def test_missing_evidence_cannot_turn_into_a_strong_module_match(self, send):
        for language, unknown in (
            ("zh", "主要功能资料不足。"),
            ("en", "Insufficient information."),
        ):
            for missing in ("local", "external", "level"):
                with self.subTest(language=language, missing=missing):
                    summary = dict(
                        local=unknown if missing == "local" else "Track projects.",
                        projects=[dict(
                            id=0, summary=unknown if missing == "external" else "Manage tasks."
                        )],
                    )
                    row = dict(
                        id=0, level=-1 if missing == "level" else 3, reason="Model verdict",
                        matches=[dict(module=0, level=3, reason="Strong match")],
                    )
                    send.side_effect = [reply(summary), reply({"results": [row]})]
                    result = analyze_modules(dict(self.data, language=language), self.projects)
                    comparison = result["comparisons"]["demo/test"]
                    self.assertEqual(comparison["level"], -1)
                    self.assertEqual(result["results"]["demo/test"], [])
                    if missing != "level":
                        self.assertEqual(comparison["reason"], unknown[:-1])

    @patch("idea_collector.model._responses")
    def test_paper_comparisons_only_use_public_title_abstract_then_summaries(self, send):
        paper = dict(
            doi="10.1234/tracking", title="Measuring progress", abstract="Public abstract.",
            ideas=["private idea"], events=[{"text": "unrelated"}], authors="unnecessary",
        )
        data = {**self.data, "kind": "paper", "papers": [paper["doi"]]}
        del data["projects"]
        send.side_effect = [
            reply(dict(local="追踪进展。", papers=[dict(id=0, summary="比较跟进方式。")])),
            reply(dict(results=[dict(id=0, level=2, reason="跟进", matches=[
                dict(module=0, level=2, reason="追踪")
            ])])),
        ]
        result = analyze_modules(data, [paper])
        self.assertEqual(result["comparisons"][paper["doi"]]["external"], "比较跟进方式。")
        self.assertEqual(result["results"][paper["doi"]][0]["name"], "看板")
        first, second = [call.args[-1] for call in send.call_args_list]
        self.assertEqual(json.loads(first["input"])["papers"], [
            {"title": paper["title"], "abstract": paper["abstract"]}
        ])
        self.assertIn("比较跟进方式。", second["input"])
        self.assertNotIn(paper["abstract"], second["input"])
        for payload in (first, second):
            self.assertEqual(payload["reasoning"]["effort"], "low")
            self.assertNotIn("private idea", payload["input"])
        for invalid in ([], ["unknown"], [paper["doi"]] * 2, list(map(str, range(11)))):
            with self.assertRaises(ValueError):
                analyze_modules(dict(data, papers=invalid), [paper])
        self.assertEqual(send.call_count, 2)

    @patch("idea_collector.model._responses")
    def test_reject_invalid_summary_before_second_call(self, send):
        for text in ["", "第一句。第二句。", "字" * 1001]:
            send.return_value = reply(dict(self.summary, local=text))
            with self.assertRaises(RuntimeError):
                analyze_modules(self.data, self.projects)
        self.assertEqual(send.call_count, 3)

    @patch.dict(
        os.environ,
        OPENROUTER_API_KEY="sk-or-test",
        IDEA_COLLECTOR_MODULE_MODEL="",
        IDEA_COLLECTOR_REASONING="",
    )
    @patch("idea_collector.model._router_profile", return_value=None)
    @patch("idea_collector.model._responses")
    def test_router_environment_returns_the_requested_effort(self, send, profile):
        send.side_effect = [
            reply(self.summary),
            reply(dict(results=[dict(id=0, level=2, reason="任务跟踪", matches=[])])),
        ]
        result = analyze_modules(self.data, self.projects)
        self.assertEqual(result["model"], "openai/gpt-6.3-astra")
        self.assertEqual(result["effort"], "low")
        for call in send.call_args_list:
            self.assertEqual(call.args[-1]["reasoning"], {"effort": result["effort"]})

    @patch.dict(os.environ, OPENAI_API_KEY="openai-test", OPENROUTER_API_KEY="sk-or-env",
                IDEA_COLLECTOR_MODULE_MODEL="")
    @patch("idea_collector.model._responses")
    def test_dashboard_override_only_applies_to_openrouter(self, send):
        for provider, key in (("OpenRouter", "sk-or-dashboard"), ("OpenAI", "openai-test")):
            send.reset_mock()
            send.side_effect = [
                reply(self.summary),
                reply(dict(results=[dict(id=0, level=2, reason="任务跟踪", matches=[])])),
            ]
            analyze_modules(
                dict(self.data, provider=provider), self.projects, router_key="sk-or-dashboard"
            )
            for call in send.call_args_list:
                self.assertEqual(call.args[1], key)
                self.assertNotIn("sk-or-dashboard", str(call.args[-1]))

    @patch("idea_collector.model._responses")
    def test_english_output_is_requested_and_keeps_one_sentence_summaries(self, send):
        send.side_effect = [
            reply(
                {
                    "local": "Tracks ideas and related public repositories.",
                    "projects": [
                        {"id": 0, "summary": "Manages tasks and project progress."}
                    ],
                }
            ),
            reply(
                {
                    "results": [
                        {
                            "id": 0,
                            "level": 2,
                            "reason": "Both track project work, but the workflows differ.",
                            "matches": [],
                        }
                    ]
                }
            ),
        ]
        result = analyze_modules({**self.data, "language": "en"}, self.projects)
        self.assertIn("Tracks ideas", result["comparisons"]["demo/test"]["local"])
        self.assertIn("Manages tasks", result["comparisons"]["demo/test"]["external"])
        self.assertEqual(result["comparisons"]["demo/test"]["level"], 2)
        first, second = [call.args[-1] for call in send.call_args_list]
        self.assertIn("一句英文", first["instructions"])
        self.assertIn("所有 reason 用英文", second["instructions"])
