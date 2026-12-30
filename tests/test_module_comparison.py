import json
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
    def test_reject_invalid_summary_before_second_call(self, send):
        for text in ["", "第一句。第二句。", "字" * 1001]:
            send.return_value = reply(dict(self.summary, local=text))
            with self.assertRaises(RuntimeError):
                analyze_modules(self.data, self.projects)
        self.assertEqual(send.call_count, 3)
