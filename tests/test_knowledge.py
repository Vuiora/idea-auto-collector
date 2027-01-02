"""Exercise note tracking in temporary local libraries, without external requests."""

import json
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from idea_collector.app import collect, make_server
from idea_collector.conversations.reports import import_candidates
from idea_collector.knowledge import Knowledge
from idea_collector.store import Radar


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        self.store = Radar(root / "board.db", seed=False)
        self.library = Knowledge(self.store)
        self.vault = root / "My notes"
        self.vault.mkdir()
        self.file = self.vault / "个人 & work.md"
        self.write("Private title", "Confidential excerpt")

    def write(self, title, detail):
        self.file.write_text(
            f"---\nid: sample-id\ntags: [idea]\n---\n# {title}\n{detail}\n",
            encoding="utf-8",
        )

    def request(self, action, **kwargs):
        return self.library.request(dict(action=action, **kwargs))

    def connect(self, *, auto=True, tag="#idea"):
        result = self.request(
            "connect", provider="obsidian", root=str(self.vault), tag=tag, auto_import=auto
        )
        self.sid = result["sources"][0]["id"]
        return result["notes"][0]

    def idea(self):
        (idea,) = self.store.state()["ideas"]
        return idea

    def test_running_dashboard_resumes_and_polls_only_enabled_sources(self):
        self.connect()
        self.write("New heading", "While closed")
        with make_server(self.store) as server:
            def tick():
                server.service_actions()
                server.knowledge.worker.join(timeout=5)
                self.assertFalse(server.knowledge.worker.is_alive())

            tick()
            self.assertEqual(self.idea()["detail"], "While closed")
            self.write("New heading", "While running")
            tick()
            self.assertEqual(self.idea()["detail"], "While closed")
            server.knowledge.next_check = 0
            tick()
            self.assertEqual(self.idea()["detail"], "While running")
            self.request("pause", id=self.sid)
            self.write("New heading", "While paused")
            server.knowledge.next_check = 0
            tick()
            self.assertEqual(self.idea()["detail"], "While running")
            self.request("resume", id=self.sid)
            self.assertEqual(self.idea()["detail"], "While paused")

    def test_edit_move_stage_and_restore_preserve_identity(self):
        note = self.connect()
        idea_id = note["idea_id"]
        self.assertEqual(self.idea()["origin"], "知识库")
        self.assertEqual(self.idea()["notes"], {"count": 1, "unavailable": 0})
        revision = self.store.state()["board_revision"]
        self.request("sync", id=self.sid)
        self.assertEqual(self.store.state()["board_revision"], revision)
        for _ in range(2):
            self.store.set_stage("idea", idea_id, "调研中")
        self.file = self.file.rename(self.vault / "移动 & rename.md")
        self.write("New heading", "New content")
        Knowledge(self.store)._refresh()
        self.assertEqual(self.idea()["title"], "New heading")
        self.assertEqual(self.idea()["detail"], "New content")
        self.assertEqual(self.idea()["stage"], "调研中")
        self.file.unlink()
        self.request("sync", id=self.sid)
        self.assertEqual(self.idea()["notes"]["unavailable"], 1)
        self.write("New heading", "New content")
        restored = self.request("sync", id=self.sid)["notes"][0]
        self.assertEqual(restored["id"], note["id"])
        self.assertEqual(restored["idea_id"], idea_id)
        history = self.request("history", idea_id=idea_id)
        (current,) = history["notes"]
        self.assertEqual(current["status"], "present")
        uri = urlsplit(current["uri"])
        self.assertEqual((uri.scheme, uri.netloc), ("obsidian", "open"))
        self.assertEqual(parse_qs(uri.query), {"path": [str(self.file)]})
        events = history["events"]
        self.assertEqual(
            [e["kind"] for e in events],
            ["returned", "missing", "updated", "moved", "stage", "created"],
        )
        self.assertEqual((events[-2]["previous"], events[-2]["current"]), ("待评估", "调研中"))

    def test_digest_move_and_manual_tracking_without_tag(self):
        self.file.write_text("Plain note", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.connect(tag="")
        note = self.connect(auto=False, tag="")
        self.assertIsNone(note["idea_id"])
        self.request("track", id=note["id"])
        self.file.rename(self.vault / "Renamed.md")
        self.request("sync", id=self.sid)
        self.assertEqual(self.idea()["title"], "Renamed")
        self.assertEqual(self.idea()["notes"]["unavailable"], 0)

    def test_duplicate_requires_explicit_link_and_never_overwrites_existing_idea(self):
        run, idea_id = self.store.start("manual", manual={"title": "Private title", "detail": "Original"})
        self.store.finish(run, "ok")
        note = self.connect()
        self.assertIsNone(note["idea_id"])
        with self.assertRaises(ValueError):
            self.request("track", id=note["id"])
        self.request("link", id=note["id"], idea_id=idea_id)
        self.write("Other heading", "Private edit")
        self.request("sync", id=self.sid)
        self.assertEqual(self.idea()["title"], "Private title")
        self.assertEqual(self.idea()["detail"], "Original")
        self.assertEqual(self.request("history", idea_id=idea_id)["notes"][0]["detail"], "Private edit")
        self.request("unlink", id=note["id"])
        self.request("sync", id=self.sid)
        self.assertNotIn("notes", self.idea())
        self.assertEqual(self.request("history", idea_id=idea_id)["notes"], [])

    def test_sync_preserves_merged_conversation_detail(self):
        idea_id = self.connect()["idea_id"]
        report = self.vault.parent / "report.json"
        candidate = {"title": "Conversation", "detail": "Extra context", "category": "其他"}
        report.write_text(json.dumps([candidate]), encoding="utf-8")
        import_candidates(self.store.path, "codex", str(report))
        cid = self.store.conversation_candidates()[0]["id"]
        self.store.review_conversation_candidate(cid, "merge", idea_id)
        self.write("Changed", "New excerpt")
        current = self.request("sync", id=self.sid)["notes"][0]
        self.assertEqual(current["detail"], "New excerpt")
        self.assertIn("Extra context", self.idea()["detail"])

    def test_pause_resume_disconnect_do_not_modify_source_or_remove_idea(self):
        self.connect()
        self.request("pause", id=self.sid)
        self.write("Changed", "Retained")
        original = self.file.read_bytes()
        self.library._refresh()
        self.assertEqual(self.idea()["title"], "Private title")
        with self.assertRaises(ValueError):
            self.request("sync", id=self.sid)
        self.request("resume", id=self.sid)
        self.assertEqual(self.idea()["title"], "Changed")
        self.assertEqual(self.request("disconnect", id=self.sid), {"sources": [], "notes": []})
        self.assertNotIn("notes", self.idea())
        self.assertEqual(self.file.read_bytes(), original)

    def test_incomplete_scan_keeps_last_excerpt_and_does_not_report_deletion(self):
        self.connect()
        with patch("idea_collector.knowledge.scan_notes", side_effect=OSError):
            failed = self.request("sync", id=self.sid)
        self.assertTrue(failed["sources"][0]["error"])
        self.assertEqual(failed["notes"][0]["status"], "present")
        self.file.write_bytes(b"\xff")
        skipped = self.request("sync", id=self.sid)
        self.assertEqual(skipped["sources"][0]["skipped"], 1)
        self.assertEqual(skipped["notes"][0]["status"], "unknown")
        self.assertEqual(self.idea()["detail"], "Confidential excerpt")

    @patch("idea_collector.app.search_projects", return_value=[])
    @patch("idea_collector.app.search_papers", return_value=[])
    def test_only_explicit_terms_can_leave_the_board(self, papers, projects):
        idea_id = self.connect()["idea_id"]
        self.assertEqual(self.idea()["query"], "")
        with self.assertRaises(ValueError):
            self.store.start("retry", idea_id=idea_id)
        collect(self.store, self.store.start("bulk"))
        collect(self.store, self.store.start("explicit", idea_id=idea_id, query="public query"))
        collect(self.store, self.store.start("bulk again"))
        for search in (papers, projects):
            search.assert_called_once_with("public query", limit=3)
        safe = self.store.assistant_state()
        self.assertNotIn("notes", safe["ideas"][0])
        for secret in ("Private title", "Confidential excerpt", "public query", self.file.name):
            self.assertNotIn(secret, str(safe))
            self.assertNotIn(secret, str(self.store.brief()))

    def test_local_api_requires_matching_origin_even_for_listing(self):
        self.connect()
        with make_server(self.store) as server:
            port = server.server_port
            origin = f"http://127.0.0.1:{port}"
            for supplied, status in ((None, 403), ("https://example.org", 403), (origin, 200)):
                headers = {"Content-Type": "application/json"}
                if supplied:
                    headers["Origin"] = supplied
                thread = Thread(target=server.handle_request, daemon=True)
                thread.start()
                with closing(HTTPConnection("127.0.0.1", port, timeout=5)) as conn:
                    conn.request("POST", "/api/knowledge", json.dumps({"action": "list"}), headers)
                    response = conn.getresponse()
                    self.assertEqual(response.status, status)
                    self.assertEqual("Private title" in response.read().decode(), status == 200)
                thread.join(timeout=5)
