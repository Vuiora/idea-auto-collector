import hashlib
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools import setup_reposim


class RepoSimSetupTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        base = Path(stack.enter_context(TemporaryDirectory()))
        self.root, self.source = base / "install", base / "source"
        self.source.mkdir()
        self.inputs = {"config.json": b"{}", "tokenizer.json": b"[]", "model.safetensors": b"abc"}
        manifest = {}
        for name, data in self.inputs.items():
            (self.source / name).write_bytes(data)
            manifest[name] = ("unused", len(data), hashlib.sha256(data).hexdigest())
        stack.enter_context(patch.object(setup_reposim, "FILES", manifest))
        stack.enter_context(patch.object(setup_reposim, "urlopen", side_effect=AssertionError))
        stack.enter_context(patch.object(setup_reposim, "print", create=True))
        self.export = stack.enter_context(patch.object(setup_reposim, "export_encoder"))

    def test_offline_install_stages_only_checked_files_and_keeps_existing_encoder(self):
        (self.source / "extra.py").write_bytes(b"ignored")

        def export(folder, output):
            staged = {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}
            self.assertEqual(staged, self.inputs)
            output.write_bytes(b"onnx")

        self.export.side_effect = export
        setup_reposim.setup(self.root, self.source)
        setup_reposim.setup(self.root, None)
        self.export.assert_called_once()
        installed = {p.name: p.read_bytes() for p in (self.root / "encoder").iterdir()}
        self.assertEqual(installed, {
            "config.json": b"{}", "tokenizer.json": b"[]", "roberta.onnx": b"onnx",
        })

    def test_wrong_hash_and_wrong_sizes_abort_before_export(self):
        for data in (b"xyz", b"ab", b"abcd"):
            with self.subTest(data=data):
                (self.source / "model.safetensors").write_bytes(data)
                with self.assertRaisesRegex(ValueError, "model.safetensors"):
                    setup_reposim.setup(self.root, self.source)
                self.export.assert_not_called()
                self.assertEqual(list(self.root.iterdir()), [])

    def test_incomplete_existing_install_is_untouched(self):
        target = self.root / "encoder"
        target.mkdir(parents=True)
        existing = target / "roberta.onnx"
        existing.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            setup_reposim.setup(self.root, self.source)
        self.export.assert_not_called()
        self.assertEqual(list(target.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), b"keep")

    def test_failed_export_cleans_partial_output(self):
        def fail(folder, output):
            output.write_bytes(b"partial")
            raise RuntimeError("export failed")

        self.export.side_effect = fail
        with self.assertRaisesRegex(RuntimeError, "export failed"):
            setup_reposim.setup(self.root, self.source)
        self.assertEqual(list(self.root.iterdir()), [])
