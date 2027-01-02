"""Offline coverage of the database, CLI and review HTTP boundary."""

import io
import json
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stdout
from http.client import HTTPConnection
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch

from idea_collector.app import collect, main, make_server
from idea_collector.conversation_jobs import scan_local
from idea_collector.conversations.reports import board_key
from idea_collector.store import SCHEMA, Radar


class ConversationJobTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.path = self.root / "radar.sqlite3"
        self.store = Radar(self.path, seed=False)
        self.chat = self.root / "messages.jsonl"
        self.append("m1", "想做一个本地项目评估工具。api_key=secret-value")

    def append(self, key, text, day="2025-04-01"):
        record = {
            "id": key,
            "conversation_id": "c1",
            "role": "user",
            "content": text,
            "timestamp": f"{day}T12:00:00",
        }
        with self.chat.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record) + "\n")

    def run_cli(self, *args):
        argv = ["idea_collector", "--db", str(self.path), *args]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()) as stdout:
            self.assertFalse(main())
        return json.loads(stdout.getvalue())

    def test_upgrade_and_cli_date_filter_preserve_unread_records(self):
        old = self.root / "old.sqlite3"
        with closing(sqlite3.connect(old)) as db, db:
            db.executescript(
                SCHEMA.split("CREATE TABLE IF NOT EXISTS conversation_")[0]
            )
            db.execute("INSERT INTO config VALUES('schedule','定时任务')")
        self.path = old
        self.append("m2", "建议增加本地自动化工具。", "2025-04-02")
        self.append("m3", "建议增加本地自动化工具。", "2025-04-01")
        self.run_cli("--add-source", "claude", str(self.root))
        first = self.run_cli(
            "--scan-local", "--source", "claude", "--since", "2025-04-02"
        )
        self.assertEqual(first["candidates"], 1)
        store = Radar(old)
        self.assertEqual(store.state()["schedule"], "定时任务")
        self.assertEqual(len(store.conversation_candidates()[0]["evidence"]), 1)
        self.assertEqual(self.run_cli("--scan-local")["candidates"], 1)
        self.assertEqual(self.run_cli("--scan-local")["records"], 0)
        self.assertEqual(len(store.conversation_candidates()), 2)
        self.assertEqual(
            sum(len(c["evidence"]) for c in store.conversation_candidates()), 3
        )

    def test_since_uses_first_eligible_message_for_the_candidate(self):
        self.append("old", "建议增加 github 项目周报。", "2025-04-01")
        current = "建议增加 GitHub 项目周报。"
        self.append("new", current, "2025-04-02")
        self.append("later", "建议增加 GITHUB 项目周报。", "2025-04-03")
        source = self.store.save_conversation_source("jsonl", str(self.root))
        with patch.object(
            self.store, "save_conversation_scan", wraps=self.store.save_conversation_scan
        ) as save:
            stats = scan_local(self.store, since="2025-04-02")
        self.assertEqual((stats["candidates"], stats["issues"]), (1, 0))
        candidate, = self.store.conversation_candidates()
        self.assertEqual(candidate["title"], current.rstrip("。"))
        self.assertEqual(candidate["detail"], current)
        self.assertCountEqual(
            [entry["message_id"] for entry in candidate["evidence"]], ["new", "later"]
        )
        row, = save.call_args.args[1].candidates
        first = row["evidence"][0]
        for key in ("created_at", "conversation_id", "message_id", "message_hash"):
            self.assertEqual(row[key], first[key])
        self.assertEqual(row["source_locator"], first["locator_hash"])
        self.assertEqual(self.store.conversation_cursors(source["id"]), {})

        self.assertEqual(scan_local(self.store)["candidates"], 1)
        refreshed = next(
            c for c in self.store.conversation_candidates() if c["id"] == candidate["id"]
        )
        self.assertCountEqual(
            [entry["message_id"] for entry in refreshed["evidence"]],
            ["old", "new", "later"],
        )
        self.assertEqual(scan_local(self.store)["records"], 0)

    def test_consent_and_source_boundaries(self):
        for invalid in (
            "relative",
            ".",
            "//server/share",
            self.root.anchor,
            str(self.chat),
            str(self.root / ".."),
            str(self.root.parent / "missing-folder"),
        ):
            with self.assertRaises(ValueError):
                self.store.save_conversation_source("jsonl", invalid)
        source = self.store.save_conversation_source(
            "jsonl", str(self.root), consented=False
        )
        with self.assertRaises(ValueError):
            scan_local(self.store)
        self.store.set_conversation_source(source["id"], consented=True)
        with self.assertRaises(ValueError):
            scan_local(self.store, source="codex")
        with self.assertRaises(ValueError):
            scan_local(self.store, since="bad")
        self.assertEqual(scan_local(self.store)["candidates"], 1)
        self.store.set_conversation_source(source["id"], enabled=False)
        with self.assertRaises(ValueError):
            scan_local(self.store)
        self.store.delete_conversation_source(source["id"])
        self.assertTrue(self.chat.exists())
        self.assertEqual(self.store.conversation_sources(), [])
        self.assertEqual(self.store.conversation_candidates(), [])
        with self.store.connect() as db:
            self.assertFalse(
                db.execute("SELECT * FROM conversation_evidence").fetchall()
            )
            self.assertFalse(
                db.execute("SELECT * FROM conversation_cursors").fetchall()
            )

    @unittest.skipUnless(os.name == "nt", "Windows junctions")
    def test_codex_junction_pins_the_authorized_folder(self):
        from _winapi import CreateJunction

        target = self.root / "exports"
        sessions = target / "sessions"
        sessions.mkdir(parents=True)
        record = dict(
            type="event_msg",
            payload=dict(type="user_message", message="建议增加一个离线看板。"),
        )
        (sessions / "rollout-test.jsonl").write_text(
            json.dumps(record) + "\n", encoding="utf-8"
        )
        alias = self.root / "对话目录"
        CreateJunction(str(target), str(alias))

        source = self.store.save_conversation_source("codex", str(alias))
        self.assertEqual(Path(source["root"]), target)
        again = self.store.save_conversation_source("codex", str(target))
        self.assertEqual(again["id"], source["id"])
        child = self.store.save_conversation_source("json", str(alias / "sessions"))
        self.assertEqual(Path(child["root"]), sessions)

        alias.rmdir()
        result = scan_local(self.store, source="codex")
        self.assertEqual(
            (result["files"], result["candidates"], result["issues"]), (1, 1, 0)
        )

    @unittest.skipUnless(os.name == "nt", "Windows junctions")
    def test_replacement_junction_cannot_redirect_a_scan(self):
        from _winapi import CreateJunction

        target = self.root / "approved"
        target.mkdir()
        other = self.root / "unapproved"
        other.mkdir()
        (other / "messages.jsonl").write_bytes(self.chat.read_bytes())
        self.store.save_conversation_source("jsonl", str(target))
        target.rmdir()
        CreateJunction(str(other), str(target))
        self.addCleanup(target.rmdir)

        result = scan_local(self.store)
        self.assertEqual((result["files"], result["issues"]), (0, 1))
        self.assertFalse(self.store.conversation_candidates())

    @unittest.skipUnless(os.name == "nt", "Windows junctions")
    def test_junction_cannot_authorize_an_entire_drive_or_share(self):
        from _winapi import CreateJunction

        alias = self.root / "volume"
        target = self.root / "exports"
        target.mkdir()
        CreateJunction(str(target), str(alias))
        self.addCleanup(alias.rmdir)
        for destination in (self.root.anchor, r"\\server\share\chats"):
            with (
                self.subTest(destination=destination),
                patch("os.readlink", return_value=destination),
                self.assertRaises(ValueError),
            ):
                self.store.save_conversation_source("codex", str(alias))
        self.assertFalse(self.store.conversation_sources())

    def test_scheduled_scan_respects_selected_export_format_and_board(self):
        (self.root / "export.json").write_text(
            json.dumps([dict(role="user", text="建议增加表单预览功能。")]),
            encoding="utf-8",
        )
        for provider in ("json", "jsonl"):
            self.run_cli("--add-source", provider, str(self.root))
        for provider in ("json", "jsonl"):
            args = ("--scan-local", "--source", provider, "--expect-board", board_key(self.path))
            first = self.run_cli(*args)
            self.assertEqual((first["files"], first["candidates"]), (1, 1))
            self.assertEqual(self.run_cli(*args)["records"], 0)
        candidates = self.store.conversation_candidates()
        self.assertCountEqual(
            [(row["title"], row["evidence"][0]["provider"]) for row in candidates],
            [("建议增加表单预览功能", "json"), ("想做一个本地项目评估工具", "jsonl")],
        )

    def test_idempotence_and_privacy_during_collection(self):
        self.store.save_conversation_source("jsonl", str(self.root))
        self.assertEqual(scan_local(self.store)["candidates"], 1)
        self.append("m1", "想做一个其他项目的看板。")
        self.assertEqual(scan_local(self.store)["candidates"], 0)
        private = "本地项目评估工具"
        self.assertNotIn(private, str(self.store.state()))
        self.assertNotIn(str(self.root), str(self.store.state()))
        local = self.store.conversation_state()
        self.assertIn(private, str(local))
        self.assertNotIn("secret-value", str(local))
        self.assertNotIn(b"secret-value", self.path.read_bytes())
        candidate_id = local["candidates"][0]["id"]
        with (
            patch("idea_collector.app.search_projects", return_value=[]) as match,
            patch("idea_collector.app.search_papers", return_value=[]) as papers,
            patch("idea_collector.model.discover", return_value=[]) as discover,
        ):
            accepted = self.store.review_conversation_candidate(candidate_id, "accept")
            idea = self.store.state()["ideas"][0]
            self.assertEqual(idea["id"], accepted["idea_id"])
            self.assertEqual(idea["query"], "")
            self.assertIsNone(idea["source_url"])
            self.assertEqual(idea["origin"], "对话采集")
            self.assertNotIn(private, str(self.store.brief()))
            for model in (False, True):
                collect(self.store, self.store.start("同步"), model=model)
            self.assertNotIn(private, str(discover.call_args))
            match.assert_not_called()
            papers.assert_not_called()
            with self.assertRaises(ValueError):
                self.store.start("检索", idea_id=idea["id"])
            collect(
                self.store,
                self.store.start("检索", idea_id=idea["id"], query="local kanban"),
            )
            match.assert_called_once_with("local kanban", limit=3)
            papers.assert_called_once_with("local kanban", limit=3)
            collect(self.store, self.store.start("同步"))
            self.assertEqual(match.call_count, 1)
            self.assertEqual(papers.call_count, 1)

    def test_concurrent_scan_and_review(self):
        self.store.save_conversation_source("jsonl", str(self.root))
        blocked = Event()
        released = Event()
        original = self.store.save_conversation_scan

        def pause(*args):
            blocked.set()
            released.wait(timeout=5)
            return original(*args)

        def review(candidate_id):
            try:
                return self.store.review_conversation_candidate(candidate_id, "accept")
            except ValueError:
                return None

        with (
            ThreadPoolExecutor(max_workers=2) as pool,
            patch.object(self.store, "save_conversation_scan", side_effect=pause),
        ):
            first = pool.submit(scan_local, self.store)
            self.assertTrue(blocked.wait(timeout=5))
            try:
                with self.assertRaises(ValueError):
                    scan_local(Radar(self.path))
            finally:
                released.set()
            self.assertEqual(first.result()["candidates"], 1)
            candidate_id = self.store.conversation_candidates()[0]["id"]
            results = list(pool.map(review, [candidate_id, candidate_id]))
        self.assertEqual(sum(bool(result) for result in results), 1)
        self.assertEqual(len(self.store.state()["ideas"]), 1)

    def test_local_http_review(self):
        server = make_server(self.store)
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"

        def request(route="", payload=None, status=200, caller=origin):
            headers = {"Content-Type": "application/json"}
            if caller:
                headers["Origin"] = caller
            with closing(HTTPConnection(*server.server_address, timeout=5)) as conn:
                conn.request(
                    "POST" if payload is not None else "GET",
                    "/api/conversations" + route,
                    json.dumps(payload) if payload is not None else None,
                    headers,
                )
                response = conn.getresponse()
                result = json.loads(response.read())
                self.assertEqual(response.status, status, result)
                return result

        self.append("m2", "希望支持离线批量导入项目。")
        self.append("m3", "建议开发一个其他的模块。")
        self.append("m4", "希望支持显示文档链接。")
        request(status=403, caller="https://example.org")
        request("/scan", {}, 403, caller=None)
        request("/scan", {"root": str(self.root)}, 400)
        source = {"provider": "jsonl", "root": str(self.root)}
        request("/sources", source, 400)
        request("/sources", dict(source, consented=True))
        finished = Event()
        finish = self.store.finish

        def record(*args):
            finish(*args)
            finished.set()

        with patch.object(self.store, "finish", record):
            job = request("/scan", {}, 202)
            self.assertTrue(finished.wait(5))
        state = request()
        self.assertEqual(state["scan"]["id"], job["run"])
        self.assertFalse(state["scan"]["running"])
        first, second, third, fourth = state["candidates"]
        action = {"id": first["id"], "action": "accept"}
        request("/candidates", action, 403, caller=None)
        request("/candidates", dict(action, id=True), 400)
        accepted = request("/candidates", action)
        request("/candidates", action, 400)
        merge = {"id": second["id"], "action": "merge"}
        request("/candidates", dict(merge, idea_id=999), 400)
        request("/candidates", dict(merge, idea_id=accepted["idea_id"]))
        request("/candidates", {"id": third["id"], "action": "ignore"})
        request("/candidates", {"id": fourth["id"], "action": "delete"})
        self.assertEqual(request()["candidates"], [])
        self.assertIn(second["detail"], self.store.state()["ideas"][0]["detail"])
        self.assertEqual(len(self.store.conversation_candidates()), 3)
