"""Filesystem locations for the standalone Idea Auto Collector."""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent
DATA = ROOT / "data"
DATABASE = DATA / "ideas.sqlite3"
STATIC = PACKAGE / "static"
