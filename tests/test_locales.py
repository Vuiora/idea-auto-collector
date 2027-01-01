"""Checks for the shared nine-language backend contract."""

import io
import json
import os
import unittest
from unittest.mock import patch

from idea_collector.locales import LANGUAGES, require_language
from idea_collector.model import discover


class LocaleTests(unittest.TestCase):
    def test_nine_languages_have_complete_labels(self):
        self.assertEqual(
            set(LANGUAGES), {"en", "zh", "ja", "ko", "de", "fr", "es", "pt", "ru"}
        )
        for code, language in LANGUAGES.items():
            with self.subTest(code=code):
                self.assertTrue(language.prompt_name)
                self.assertTrue(language.unknown_summary)
                self.assertTrue(language.tray_open)
                self.assertTrue(language.tray_quit)
                self.assertIs(require_language(code), language)

    def test_unknown_language_is_rejected(self):
        for value in (None, "", "中文", "zh-CN", 1, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                require_language(value)

    @patch.dict(
        os.environ,
        {
            "OPENAI_API_KEY": "test-key",
            "OPENROUTER_API_KEY": "",
            "OPENAI_BASE_URL": "",
            "IDEA_COLLECTOR_MODEL": "test",
            "IDEA_COLLECTOR_REASONING": "",
        },
        clear=True,
    )
    @patch("idea_collector.model.urlopen")
    def test_discovery_prompt_uses_each_requested_language(self, urlopen):
        response = {
            "status": "completed",
            "output": [
                {
                    "type": "web_search_call",
                    "status": "completed",
                    "action": {"sources": []},
                },
                {
                    "type": "message",
                    "content": [
                        {"type": "output_text", "text": '{"ideas":[]}', "annotations":[]}
                    ],
                },
            ],
        }
        urlopen.side_effect = lambda *_args, **_kwargs: io.BytesIO(
            json.dumps(response).encode()
        )
        for code, language in LANGUAGES.items():
            with self.subTest(code=code):
                self.assertEqual(
                    discover(
                        {
                            "today": "2026-01-05",
                            "topics": ["技术研究"],
                            "categories": ["技术研究"],
                            "titles": [],
                            "language": code,
                        }
                    ),
                    [],
                )
                payload = json.loads(urlopen.call_args.args[0].data)
                self.assertIn(
                    f"title 和 detail 使用{language.prompt_name}", payload["instructions"]
                )
