"""Local-only fixtures for the Markdown vault reader."""

import hashlib
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from idea_collector import vault_reader as reader


class VaultReaderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(content.encode("utf-8"))
        return path

    def scan(self, tag="idea", provider="obsidian"):
        return reader.scan_notes(str(self.root), provider, tag)

    def test_obsidian_metadata_title_digest_and_excerpt(self):
        path = self.write(
            "ideas/first.md",
            "\ufeff---\ntitle: Hidden\nid: 'stable-id'\ntags: [Other, \"Idea\"]\n"
            "private: hidden\n---\n# **Weekly digest**\n"
            "Follow [[Research|papers]] and [releases](https://example.org).\n"
            "```js\nalert(1)\n```\n# Another heading\n",
        )
        self.write("中文.MD", "---\ntitle: 灵感\nTags:\n  - 其他\n  - idea\n---\n正文")
        self.write("other.md", "---\ntitle: '#idea'\ntags: [notidea]\n---\n无此标签")
        notes, skipped = self.scan("#idea")
        self.assertEqual(skipped, 0)
        self.assertEqual([row["path"] for row in notes], ["ideas/first.md", "中文.MD"])
        first, second = notes
        self.assertEqual(first["title"], "Weekly digest")
        self.assertEqual(first["detail"], "Follow papers and releases. Another heading")
        self.assertEqual(first["uid"], "stable-id")
        self.assertEqual(first["digest"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertIsNotNone(datetime.fromisoformat(first["modified"]).tzinfo)
        self.assertEqual(
            (second["title"], second["detail"], second["uid"]), ("灵感", "正文", "")
        )

    def test_logseq_properties_and_blocks(self):
        self.write(
            "pages/one.md",
            "title:: Weekly notes\nid:: page-123\ntags:: [[idea]], #another\n"
            "- Project details\n  id:: a-block\n  - Follow repo\n",
        )
        self.write(
            "journals/2026_06_18.md", "- # My idea\n  - #[[idea]]\n  id:: block-111"
        )
        notes, skipped = self.scan(provider="logseq")
        self.assertEqual(skipped, 0)
        daily, page = notes
        self.assertEqual((daily["title"], daily["uid"]), ("My idea", ""))
        self.assertEqual((page["title"], page["uid"]), ("Weekly notes", "page-123"))
        self.assertEqual(page["detail"], "Project details Follow repo")

    def test_exact_tags_ignore_code_and_urls(self):
        self.write("match.md", "笔记 #灵感/周报。")
        self.write("child.md", "#灵感/周报/设计 #灵感/周报-项目 #灵感/周报单")
        self.write("code.md", "```python\n#灵感/周报\n```\n~~~\n#灵感/周报\n~~~")
        self.write(
            "inline.md", "read `#灵感/周报` https://example.org/#灵感/周报 \\#灵感/周报"
        )
        self.write("indent.md", "    #灵感/周报")
        notes, skipped = self.scan("灵感/周报", "markdown")
        self.assertEqual(skipped, 0)
        self.assertEqual([n["title"] for n in notes], ["match"])

    def test_filter_tag_is_not_part_of_the_idea_title_or_excerpt(self):
        self.write("weekly.md", "# Weekly notes #idea\n#idea\nWrite a digest #other")
        notes, _ = self.scan("idea")
        self.assertEqual(notes[0]["title"], "Weekly notes")
        self.assertEqual(notes[0]["detail"], "Write a digest #other")

    def test_all_notes_and_limits(self):
        self.write("1.md", "# " + "例" * 99 + "\n" + "a" * 1000)
        self.write("2.md", "No title")
        for name in (
            ".obsidian/a.md",
            "logseq/bak/old.md",
            "backup/notes.md",
            ".x.md",
            "x.txt",
        ):
            self.write(name, "ignored")
        notes, skipped = self.scan("")
        self.assertEqual(skipped, 0)
        self.assertEqual(len(notes), 2)
        self.assertEqual(len(notes[0]["title"]), 60)
        self.assertEqual(len(notes[0]["detail"]), 500)
        self.assertEqual(notes[1]["title"], "2")
        for limit in ("MAX_FILES", "MAX_TOTAL_BYTES", "MAX_ENTRIES"):
            with (
                self.subTest(limit=limit),
                patch.object(reader, limit, 1),
                self.assertRaises(ValueError),
            ):
                self.scan("")

    def test_incomplete_read_cannot_look_like_an_empty_vault(self):
        self.write("big.md", "0123456789")
        self.write("unicode.md", "").write_bytes(b"\xff")
        self.write("ok.md", "#idea")
        with patch.object(reader, "MAX_FILE_BYTES", 6):
            notes, skipped = self.scan()
            self.assertEqual(skipped, 2)
            self.assertEqual([row["title"] for row in notes], ["ok"])
        with patch.object(reader, "_read", side_effect=PermissionError()):
            self.assertEqual(self.scan(), ([], 3))
        with (
            patch.object(reader.os, "scandir", side_effect=PermissionError()),
            self.assertRaises(ValueError),
        ):
            self.scan()

    def test_reject_invalid_settings(self):
        path = self.write("note.md", "text")
        self.assertEqual(reader.normalize_root(str(self.root)), str(self.root))
        for root in (
            None,
            "",
            ".",
            "../secrets",
            "//server/share",
            r"\\server\share",
            str(path),
            self.root.anchor,
            str(self.root / "missing"),
            str(self.root / ".."),
        ):
            with self.subTest(root=root), self.assertRaises(ValueError):
                reader.normalize_root(root)
        for tag in (None, "idea,plan", "idea plan", "#", "##idea", "a" * 65, "idea/"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                self.scan(tag)
        with self.assertRaises(ValueError):
            self.scan(provider="other")

    def test_symbolic_links_and_ancestors_are_not_followed(self):
        source = self.write("source/inner/note.md", "#idea")
        link = self.root / "link"
        if os.name == "nt":
            from _winapi import CreateJunction

            try:
                CreateJunction(str(self.root / "source"), str(link))
            except PermissionError as exc:
                self.skipTest(f"Cannot create directory junction: {exc}")
        else:
            link.symlink_to(self.root / "source", target_is_directory=True)
            (self.root / "linked.md").symlink_to(source)
        self.assertEqual([n["path"] for n in self.scan()[0]], ["source/inner/note.md"])
        for folder in (link, link / "inner"):
            with self.assertRaises(ValueError):
                reader.normalize_root(str(folder))

    def test_hard_links_are_skipped(self):
        source = self.write("original.txt", "private")
        try:
            os.link(source, self.root / "linked.md")
        except OSError as exc:
            self.skipTest(f"Cannot create hard links: {exc}")
        self.assertEqual(self.scan(""), ([], 1))
