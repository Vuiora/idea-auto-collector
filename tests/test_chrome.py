"""Windows frame tests with the optional desktop dependencies."""

import sys
import unittest
from importlib.util import find_spec
from unittest.mock import patch


@unittest.skipUnless(
    sys.platform == "win32" and find_spec("PySide6"), "Requires Windows and PySide6"
)
class WindowFrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from PySide6.QtCore import Qt

        from idea_collector.chrome import DesktopWindow

        self.window = DesktopWindow()
        self.window.setAttribute(Qt.WA_DontShowOnScreen)
        self.addCleanup(self.window.close)
        api = patch.object(self.window, "_set_dwm_attribute", return_value=True)
        self.set_attribute = api.start()
        self.addCleanup(api.stop)

    def test_native_corners_and_border_follow_theme(self):
        from idea_collector.chrome import (
            DWMWA_BORDER_COLOR,
            DWMWA_WINDOW_CORNER_PREFERENCE,
            DWMWCP_ROUND,
        )

        self.window.show()
        self.set_attribute.assert_any_call(DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND)
        self.assertTrue(self.window.mask().isEmpty())
        self.set_attribute.assert_any_call(DWMWA_BORDER_COLOR, 0x493F29)
        self.window.set_theme("dimmed")
        self.set_attribute.assert_called_with(DWMWA_BORDER_COLOR, 0x5F5842)
        self.window.set_theme("light")
        self.set_attribute.assert_called_with(DWMWA_BORDER_COLOR, 0xDFE0CF)

    def test_restore_corrects_only_a_duplicate_taskbar_offset(self):
        from PySide6.QtCore import QRect

        self.window.show()
        previous = QRect(180, 100, 720, 510)
        with patch.object(self.window, "windowHandle") as window_handle:
            handle = window_handle.return_value
            screen = handle.screen.return_value
            screen.geometry.return_value = QRect(0, 0, 1600, 900)
            screen.availableGeometry.return_value = QRect(48, 0, 1552, 900)
            handle.geometry.return_value = previous.translated(48, 0)
            self.window._check_restore_position(previous)
            handle.setPosition.assert_called_once_with(previous.topLeft())
            handle.setPosition.reset_mock()
            handle.geometry.return_value = previous.translated(90, 20)
            self.window._check_restore_position(previous)
            handle.setPosition.assert_not_called()

    def test_fallback_tracks_geometry_and_clears_for_native_rounding(self):
        w = self.window
        self.set_attribute.return_value = False
        w.show()
        for width in (700, 950):
            w.resize(width, 400)
            self.assertEqual(w.mask().boundingRect(), w.rect())
            self.assertTrue(w.mask().contains(w.rect().center()))
            for corner in (
                w.rect().topLeft(),
                w.rect().topRight(),
                w.rect().bottomLeft(),
                w.rect().bottomRight(),
            ):
                self.assertFalse(w.mask().contains(corner))
        w.showMaximized()
        self.assertTrue(w.mask().isEmpty())
        w.showNormal()
        self.assertFalse(w.mask().isEmpty())
        w.hide()
        self.set_attribute.return_value = True
        w.show()
        self.assertTrue(w.mask().isEmpty())
