"""Keep the downloadable demo in sync with the GitHub Pages version."""

import unittest

from tools import pack_demo


class DemoBundleTests(unittest.TestCase):
    def test_offline_demo_matches_sources(self):
        self.assertTrue(
            pack_demo.OUTPUT.read_text(encoding="utf-8") == pack_demo.bundle(),
            "Rebuild the offline demo with python tools/pack_demo.py",
        )
