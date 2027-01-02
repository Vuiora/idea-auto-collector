"""Filesystem locations for the standalone Idea Auto Collector."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent


def _frozen_data_root():
    """Return a writable per-user directory for packaged applications."""
    override = os.getenv("IDEA_COLLECTOR_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        parent = Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        parent = Path.home() / "Library" / "Application Support"
    else:
        # A relative XDG path would split the database across launch directories.
        parent = Path(os.getenv("XDG_DATA_HOME") or "")
        if not parent.is_absolute():
            parent = Path.home() / ".local" / "share"
    return parent / "IdeaAutoCollector"


DATA = _frozen_data_root() if getattr(sys, "frozen", False) else ROOT / "data"
DATABASE = DATA / "ideas.sqlite3"
STATIC = PACKAGE / "static"
