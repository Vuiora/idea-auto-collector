"""Verify native startup without opening a real dashboard or touching user data."""

import os
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class BrandTests(unittest.TestCase):
    def test_home_and_kanban_use_the_same_mark(self):
        home = (ROOT / "docs/home-mark.svg").read_text(encoding="utf-8")
        for path in ("idea_collector/static/brand.svg", "docs/demo/logo.svg"):
            self.assertEqual((ROOT / path).read_text(encoding="utf-8"), home)

    def test_quick_setup_exposes_local_import_entrypoints(self):
        html = (ROOT / "idea_collector/static/ideas.html").read_text(encoding="utf-8")
        script = (ROOT / "idea_collector/static/ideas.js").read_text(encoding="utf-8")
        for marker in ("quickLocal", "quickKnowledge", "quickConversation", "添加灵感目录并导入"):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        self.assertIn('openQuickImport("ideas","#knowledgeButton")', script)
        self.assertIn('openQuickImport("conversations","[data-add-source]")', script)


class TrayWindowTests(unittest.TestCase):
    def setUp(self):
        from idea_collector.window import _tray_callback

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.control = Path(folder.name)
        self.focus = self.control / "focus"
        self.app, self.window, self.splash = Mock(), Mock(), Mock()
        self.poll = _tray_callback(self.app, self.window, self.splash, self.control)

    def test_focus_during_intro_is_delivered_once_after_fade(self):
        self.focus.touch()
        self.window.isVisible.return_value = False
        self.splash.isVisible.return_value = True
        self.poll()
        self.window.isVisible.return_value = True  # Fade shows both surfaces.
        self.poll()
        self.splash.raise_.assert_called_once()
        self.window.activateWindow.assert_not_called()
        self.splash.isVisible.return_value = False
        self.window.isMinimized.return_value = True
        self.poll()
        self.poll()
        self.assertFalse(self.focus.exists())
        self.window.showNormal.assert_called_once()
        self.window.raise_.assert_called_once()
        self.window.activateWindow.assert_called_once()

    def test_focus_reopens_hidden_dashboard_after_intro(self):
        self.splash.isVisible.return_value = False
        self.window.isVisible.return_value = False
        self.window.isMinimized.return_value = False
        self.focus.touch()
        self.poll()
        self.window.show.assert_called_once()
        self.window.activateWindow.assert_called_once()

    def test_quit_cancels_pending_focus_and_splash(self):
        self.splash.isVisible.return_value = True
        self.window.isVisible.return_value = False
        self.focus.touch()
        self.poll()
        self.control.rmdir()
        self.poll()
        self.splash.close.assert_called_once()
        self.window.close.assert_called_once()
        self.app.quit.assert_called_once()
        self.window.activateWindow.assert_not_called()


@unittest.skipUnless(
    find_spec("PySide6")
    and (
        sys.platform in ("win32", "darwin")
        or os.environ.get("DISPLAY")
        or os.environ.get("WAYLAND_DISPLAY")
        or os.environ.get("QT_QPA_PLATFORM")
    ),
    "Requires PySide6 and a desktop or offscreen platform",
)
class DesktopStartupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def launch(self, reduced=False):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QMainWindow

        from idea_collector.startup import StartupSplash

        self.window = QMainWindow()
        self.window.setAttribute(Qt.WA_DontShowOnScreen)
        self.addCleanup(self.window.close)
        with patch("idea_collector.startup._reduced_motion", return_value=reduced):
            splash = StartupSplash(self.window)
        self.addCleanup(splash.close)
        splash.setAttribute(Qt.WA_DontShowOnScreen)
        splash.show()
        splash.start()
        return splash

    def test_frames_and_demo_titles_match_homepage(self):
        from PySide6.QtGui import QImage, QPainter

        from idea_collector.launch_art import HEIGHT, PAPERS, PROJECTS, WIDTH

        splash = self.launch()
        home = (ROOT / "docs/index.html").read_text(encoding="utf-8")
        for title in (*PROJECTS, *(text for pair in PAPERS for text in pair)):
            self.assertIn(title, home)
        self.assertTrue(splash._art.mark.isValid())
        self.assertTrue(all(icon.isValid() for icon in splash._art.icons.values()))
        frames = []
        for ms in (670, 1970, 3370, 4430, 5400):
            image = QImage(WIDTH, HEIGHT, QImage.Format_ARGB32_Premultiplied)
            image.fill(0)
            with QPainter(image) as painter:
                splash._art.draw(painter, ms)
            self.assertFalse(any(image == other for other in frames))
            frames.append(image)

    def test_ready_before_intro_waits_then_hands_off_once(self):
        splash = self.launch()
        splash.complete("zh-CN")
        self.assertEqual(splash._skip.text(), "跳过动画")
        self.assertFalse(self.window.isVisible())
        with patch.object(splash, "_clock") as clock:
            clock.elapsed.return_value = splash.INTRO_MS
            splash._tick()
            clock.elapsed.return_value += splash.FADE_MS
            if splash.isVisible():
                splash._tick()
        self.assertTrue(self.window.isVisible())
        self.assertFalse(splash.isVisible())
        self.assertFalse(splash._timer.isActive())
        self.window.hide()
        splash.complete()
        self.assertFalse(self.window.isVisible())

    def test_skip_then_late_callback(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        splash = self.launch()
        QTest.keyClick(splash, Qt.Key_Escape)
        splash.complete("en")
        self.assertTrue(self.window.isVisible())
        self.assertFalse(splash._timer.isActive())
        self.assertFalse(splash.isVisible())

    def test_close_cancels_the_handoff_even_on_late_ready(self):
        splash = self.launch()
        with patch("idea_collector.startup.QTimer.singleShot") as quit_later:
            splash.close()
            quit_later.assert_called_once()
        splash.complete("en")
        splash._tick()
        self.assertFalse(self.window.isVisible())
        self.assertFalse(splash._timer.isActive())

    def test_slow_load_and_reduced_motion(self):
        splash = self.launch()
        with patch.object(splash, "_clock") as clock:
            clock.elapsed.return_value = splash.TIMEOUT_MS
            splash._tick()
        self.assertTrue(self.window.isVisible())
        splash._skip.click()
        self.assertEqual(self.window.windowOpacity(), 1)
        self.assertFalse(splash._timer.isActive())
        quiet = self.launch(reduced=True)
        quiet.complete()
        self.assertTrue(self.window.isVisible())
        self.assertFalse(quiet._timer.isActive())
        self.assertFalse(quiet.isVisible())
