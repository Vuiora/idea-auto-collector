"""Exercise scheduled client submissions using synthetic reports and local SQLite."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from idea_collector.app import main
from idea_collector.conversations.reports import board_key, import_candidates
from idea_collector.store import Radar


def suggestion(**changes):
    return {
        "title": "离线审阅看板",
        "detail": "把待审阅的变更集中到本地工作台。",
        "category": "技术研究",
        **changes,
    }


def encode(items):
    return json.dumps(items, ensure_ascii=False).encode("utf-8")


class ClientReportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.db = self.root / "board.sqlite3"
        self.report = self.root / "客户端报告.json"
        for name in (
            "socket.getaddrinfo",
            "socket.socket.connect",
            "idea_collector.app.collect",
            "idea_collector.app.search_projects",
            "idea_collector.app.refresh_project",
            "idea_collector.app.search_papers",
            "idea_collector.app.refresh_paper",
            "idea_collector.model.discover",
            "idea_collector.conversations.ConversationScanner.scan",
        ):
            guard = patch(
                name, side_effect=AssertionError(f"Unexpected call to {name}")
            )
            self.addCleanup(guard.stop)
            self.addCleanup(guard.start().assert_not_called)

    def cli(self, *args, stdin=b"", error=None):
        argv = ["idea_collector", "--db", str(self.db), *args]
        with (
            patch("sys.argv", argv),
            io.TextIOWrapper(io.BytesIO(stdin), encoding="utf-8") as stream,
            patch("sys.stdin", stream),
            redirect_stdout(io.StringIO()) as stdout,
            redirect_stderr(io.StringIO()) as stderr,
        ):
            if error:
                with self.assertRaises(SystemExit) as raised:
                    main()
                self.assertEqual(raised.exception.code, 2)
                self.assertIn(error, stderr.getvalue())
                self.assertEqual(stdout.getvalue(), "")
                return
            self.assertEqual(main(), 0)
            self.assertEqual(stderr.getvalue(), "")
            return json.loads(stdout.getvalue())

    def test_stdin_import_is_pending_local_and_does_not_authorize_scanning(self):
        store = Radar(self.db)
        key = board_key(self.db)
        items = [
            suggestion(),
            suggestion(title="图" * 60, detail="样" * 500),
            suggestion(title="周报模板", category="产品设计"),
        ]
        result = self.cli(
            "--import-conversations",
            "codex",
            "-",
            "--expect-board",
            key,
            stdin=encode(items),
        )
        self.assertEqual(result, {"client": "codex", "added": 3, "skipped": 0})
        pending = store.conversation_state()["candidates"]
        self.assertCountEqual(
            [{field: row[field] for field in items[0]} for row in pending],
            items,
        )
        for row in pending:
            self.assertEqual(row["status"], "new")
            self.assertEqual(row["evidence"][0]["provider"], "codex")
        self.assertEqual(store.conversation_sources(), [])
        with store.connect() as db:
            source = db.execute(
                "SELECT root,enabled,consented_at FROM conversation_sources"
            ).fetchone()
            self.assertEqual(tuple(source), ("", 0, None))
        state = store.state()
        self.assertEqual(state["ideas"], [])
        self.assertEqual(state["projects"], [])
        self.assertEqual(len(state["runs"]), 1)
        self.assertTrue(state["runs"][0]["finished"])
        self.assertNotIn(items[0]["title"], str(state))
        self.assertNotIn(items[0]["title"], str(store.brief()))

    def test_bom_file_and_empty_report(self):
        original = b"\xef\xbb\xbf" + encode([suggestion()])
        self.report.write_bytes(original)
        args = ("--import-conversations", "antigravity", str(self.report))
        self.assertEqual(self.cli(*args)["added"], 1)
        self.assertEqual(self.report.read_bytes(), original)
        self.assertEqual(self.cli(*args)["skipped"], 1)
        result = self.cli("--import-conversations", "claude", "-", stdin=b"[]")
        self.assertEqual(result, {"client": "claude", "added": 0, "skipped": 0})
        store = Radar(self.db)
        self.assertEqual(len(store.conversation_candidates()), 1)
        self.assertEqual(len(store.state()["runs"]), 3)

    def test_duplicate_titles_across_clients_preserve_review_and_first_summary(self):
        original = suggestion(title="Local Review")
        revised = suggestion(title="local-review!", detail="重复推送的另一种表述。")

        def submit(client, *items):
            return self.cli("--import-conversations", client, "-", stdin=encode(items))

        self.assertEqual(
            submit("codex", original, revised),
            {"client": "codex", "added": 1, "skipped": 1},
        )
        self.assertEqual(submit("claude", revised)["skipped"], 1)
        store = Radar(self.db)
        (candidate,) = store.conversation_candidates()
        self.assertEqual(candidate["detail"], original["detail"])
        self.assertCountEqual(
            [e["provider"] for e in candidate["evidence"]], ["codex", "claude"]
        )
        store.review_conversation_candidate(candidate["id"], "ignore")
        for client in ("antigravity", "codex"):
            self.assertEqual(submit(client, revised)["added"], 0)
        self.assertEqual(store.conversation_state()["candidates"], [])
        (saved,) = store.conversation_candidates()
        self.assertEqual(saved["id"], candidate["id"])
        self.assertEqual(saved["status"], "dismissed")
        self.assertEqual(saved["detail"], original["detail"])

    def test_redaction_precedes_persistence_and_diagnostics(self):
        item = suggestion(
            title="跟进 sk-testOnlySyntheticKey123",
            detail=(
                "测试 Bearer syntheticBearerValue\n"
                "password=simulatedPassword\n"
                "test-only@example.invalid\n"
                "C:\\Example\\synthetic-private-folder\\file.txt"
            ),
        )
        result = self.cli("--import-conversations", "claude", "-", stdin=encode([item]))
        store = Radar(self.db)
        review = store.conversation_state()
        self.assertEqual(len(review["candidates"]), 1)
        self.assertIn("[REDACTED", str(review))
        visible = str((result, review, store.state(), store.brief()))
        raw = self.db.read_bytes()
        for fragment in (
            "testOnlySyntheticKey123",
            "syntheticBearerValue",
            "simulatedPassword",
            "test-only@example.invalid",
            "synthetic-private-folder",
        ):
            self.assertNotIn(fragment, visible)
            self.assertNotIn(fragment.encode(), raw)

    def test_reject_invalid_reports_before_creating_database(self):
        invalid = [
            b"",
            b"\xff\xfe",
            b"[",
            b"null",
            b"{}",
            b"[null]",
            encode([suggestion()] * 4),
            encode([suggestion(), {"title": "缺少字段"}]),
            encode([suggestion(), suggestion(query="private search")]),
            encode([suggestion(), suggestion(source_url="https://example.invalid/")]),
            json.dumps([suggestion(detail="\ud800")]).encode(),
        ]
        for changes in (
            {"category": "不存在"},
            {"category": None},
            {"title": "  "},
            {"title": "!"},
            {"title": "名" * 61},
            {"title": False},
            {"detail": 123},
            {"detail": "文" * 501},
            {"detail": "bad\0text"},
        ):
            invalid.append(encode([suggestion(), suggestion(**changes)]))
        for index, data in enumerate(invalid):
            with self.subTest(index=index):
                self.report.write_bytes(data)
                with self.assertRaises(ValueError):
                    import_candidates(self.db, "claude", str(self.report))
                self.assertFalse(self.db.exists())
        self.cli("--import-conversations", "unknown", "-", stdin=b"[]", error="客户端")
        self.cli(
            "--import-conversations",
            "codex",
            str(self.root / "missing.json"),
            error="无法读取客户端报告",
        )
        self.assertFalse(self.db.exists())

    def test_duplicate_fields_reject_the_entire_report_before_import(self):
        args = ("--import-conversations", "codex")
        payload = (
            '[{"title":"有效候选","detail":"正常摘要","category":"技术研究"},'
            '{"title":"原始标题","title":"覆盖标题","detail":"另一摘要","category":"产品设计"}]'
        ).encode("utf-8")
        self.report.write_bytes(payload)
        self.cli(*args, str(self.report), error="重复字段")
        self.assertFalse(self.db.exists())

        store = Radar(self.db)
        escaped = payload.replace(b',"title"', br',"\u0074itle"')
        self.cli(*args, "-", stdin=escaped, error="重复字段")
        self.assertEqual(store.conversation_candidates(), [])
        self.assertEqual(store.state()["runs"], [])

    def test_byte_limit_is_enforced_for_both_file_and_stdin(self):
        args = ("--import-conversations", "codex")
        exact = encode([suggestion()]).ljust(32 * 1024)
        oversized = exact + b" "
        self.report.write_bytes(oversized)
        self.cli(*args, str(self.report), error="32 KB")
        self.cli(*args, "-", stdin=oversized, error="32 KB")
        self.assertFalse(self.db.exists())
        self.assertEqual(self.cli(*args, "-", stdin=exact)["added"], 1)

    def test_expect_board_fails_closed_before_any_import_or_scan(self):
        key = board_key(self.db)
        args = ("--import-conversations", "codex", "-")
        payload = encode([suggestion()])
        self.cli(*args, "--expect-board", key, stdin=payload, error="工作台不匹配")
        self.assertFalse(self.db.exists())
        store = Radar(self.db)
        before = store.state()
        other = board_key(self.root / "other.sqlite3")
        self.assertNotEqual(key, other)
        self.assertEqual(key, board_key(self.root / "sub" / ".." / self.db.name))
        self.cli(*args, "--expect-board", other, stdin=payload, error="工作台不匹配")
        self.cli("--scan-local", "--expect-board", other, error="工作台不匹配")
        self.cli("--sync", "--expect-board", key, error="仅用于对话任务")
        self.assertEqual(store.state(), before)
        self.assertEqual(store.conversation_candidates(), [])

    def test_assistant_state_hides_conversation_cards_but_keeps_public_index(self):
        store = Radar(self.db)
        run, public_id = store.start(
            "manual", manual={
                "title": "公开流程灵感",
                "detail": "公开描述",
                "category": "产品设计",
                "query": "workflow automation",
            }
        )
        store.finish(run, "ok")
        source = import_candidates(
            self.db, "codex", self._write_report(
                [suggestion(title="私有对话标题", detail="私有对话描述")]
            )
        )
        self.assertEqual(source["added"], 1)
        candidate = store.conversation_candidates()[0]
        store.review_conversation_candidate(candidate["id"], "accept")
        safe = store.assistant_state()
        self.assertIn("公开流程灵感", str(safe))
        self.assertIn(public_id, [item["id"] for item in safe["ideas"]])
        self.assertNotIn("私有对话标题", str(safe))
        self.assertNotIn("私有对话描述", str(safe))
        self.assertNotIn("私有对话标题", str(store.brief()))

    def _write_report(self, items):
        self.report.write_bytes(encode(items))
        return str(self.report)
