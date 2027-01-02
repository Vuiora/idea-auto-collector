"""Directory selection for packaged applications, without opening a database."""

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from idea_collector import paths


class FrozenDataRootTests(unittest.TestCase):
    def linux_root(self, **env):
        # Select the Linux branch without changing pathlib's host platform.
        with (
            patch.object(paths, "os", SimpleNamespace(name="posix", getenv=env.get)),
            patch.object(paths, "sys", SimpleNamespace(platform="linux")),
        ):
            return paths._frozen_data_root()

    def test_relative_or_empty_xdg_home_uses_the_user_data_directory(self):
        expected = Path.home() / ".local" / "share" / "IdeaAutoCollector"
        self.assertEqual(self.linux_root(), expected)
        for value in ("", "data", "../shared", "~/data"):
            with self.subTest(value=value):
                self.assertEqual(self.linux_root(XDG_DATA_HOME=value), expected)

    def test_absolute_xdg_home_is_used(self):
        root = Path.home() / "custom-data"
        self.assertEqual(self.linux_root(XDG_DATA_HOME=str(root)), root / "IdeaAutoCollector")

    def test_explicit_data_directory_overrides_xdg_and_expands_home(self):
        self.assertEqual(
            self.linux_root(XDG_DATA_HOME=str(Path.home()), IDEA_COLLECTOR_DATA_DIR="~/my-board"),
            Path.home() / "my-board",
        )
