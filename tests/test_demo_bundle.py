"""Keep the downloadable demo in sync with the GitHub Pages version."""

import unittest
from html.parser import HTMLParser
from urllib.parse import urlsplit

from tools import pack_demo


class DemoBundleTests(unittest.TestCase):
    def test_offline_demo_matches_sources(self):
        self.assertTrue(
            pack_demo.OUTPUT.read_text(encoding="utf-8") == pack_demo.bundle(),
            "Rebuild the offline demo with python tools/pack_demo.py",
        )

    def test_homepage_assets_anchors_and_desktop_downloads(self):
        docs = pack_demo.DEMO.parent
        links, sections = set(), set()

        class HomePage(HTMLParser):
            def handle_starttag(self, tag, attrs):
                for name, value in attrs:
                    if name in {"href", "src", "poster"}:
                        links.add(value)
                    if name == "id":
                        sections.add(value)

        HomePage().feed((docs / "index.html").read_text(encoding="utf-8"))
        for link in links:
            url = urlsplit(link)
            if not url.scheme:
                self.assertFalse(url.path.startswith("/"), link)
                self.assertTrue((docs / url.path).exists(), link)
                if not url.path and url.fragment:
                    self.assertIn(url.fragment, sections)
        self.assertTrue({"video", "download", "views"} <= sections)
        self.assertTrue({"demo/", "demo/Idea-Auto-Collector-Demo.html"} <= links)
        prefix = "https://github.com/Vuiora/idea-auto-collector/releases/latest/download/"
        expected = {"SHA256SUMS.txt"}
        for system in ("Windows", "macOS", "Linux"):
            extension = "zip" if system == "Windows" else "tar.gz"
            for cpu in ("x64", "arm64"):
                expected.add(f"IdeaAutoCollector-{system}-{cpu}.{extension}")
        self.assertEqual({link[len(prefix):] for link in links if link.startswith(prefix)}, expected)
