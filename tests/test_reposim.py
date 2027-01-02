import os
import threading
import unittest
from collections import OrderedDict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from idea_collector import paths, reposim


class RepoSimExtractionTests(unittest.TestCase):
    def test_extract_matches_repo_sim_views_and_skips_invalid_python(self):
        result = reposim.extract({
            "pkg/a.py": '"""module docs"""\n\ndef run(x):\n    """function docs"""\n    return x + 1\n',
            "broken.py": "def broken(:\n",
            "README.md": "# Title\n\ntext",
            "requirements.txt": "numpy==1.0\nrequests>=2\n",
            "notes.txt": "ignored",
        })
        self.assertEqual(result["code"], ["def run(x):\n    return x + 1"])
        self.assertEqual(result["doc"], ["function docs", "module docs"])
        self.assertEqual(result["readme"], ["", "# Title", "text"])
        self.assertEqual(result["requirement"], ["numpy", "requests>=2"])

    def test_extract_matches_whole_metadata_filenames_in_nested_directories(self):
        result = reposim.extract({
            "docs/guide/ReadMe.MD": "Guide",
            r"pkg\README.rst": "Package",
            "pkg/setup/Requirements.TXT": "numpy==1.0",
            "docs/old-README.md": "Outdated guide",
            "pkg/notreadme.rst": "Scratch notes",
            "dev-requirements.txt": "pytest==8.0",
        })
        self.assertEqual(result["readme"], ["Guide", "Package"])
        self.assertEqual(result["requirement"], ["numpy"])

    def test_extract_rejects_non_mapping(self):
        with self.assertRaises(TypeError):
            reposim.extract([])

    def test_snapshot_is_data_and_readme_lines_are_normalized(self):
        parts = reposim.extract({
            "src/main.py": "raise RuntimeError('never executed')\nasync def run():\n    pass",
            "README.rst": "  readme \r\nreadme\n",
        })
        self.assertEqual(parts["readme"], ["", "readme"])
        self.assertEqual(parts["code"], ["async def run():\n    pass"])


class RepoSimConfigurationTests(unittest.TestCase):
    @patch.dict(os.environ, IDEA_COLLECTOR_REPOSIM_ROOT="")
    def test_default_is_in_data(self):
        self.assertEqual(reposim._root(), paths.DATA / "reposim")

    def test_configured_only_checks_files_and_dependencies(self):
        with TemporaryDirectory() as folder, patch.dict(
            os.environ, IDEA_COLLECTOR_REPOSIM_ROOT=folder
        ), patch.object(reposim, "find_spec", return_value=object()) as find:
            encoder = Path(folder) / "encoder"
            encoder.mkdir()
            (encoder / "roberta.onnx").touch()
            self.assertFalse(reposim.configured())
            find.assert_not_called()
            (encoder / "tokenizer.json").touch()
            with patch.object(Path, "open", side_effect=AssertionError), patch.object(
                reposim, "_get_engine", side_effect=AssertionError
            ):
                self.assertTrue(reposim.configured())
                find.return_value = None
                self.assertFalse(reposim.configured())

    def test_invalid_tokenizer_fails_before_model_load(self):
        tokenizer = Mock()
        tokens = {"<s>": 0, "<pad>": 1, "</s>": 2, "<encoder-only>": 6}
        tokenizer.token_to_id.side_effect = tokens.get
        reposim._check_tokenizer(tokenizer)
        for name in tokens:
            with self.subTest(name=name), patch.dict(tokens, {name: 42}):
                with self.assertRaises(reposim.RepoSimUnavailable):
                    reposim._check_tokenizer(tokenizer)

    def test_failed_initialization_can_be_retried(self):
        with patch.object(reposim, "_engine", None), patch.object(
            reposim, "_Engine", side_effect=[RuntimeError("ONNX"), object()]
        ):
            self.assertFalse(reposim.available())
            self.assertTrue(reposim.available())


class RepoSimEmbedTests(unittest.TestCase):
    def setUp(self):
        self.engine = reposim._Engine.__new__(reposim._Engine)
        self.engine.cache = OrderedDict()
        self.engine.lock = threading.Lock()
        self.engine.tokenizer = Mock()
        self.engine.tokenizer.encode.side_effect = (
            lambda text, **kwargs: Mock(ids=list(map(ord, text)))
        )
        self.engine._batch = Mock(side_effect=lambda batch: [[key[3]] for key in batch])

    def test_encoder_token_framing_and_truncation(self):
        self.assertEqual(self.engine.ids("a"), (0, 6, 2, 97, 2))
        self.engine.tokenizer.encode.assert_called_once_with("a", add_special_tokens=False)
        self.assertEqual(self.engine.ids("a" * 600), (0, 6, 2) + (97,) * 508 + (2,))

    @patch.object(reposim, "_CACHE_SIZE", 2)
    def test_bounded_cache_preserves_order_and_deduplicates_large_requests(self):
        engine = self.engine
        vectors = engine.vectors(["zz", "b", "a", "b"])
        self.assertEqual(vectors, [[122], [98], [97], [98]])
        self.assertEqual(len(engine._batch.call_args.args[0]), 3)
        self.assertEqual(list(engine.cache), [engine.ids("a"), engine.ids("b")])
        vectors[2][0] = -1
        self.assertEqual(engine.vectors(["a"]), [[97]])
        engine._batch.assert_called_once()
        self.assertEqual(engine.vectors(["zz"]), [[122]])
        self.assertEqual(list(engine.cache), [engine.ids("a"), engine.ids("zz")])

    def test_onnx_errors_are_translated(self):
        self.engine._batch.side_effect = Exception("ONNX provider error")
        with patch.object(reposim, "_get_engine", return_value=self.engine):
            with self.assertRaises(reposim.RepoSimUnavailable):
                reposim.embed(["example"])

    def test_embed_rejects_string(self):
        with self.assertRaises(TypeError):
            reposim.embed("text")
