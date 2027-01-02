"""Offline checks for the desktop tray launcher."""

from __future__ import annotations

import sys
import tempfile
import types
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, call, patch

from idea_collector import tray
from idea_collector.store import Radar


class TrayTests(unittest.TestCase):
    def test_invalid_port_is_rejected_without_importing_tray_backend(self):
        with patch.dict(sys.modules, {"pystray": None}):
            self.assertEqual(tray.main(["--port", "-1"]), 1)

    def test_interrupted_tray_signals_window_before_reaping_it(self):
        backend = Mock()
        backend.Icon.return_value.run.side_effect = KeyboardInterrupt
        with (
            patch.dict(sys.modules, {"pystray": backend}),
            patch.object(sys, "frozen", True, create=True),
            patch.object(tray, "_icon_image"),
            patch.object(tray, "dashboard", return_value=nullcontext("http://127.0.0.1:8766/")),
            patch.object(tray.subprocess, "Popen") as launch,
        ):
            child = launch.return_value

            def wait(timeout):
                args = launch.call_args.args[0]
                control = Path(args[args.index("--tray-control") + 1])
                self.assertFalse(control.exists())
                if child.wait.call_count == 1:
                    raise tray.subprocess.TimeoutExpired(args, timeout)
                return 0

            child.wait.side_effect = wait
            with self.assertRaises(KeyboardInterrupt):
                tray.run(open_on_start=True)
            self.assertEqual(child.method_calls, [
                call.wait(timeout=5), call.terminate(), call.wait(timeout=5),
            ])

    def test_run_opens_dashboard_and_stops_owned_server(self):
        opened = []
        actions = []

        class MenuItem:
            def __init__(self, text, action, default=False):
                self.text = text
                self.action = action
                self.default = default

        class Menu:
            def __init__(self, *items):
                self.items = items

        class Icon:
            def __init__(self, name, image, title, menu):
                self.name = name
                self.image = image
                self.title = title
                self.menu = menu
                self.stopped = False

            def run(self):
                self.menu.items[0].action(self, self.menu.items[0])
                self.menu.items[1].action(self, self.menu.items[1])

            def stop(self):
                self.stopped = True
                actions.append("stop")

        fake_pystray = types.SimpleNamespace(Menu=Menu, MenuItem=MenuItem, Icon=Icon)
        with tempfile.TemporaryDirectory() as folder, patch.dict(
            sys.modules, {"pystray": fake_pystray}
        ), patch.object(tray, "_icon_image", return_value=object()), patch.object(
            tray.webbrowser, "open_new", side_effect=opened.append
        ):
            db = Path(folder) / "tray.sqlite3"
            Radar(db)
            tray.run(port=0, db=db)

        self.assertEqual(len(opened), 1)
        self.assertTrue(opened[0].startswith("http://127.0.0.1:"))
        self.assertEqual(actions, ["stop"])
