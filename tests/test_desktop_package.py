"""Desktop archive checks with synthetic launcher headers and onefile entries."""

import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import verify_desktop_package as package

LAUNCHER, OBSOLETE = "IdeaAutoCollector", "IdeaAutoCollectorWindow"
JS = "idea_collector/static/ideas.js"


def launcher(system, arm):
    data = bytearray(100)
    if system == "Windows":
        struct.pack_into("<2s58xI4sH18xH", data, 0, b"MZ", 64, b"PE\0\0", 0xAA64 if arm else 0x8664, 523)
    elif system == "Linux":
        struct.pack_into("<6s10xHH", data, 0, b"\x7fELF\x02\x01", 3, 183 if arm else 62)
    else:
        struct.pack_into("<IIII", data, 0, 0xFEEDFACF, 0x100000C if arm else 0x1000007, 0, 2)
    return data


class DesktopPackageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        mock = patch.object(package, "_archive_entries")
        self.addCleanup(mock.stop)
        self.entries = mock.start()

    def build(self, system, arm):
        self.source = self.root / system
        self.source.mkdir(exist_ok=True)
        path = self.source / LAUNCHER
        if system == "Windows":
            path = path.with_suffix(".exe")
        path.write_bytes(launcher(system, arm))
        path.chmod(0o755)
        if system == "Windows":
            browser = (
                [
                    r"idea_collector\windows_webview.qml",
                    r"PySide6\plugins\webview\qtwebview_webview2.dll",
                    r"PySide6\qml\QtWebView\qtwebviewquickplugin.dll",
                ]
                if arm else [r"PySide6\QtWebEngineWidgets.pyd", r"PySide6\QtWebEngineProcess.exe"]
            )
        else:
            browser = ["PySide6/QtWebEngineWidgets.abi3.so", "PySide6/Qt/libexec/QtWebEngineProcess"]
        self.entries.return_value = [JS, *browser]

    def test_six_packages_require_each_browser_component_and_dashboard(self):
        for system in ("Windows", "Linux", "macOS"):
            for arch in ("arm64", "x64"):
                with self.subTest(system=system, arch=arch):
                    self.build(system, arch == "arm64")
                    asset = f"{system}-{arch}"
                    package.verify(self.source, asset)
                    items = self.entries.return_value
                    for omit in items:
                        self.entries.return_value = [item for item in items if item != omit]
                        with self.assertRaisesRegex(ValueError, "missing"):
                            package.verify(self.source, asset)

    def test_single_launcher_must_match_and_be_executable(self):
        self.build("Linux", False)
        with patch.object(package.os, "access", return_value=False):
            with self.assertRaisesRegex(ValueError, "execute permission"):
                package.verify(self.source, "Linux-x64")
        self.build("Linux", False)
        (self.source / LAUNCHER).write_bytes(launcher("Linux", True))
        with self.assertRaisesRegex(ValueError, "expected Linux-x64"):
            package.verify(self.source, "Linux-x64")

    def test_obsolete_second_launcher_is_rejected(self):
        self.build("Linux", False)
        (self.source / OBSOLETE).write_bytes(launcher("Linux", False))
        with self.assertRaisesRegex(ValueError, "obsolete second launcher"):
            package.verify(self.source, "Linux-x64")

    def test_macos_checks_optional_root_binary_and_requires_app(self):
        self.build("macOS", True)
        raw = self.source / LAUNCHER
        raw.write_bytes(launcher("macOS", False))
        raw.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "expected macOS-arm64"):
            package.verify(self.source, "macOS-arm64")
        raw.write_bytes(launcher("macOS", True))
        package.verify(self.source, "macOS-arm64")
        raw.unlink()
        with self.assertRaises(FileNotFoundError):
            package.verify(self.source, "macOS-arm64")

    def test_macos_app_bundle_is_a_single_launcher(self):
        self.source = self.root / "macOS-app"
        path = self.source / f"{LAUNCHER}.app" / "Contents" / "MacOS" / LAUNCHER
        path.parent.mkdir(parents=True)
        path.write_bytes(launcher("macOS", True))
        path.chmod(0o755)
        self.entries.return_value = [JS, "PySide6/QtWebEngineWidgets.abi3.so", "PySide6/Qt/libexec/QtWebEngineProcess"]
        package.verify(self.source, "macOS-arm64")

    def test_macos_app_bundle_rejects_root_duplicate(self):
        self.source = self.root / "macOS-duplicate"
        path = self.source / f"{LAUNCHER}.app" / "Contents" / "MacOS" / LAUNCHER
        path.parent.mkdir(parents=True)
        path.write_bytes(launcher("macOS", True))
        path.chmod(0o755)
        (self.source / LAUNCHER).write_bytes(launcher("macOS", True))
        with self.assertRaisesRegex(ValueError, "duplicate macOS launchers"):
            package.verify(self.source, "macOS-arm64")
