"""Local preview of editable search terms. No external search or model needed."""

import unittest
from unittest.mock import patch

from idea_collector.keywords import suggest


class KeywordTests(unittest.TestCase):
    def test_bilingual_topics_and_methods(self):
        for text in (
            "用时间序列预测销量，监测传感器数据。",
            "使用 Python 分析多变量时间序列，预测下周销售量。",
            "Forecast multivariate time series with Python.",
            "A tool for time-series prediction.",
            "使用 timeseries 进行 forecasting。",
        ):
            with self.subTest(text=text):
                result = suggest("研究计划", text)
                self.assertEqual(result["query"], "time series forecasting")
                self.assertEqual(result["terms"][:2], ["time series", "forecasting"])
        result = suggest("研究计划", "用时间序列预测销量，监测传感器数据。")
        self.assertIn("sales", result["terms"])
        self.assertIn("sensor", result["terms"])

    def test_compose_queries_from_independent_topics(self):
        examples = {
            "利用计算机视觉做目标检测和图像分类。": "computer vision object detection",
            "希望研究无人机多机协同吊运，比较不同的控制算法": "drone cooperative transport",
            "我想用无人机做桥梁巡检": "drone bridge inspection",
            "我想用机器人做桥梁巡检": "robot bridge inspection",
            "做一个工具，自动跟踪 GitHub 公开仓库的版本发布和代码提交": "github release tracking",
            "根据想法描述自动提取检索关键词": "keyword extraction",
            "统一将 Markdown 文档转成 PDF": "markdown pdf conversion",
            "通过 OCR 批量识别发票": "invoice ocr",
            "根据用户反馈进行情感分析": "user feedback sentiment analysis",
            "I want to group similar support tickets so we can spot recurring bugs.": "support ticket clustering",
            "RAG-based semantic search for technical documents": "rag semantic search",
            "Use Python to forecast weather using LSTM": "weather forecasting",
        }
        for text, expected in examples.items():
            with self.subTest(text=text):
                self.assertEqual(suggest("", text)["query"], expected)

    def test_common_project_descriptions_keep_subject_and_action_words(self):
        examples = {
            "想找个工具，定期提醒我收藏的 GitHub 仓库发了新版本": "github release notification",
            "打算基于树莓派制作自动浇花系统，按土壤湿度开关水泵": "raspberry pi irrigation",
            "用大模型做代码审查，找出代码优化建议": "llm code review",
            "定期监控电商平台商品价格，低于设定值时发送邮件提醒": "price monitoring",
            "使用时间序列预测电力需求，比较历史能耗和天气的影响": "time series forecasting",
        }
        for text, expected in examples.items():
            with self.subTest(text=text):
                self.assertEqual(suggest("项目计划", text)["query"], expected)

    def test_no_title_only_suggestion_or_generic_prose(self):
        for text in (
            "", " \n", "我想做一个小工具，方便自己使用。", "希望实现这个功能。",
            "I would like to build a simple application.", "12345", "。。。", None,
        ):
            with self.subTest(text=text):
                self.assertEqual(suggest("Keep my title local", text), {"query": "", "terms": []})

    def test_detail_has_priority_while_title_can_supply_missing_context(self):
        self.assertEqual(suggest("时间序列", "用于预测")["query"], "time series forecasting")
        self.assertEqual(suggest("小青龙", "根据想法描述总结关键词")["query"], "keyword extraction")
        self.assertEqual(
            suggest("语义检索", "用于识别图像中的目标检测")["query"], "image object detection"
        )

    def test_unknown_subjects_and_language_names(self):
        result = suggest("", "Use optical interferometry for fringe reconstruction with Rust.")
        self.assertEqual(result["query"], "optical interferometry")
        self.assertIn("fringe reconstruction", result["terms"])
        self.assertIn("rust", result["terms"])
        self.assertIn("珊瑚礁白化", suggest("", "研究珊瑚礁白化的监测方法")["terms"])
        for name in ("C++", "C#", "Node.js", "scikit-learn", "OpenTelemetry"):
            with self.subTest(name=name):
                self.assertIn(name.casefold(), suggest("", f"使用 {name} 进行图像分类")["terms"])

    def test_bounded_deduplicated_phrases(self):
        text = (
            "图像分类，目标检测，计算机视觉，computer vision，异常检测，AI，"
            "向量数据库，语义检索，时间序列，预测，传感器，监控，C++"
        )
        result = suggest("", text)
        self.assertEqual(len(result["terms"]), 8)
        self.assertEqual(len(set(result["terms"])), 8)
        self.assertEqual(result, suggest("", text))
        for detail in (
            text, "infrared satellite imagery for object detection",
            " ".join(["a" * 22, "b" * 22, "c" * 22, "for", "semantic search"]),
        ):
            result = suggest("", detail)
            self.assertGreater(len(result["query"]), 0)
            self.assertLessEqual(len(result["query"]), 100)
            self.assertLessEqual(len(result["query"].split()), 4)
            self.assertIn(result["query"], " ".join(result["terms"]))

    def test_word_budget_preserves_methods_with_overlapping_subject_words(self):
        examples = {
            "文本和文档的全文检索": "full text search",
            "Code review for python code samples": "python samples code review",
            "Infrared satellite imagery for object detection": "satellite imagery object detection",
            "源代码的代码审查": "source code review",
        }
        for detail, expected in examples.items():
            with self.subTest(detail=detail):
                result = suggest("", detail)
                self.assertEqual(result["query"], expected)
                self.assertEqual(len(set(result["terms"])), len(result["terms"]))

    def test_private_fields_are_never_suggested(self):
        for secret in (
            "token=BuriedSubject", "key: BuriedSubject", "密钥＝BuriedSubject",
            "ghp_1234567890BuriedSubject", "Bearer AbcdefBuriedSubject",
            "sk-or-v1-12345678900BuriedSubject", "API_KEY: 'BuriedSubject'",
            "私密：BuriedSubject", "私有项目 BuriedSubject", "confidential: BuriedSubject",
            "负责人王小明", "联系人: john@example.com", "James Robert", "张三和李四",
            "My friend Alice and Bob", "Dr. John Doe", "张三负责", "小王一起",
            r"C:\Users\BuriedSubject\source.txt", "/opt/BuriedSubject/source.py",
            "https://example.dev/private/BuriedSubject?x=hello", "www.example.com/BuriedSubject",
            "john.smith+work@example.org", "@buriedsubject", "192.168.10.1",
        ):
            with self.subTest(secret=secret):
                result = suggest(secret, f"{secret}。时间序列预测")
                self.assertEqual(result, {
                    "query": "time series forecasting", "terms": ["time series", "forecasting"],
                })

    @patch("socket.socket", side_effect=AssertionError("Unexpected network call"))
    @patch("builtins.open", side_effect=AssertionError("Unexpected file access"))
    def test_suggestions_are_local(self, *_):
        self.assertEqual(suggest("计划", "图像分类")["query"], "image classification")
