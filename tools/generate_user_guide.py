#!/usr/bin/env python3
"""Run the optional OpenWiki documentation generator for this repository.

The dashboard does not import or require OpenWiki. This script is a development
helper that keeps the generated wiki in a repository-relative directory while
leaving model credentials under OpenWiki's own local configuration.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_WIKI_DIR = Path("docs/openwiki")
DEFAULT_LANGUAGE = "zh-CN"
GENERATION_REQUEST = (
    "Generate a source-grounded developer wiki for this repository. Cover the "
    "architecture, runtime flow, local API, data model, dashboard pages and "
    "guided user flows, Agentero relationship maps, tests, privacy boundaries, "
    "and deployment checks. Prefer concise linked Markdown pages with source "
    "evidence. Do not read or document secrets, local databases, generated "
    "artifacts, or the _local directory."
)


def repository_root() -> Path:
    return Path(__file__).resolve().parents[1]


def repo_relative_path(root: Path, value: str) -> str:
    """Validate and normalize an OpenWiki repository-relative directory."""

    raw = Path(value)
    if raw.is_absolute():
        raise ValueError("--wiki-dir must be repository-relative")
    resolved = (root / raw).resolve()
    try:
        relative = resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError("--wiki-dir must stay inside the repository") from exc
    if relative == Path("."):
        raise ValueError("--wiki-dir cannot be the repository root")
    return relative.as_posix()


def find_openwiki(explicit: str | None) -> str:
    candidates = [explicit] if explicit else []
    candidates.extend(["openwiki", "openwiki.cmd"])
    for candidate in candidates:
        if not candidate:
            continue
        found = shutil.which(candidate)
        if found:
            return found
        if explicit and Path(candidate).exists():
            return str(Path(candidate).resolve())
    raise RuntimeError(
        "OpenWiki was not found on PATH. Install it with Node.js 22.22.0 or "
        "newer, for example: npm install -g openwiki"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate or update the optional OpenWiki for this repository."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--init",
        action="store_true",
        help="regenerate the wiki from scratch (preserving OpenWiki instructions)",
    )
    mode.add_argument(
        "--update",
        action="store_true",
        help="update an existing managed wiki",
    )
    parser.add_argument(
        "--language",
        default=os.environ.get("OPENWIKI_LANGUAGE", DEFAULT_LANGUAGE),
        help=f"BCP-47 output locale (default: {DEFAULT_LANGUAGE})",
    )
    parser.add_argument(
        "--wiki-dir",
        default=os.environ.get("OPENWIKI_WIKI_DIR", str(DEFAULT_WIKI_DIR)),
        help="repository-relative output directory (default: docs/openwiki)",
    )
    parser.add_argument(
        "--openwiki",
        default=os.environ.get("OPENWIKI_BIN"),
        help="path or command name for the OpenWiki executable",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the command without running OpenWiki",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = repository_root()
    try:
        wiki_dir = repo_relative_path(root, args.wiki_dir)
        executable = args.openwiki or "openwiki"
        if not args.dry_run:
            executable = find_openwiki(executable)
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    output_dir = root / Path(wiki_dir)
    if args.update:
        action = "--update"
    elif args.init:
        action = "--init"
    else:
        # Make the helper convenient for both a new checkout and a scheduled
        # refresh: an existing OpenWiki index is updated, otherwise it is
        # initialized.
        action = "--update" if (output_dir / "index.md").exists() else "--init"

    command = [
        executable,
        action,
        "--language",
        args.language,
        "--wiki-dir",
        wiki_dir,
        GENERATION_REQUEST,
    ]
    verb = "Initializing" if action == "--init" else "Updating"
    print(f"{verb} OpenWiki in {wiki_dir} ...")
    if args.dry_run:
        print(" ".join(_quote(part) for part in command))
        return 0
    completed = subprocess.run(command, cwd=root, check=False)
    return completed.returncode


def _quote(value: str) -> str:
    """Return a readable shell-style argument for dry-run output."""

    if any(char.isspace() for char in value) or '"' in value:
        return '"' + value.replace('"', '\\"') + '"'
    return value


if __name__ == "__main__":
    raise SystemExit(main())
