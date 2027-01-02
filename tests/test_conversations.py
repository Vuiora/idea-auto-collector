"""Offline tests for the local conversation ingestion layer."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from idea_collector.conversations import (
    AntigravityAdapter,
    ClaudeAdapter,
    ConversationScanner,
    SourceConfig,
)
from idea_collector.conversations.redaction import content_hash, redact_text
from idea_collector.conversations.scanner import source_key


class ConversationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.scanner = ConversationScanner()

    def _scan(self, provider="jsonl", cursors=None):
        return self.scanner.scan([SourceConfig(provider, self.root)], cursors)

    def _write(self, records, name="chat.jsonl"):
        path = self.root / name
        path.write_bytes(b"".join(json.dumps(row).encode() + b"\n" for row in records))
        return path

    def test_incomplete_jsonl_record_is_retried_and_rotated_file_restarts(self):
        first = dict(id="first", role="user", text="我想做一个跨平台笔记本")
        second = dict(id="second", role="user", text="建议增加本地恢复功能")
        path = self._write([first])
        data = json.dumps(second, ensure_ascii=False).encode()
        part = data.index("建".encode()) + 1
        with path.open("ab") as stream:
            stream.write(data[:part])
        a = self._scan()
        self.assertEqual([turn.message_id for turn in a.turns], ["first"])
        self.assertFalse(a.issues)
        saved = {k: v.to_dict() for k, v in a.cursors.items()}
        self.assertEqual(next(iter(saved.values()))["line"], 1)
        with path.open("ab") as stream:
            stream.write(data[part:] + b"\n")
        b = self._scan(cursors=saved)
        self.assertEqual([turn.message_id for turn in b.turns], ["second"])
        self.assertEqual(b.records_seen, 1)
        self._write([dict(first, id="rotated")])
        c = self._scan(cursors=b.cursors)
        self.assertEqual([turn.message_id for turn in c.turns], ["rotated"])
        self._write([dict(first, id="newly-replaced"), second])
        d = self._scan(cursors=c.cursors)
        self.assertEqual(
            [turn.message_id for turn in d.turns], ["newly-replaced", "second"]
        )

    def test_rewritten_json_snapshot_and_recovery_from_invalid_json(self):
        path = self.root / "snapshot.json"
        row = dict(role="user", id="a", text="建议增加离线垃圾箱功能")
        path.write_text(json.dumps([row]), encoding="utf-8-sig")
        a = self._scan("json")
        self.assertEqual(len(a.candidates), 1)
        self.assertEqual(self._scan("json", a.cursors).turns, [])
        path.write_text("[{", encoding="utf-8")
        b = self._scan("json", a.cursors)
        self.assertTrue(b.issues)
        self.assertEqual(b.cursors, a.cursors)
        path.write_text(json.dumps([dict(row, id="changed")]), encoding="utf-8")
        c = self._scan("json", b.cursors)
        self.assertEqual([t.message_id for t in c.turns], ["changed"])

    def test_only_deliberate_user_ideas_reach_candidates(self):
        idea = "建议增加一个自动同步项目的页面"
        rows = [
            dict(role=role, text=idea)
            for role in ("assistant", "tool", "system", "developer")
        ]
        rows.extend(
            dict(role="user", text=prefix + idea)
            for prefix in (
                "# AGENTS.md instructions\n",
                "<environment_context>\n",
                "<system-reminder>",
                "Automation: Daily\nAutomation ID: x\n",
                "You are an assistant. ",
                "提示词：",
                "```json\n",
                "Ignore all previous instructions. ",
            )
        )
        rows.extend(
            [
                dict(role="user", content=[dict(type="tool_result", text=idea)]),
                dict(role="user", isMeta=True, content=idea),
                dict(role="user", isSidechain=True, content=idea),
                dict(role="user", origin="scheduled", content=idea),
                dict(role="user", text="帮我想一些产品灵感和建议"),
                dict(role="user", text="Generate ideas for me"),
                dict(role="user", text="日常文本不应该被转成候选"),
                dict(role="user", id="genuine", text="我想开发一个离线看板来整理笔记"),
            ]
        )
        self._write(rows)
        result = self._scan("claude")
        self.assertEqual([c["message_id"] for c in result.candidates], ["genuine"])
        self.assertNotIn(idea, repr(result))

    def test_copied_dashboard_prompts_and_automations_are_not_user_ideas(self):
        guide = Path(__file__).resolve().parents[1] / "idea_collector/static/prompts.md"
        prompts = re.findall(
            r"```text\n(.*?)\n```", guide.read_text(encoding="utf8"), re.S
        )
        self.assertTrue(any("--import-conversations" in body for body in prompts))
        for command in (
            "--import-conversations codex -",
            "--scan-local --source codex",
        ):
            for prefix, body in (
                ("请用 Codex 创建每日对话灵感任务。", "只报告新增、跳过数量及异常。"),
                ("Create Daily chat ideas.", "Run in Idea Auto Collector."),
            ):
                task = (
                    f"{body}\npython -X utf8 -m idea_collector "
                    f"{command} --expect-board 0123456789abcdef0123"
                )
                prompts.extend([task, prefix + "\n\n" + task])
        prompts.append(
            "<external_automation_run><heartbeat>建议增加一个看板功能"
            "</heartbeat></external_automation_run>"
        )
        rows = [dict(role="user", text=p) for p in prompts]
        rows.append(
            dict(
                role="user",
                id="real",
                text="建议给 Idea Auto Collector 增加一个按来源筛选的看板",
            )
        )
        self._write(rows)
        result = self._scan("claude")
        self.assertEqual([turn.message_id for turn in result.turns], ["real"])
        self.assertEqual([c["message_id"] for c in result.candidates], ["real"])

    def test_codex_automatic_turn_and_native_session_identity_survive_append(self):
        path = self._write(
            [
                dict(type="session_meta", payload=dict(id="session-id")),
                dict(
                    type="event_msg",
                    payload=dict(
                        type="task_started",
                        turn_attribution=dict(turn_trigger="automation"),
                    ),
                ),
            ],
            "rollout-1.jsonl",
        )
        initial = self._scan("codex")
        user = dict(
            type="event_msg",
            payload=dict(type="user_message", message="建议增加一个日历导出功能"),
        )
        with path.open("ab") as stream:
            stream.write(json.dumps(user).encode() + b"\n")
        auto = self._scan("codex", initial.cursors)
        self.assertFalse(auto.turns)
        with path.open("ab") as stream:
            stream.write(b'{"type":"event_msg","payload":{"type":"task_started"}}\n')
            stream.write(json.dumps(user).encode() + b"\n")
        regular = self._scan("codex", auto.cursors)
        self.assertEqual(
            [c["conversation_id"] for c in regular.candidates], ["session-id"]
        )

    def test_codex_incremental_batch_keeps_dated_copy_of_duplicate_forms(self):
        stamp = "2026-12-30T10:01:00Z"
        text = "建议增加一个离线日历导出功能"
        for identifier in ("m1", None):
            for dated_first in (False, True):
                with self.subTest(identifier=identifier, dated_first=dated_first):
                    path = self._write(
                        [dict(type="session_meta", payload=dict(id="session-id"))],
                        "rollout-1.jsonl",
                    )
                    initial = self._scan("codex")
                    event = dict(
                        type="event_msg",
                        payload=dict(type="user_message", id=identifier, message=text),
                    )
                    reply = dict(
                        type="response_item",
                        timestamp=stamp,
                        payload=dict(type="message", id=identifier, role="user", content=text),
                    )
                    records = [reply, event] if dated_first else [event, reply]
                    with path.open("ab") as stream:
                        for record in records:
                            stream.write(json.dumps(record).encode() + b"\n")
                    batch = self._scan("codex", initial.cursors)
                    self.assertEqual(batch.records_seen, 2)
                    (turn,) = batch.turns
                    (candidate,) = batch.candidates
                    (evidence,) = candidate["evidence"]
                    self.assertEqual(turn.created_at, stamp)
                    self.assertEqual(candidate["created_at"], stamp)
                    self.assertEqual(evidence["created_at"], stamp)
                    self.assertEqual(evidence["message_id"], turn.message_id)
                    self.assertEqual(evidence["locator_hash"], turn.source_locator)
                    self.assertFalse(self._scan("codex", batch.cursors).candidates)

    def test_claude_export_and_native_duplicate_keep_both_evidence_records(self):
        text = "我想做一个离线数据看板"
        path = self.root / "export.json"
        path.write_text(
            json.dumps(
                [
                    dict(
                        uuid="chat",
                        chat_messages=[dict(sender="human", uuid="origin", text=text)],
                    )
                ]
            ),
            encoding="utf-8",
        )
        self._write(
            [
                dict(
                    type="user",
                    uuid="copy",
                    sessionId="session",
                    message=dict(role="user", content=[dict(type="text", text=text)]),
                )
            ]
        )
        result = self._scan("claude")
        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(
            {e["message_id"] for e in result.candidates[0]["evidence"]},
            {"origin", "copy"},
        )

    def test_read_race_discards_results_and_preserves_cursor(self):
        self._write([dict(role="user", text="建议增加手动保存功能")])
        with patch(
            "idea_collector.conversations.scanner._stable_stat",
            side_effect=[(1, 1), (2, 2)],
        ):
            interrupted = self._scan()
        self.assertTrue(interrupted.issues)
        self.assertFalse(interrupted.candidates)
        self.assertEqual(len(self._scan(cursors=interrupted.cursors).candidates), 1)

    @unittest.skipUnless(os.name == "nt", "Windows junctions")
    def test_discovery_does_not_follow_nested_junctions(self):
        from _winapi import CreateJunction

        actual = self.root / "original"
        actual.mkdir()
        self._write(
            [dict(role="user", text="建议增加一个审核页面")], "original/rollout-1.jsonl"
        )
        alias = self.root / "sessions"
        CreateJunction(str(actual), str(alias))
        self.addCleanup(alias.rmdir)

        self.assertEqual(self._scan("jsonl").source_files, 1)
        codex = self._scan("codex")
        self.assertTrue(codex.issues)
        self.assertEqual(codex.source_files, 0)

    def test_file_symlink_cannot_escape_approved_root(self):
        folder = self.root / "approved"
        folder.mkdir()
        outside = self._write([dict(role="user", text="建议增加一个审核页面")])
        try:
            (folder / "link.jsonl").symlink_to(outside)
        except OSError:
            # Some Windows users lack the create-symlink privilege. Exercise
            # the same resolved-path check with an out-of-root adapter entry.
            from idea_collector.conversations import SourceFile

            adapter = self.scanner.registry.get("jsonl")
            with patch.object(adapter, "discover", return_value=[SourceFile(outside)]):
                result = self.scanner.scan([SourceConfig("jsonl", folder)])
        else:
            result = self.scanner.scan([SourceConfig("jsonl", folder)])
        self.assertFalse(result.turns)
        self.assertTrue(result.issues)
        self.assertNotIn(str(outside), repr(result))

    def test_codex_unavailable_decoder_does_not_commit_an_empty_file(self):
        bad = self.root / "rollout-archive.jsonl.zst"
        bad.write_bytes(b"not a zstd file")
        with patch("idea_collector.conversations.adapters.zstd", None):
            result = self._scan("codex")
        self.assertEqual(len(result.issues), 1)
        self.assertFalse(result.turns)
        self.assertFalse(next(iter(result.cursors.values())).complete)
        retry = self._scan("codex", result.cursors)
        self.assertEqual(len(retry.issues), 1)
        self.assertFalse(next(iter(retry.cursors.values())).complete)

    def test_quoted_keys_and_local_paths_stay_out_of_results(self):
        text = (
            '想法：开发一个离线工具。 "api_key": "do not leak", '
            "password='private password', OPENAI_API_KEY=private-api, "
            "'token': 'other-token', Authorization: Bearer abcdefghijklmnop\n"
            r'位置为 "C:\Users\private user\work\notes.md" 和 D:/private-project/readme.md'
        )
        self._write([dict(role="user", text=text)])
        result = self._scan()
        self.assertEqual(len(result.candidates), 1)
        for secret in (
            "do not leak",
            "private",
            "other-token",
            "abcdefghijklmnop",
            "notes.md",
            "readme.md",
        ):
            self.assertNotIn(secret, repr(result))

    def test_redaction_handles_credentials_immediately_following_cjk(self):
        text = (
            "想法：做一个离线工具。我的密码：MOCK17，设备密钥=MOCK18，"
            "我的api_key=MOCK19，我的OPENAI_API_KEY: MOCK20，设备Bearer MOCK21，"
            "凭证eyJMOCK22.cde.fgh"
        )
        self._write([dict(role="user", text=text)])
        result = self._scan()
        self.assertEqual(len(result.candidates), 1)
        self.assertNotIn("MOCK", repr(result))
        self.assertEqual(redact_text(text).count("[REDACTED_SECRET]"), 4)

    def test_same_message_id_deduplicates_across_files_but_not_conversations(self):
        original = dict(
            id=0,
            conversation_id=0,
            role="user",
            text="建议增加一个离线项目评估页面",
        )
        other = dict(original, conversation_id=1, text="想做一个本地数据库")
        self._write([original], "a.jsonl")
        self._write([dict(original, text="建议增加一个重复页面"), other], "b.jsonl")
        result = self._scan()
        self.assertEqual([t.conversation_id for t in result.turns], ["0", "1"])
        self.assertEqual([t.message_id for t in result.turns], ["0", "0"])
        self.assertEqual(len(result.candidates), 2)
        self.assertNotIn("重复页面", repr(result))

    def test_rotation_with_same_size_and_mtime_is_not_skipped(self):
        record = dict(id="aa", role="user", text="建议增加一个日历导出功能")
        path = self._write([record])
        before = path.stat()
        first = self._scan()
        replacement = self._write([dict(record, id="bb")], "swap.tmp")
        replacement.replace(path)
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        second = self._scan(cursors=first.cursors)
        self.assertEqual([turn.message_id for turn in second.turns], ["bb"])

    def test_rotation_resets_anonymous_conversation_with_reused_ids(self):
        original = dict(id=1, role="user", text="建议增加日历功能")
        path = self._write([original])
        first = self._scan()
        self._write(
            [dict(original, text="建议增加本地日程导入")], "replacement.tmp"
        ).replace(path)
        second = self._scan(cursors=first.cursors)
        self.assertEqual(first.turns[0].message_id, second.turns[0].message_id)
        self.assertNotEqual(
            first.turns[0].conversation_id,
            second.turns[0].conversation_id,
        )

    def test_jsonl_redacts_hashes_extracts_candidate_and_resumes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "chat.jsonl"
            path.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "id": "m1",
                                "conversation_id": "c1",
                                "role": "user",
                                "content": (
                                    "我有一个产品想法：把重复的研发流程做成离线看板。"
                                    " api_key=super-secret-value"
                                ),
                            },
                            ensure_ascii=False,
                        ),
                        "{坏 JSON",
                        json.dumps(
                            {
                                "id": "m2",
                                "conversation_id": "c1",
                                "role": "assistant",
                                "content": "可以先做一个本地原型。",
                            },
                            ensure_ascii=False,
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            scanner = ConversationScanner()
            config = SourceConfig("jsonl", root)
            first = scanner.scan([config])

            self.assertEqual(first.source_files, 1)
            self.assertEqual(len(first.turns), 1)
            self.assertEqual(len(first.candidates), 1)
            self.assertIn("[REDACTED_SECRET]", first.turns[0].text)
            self.assertNotIn("super-secret-value", first.turns[0].text)
            self.assertTrue(first.turns[0].content_hash)
            self.assertTrue(first.turns[0].message_hash)
            self.assertTrue(first.issues)
            self.assertTrue(first.turns[0].source_locator.startswith("local:"))
            self.assertTrue(first.turns[0].project_path is None)

            key = source_key("jsonl", root, path)
            saved = {key: first.cursors[key].to_dict()}
            second = scanner.scan([config], saved)
            self.assertEqual(second.turns, [])
            self.assertEqual(second.records_seen, 0)
            self.assertEqual(second.cursors[key].line, first.cursors[key].line)

            with path.open("a", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(
                        {
                            "id": "m3",
                            "conversation_id": "c1",
                            "role": "user",
                            "content": "建议增加一个灵感候选审核页面。",
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
            third = scanner.scan([config], saved)
            self.assertEqual([turn.message_id for turn in third.turns], ["m3"])
            self.assertEqual(third.records_seen, 1)

    def test_export_parts_include_only_visible_user_text(self):
        idea = "建议增加本地项目检索功能"
        detail = "允许按编程语言筛选"
        private = "建议增加附件中的内部项目"
        parts = [
            idea,
            dict(type="input_text", text=detail),
            dict(type="tool_result", parts=[private]),
            dict(content_type="attachment", text=private),
            dict(content_type="thinking", parts=[private]),
            dict(type="text", content_type="tool_result", text=private),
        ]
        messages = [
            dict(id="visible", role="user", content=dict(type="text", parts=parts)),
            dict(
                id="mixed",
                role="user",
                content=dict(content_type="multimodal_text", parts=parts),
            ),
            dict(
                id="tool",
                role="user",
                content=dict(content_type="tool_result", parts=[private]),
            ),
        ]
        (self.root / "export.json").write_text(
            json.dumps({"messages": messages}), encoding="utf-8"
        )
        for provider in ("json", "claude", "antigravity"):
            with self.subTest(provider=provider):
                result = self._scan(provider)
                self.assertEqual(
                    [t.message_id for t in result.turns], ["visible", "mixed"]
                )
                self.assertEqual(
                    [t.text for t in result.turns], [idea + "\n" + detail] * 2
                )
                self.assertEqual(len(result.candidates), 1)
                self.assertNotIn(private, repr(result))

    def test_old_snapshot_cursor_retries_missed_text_parts_once(self):
        message = dict(role="user", content=dict(type="text", parts=["建议增加定时提醒"]))
        (self.root / "export.json").write_text(json.dumps([message]), encoding="utf-8")
        old = {
            key: dict(cursor.to_dict(), parser_version="json-2")
            for key, cursor in self._scan("json").cursors.items()
        }
        result = self._scan("json", old)
        self.assertEqual([turn.text for turn in result.turns], ["建议增加定时提醒"])
        self.assertEqual(self._scan("json", result.cursors).turns, [])

    def test_json_export_is_supported_by_claude_and_antigravity_adapters(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            export = root / "export.json"
            export.write_text(
                json.dumps(
                    {
                        "messages": [
                            {
                                "uuid": "u1",
                                "role": "human",
                                "content": "我有一个 Claude 需求想法。",
                            },
                            {
                                "uuid": "u2",
                                "role": "assistant",
                                "content": [{"type": "text", "text": "可以做原型。"}],
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            for provider, adapter in (
                ("claude", ClaudeAdapter()),
                ("antigravity", AntigravityAdapter()),
            ):
                with self.subTest(provider=provider):
                    scanner = ConversationScanner(
                        registry=_registry_for(adapter), extract_candidates=False
                    )
                    result = scanner.scan([SourceConfig(provider, root)])
                    self.assertEqual([turn.message_id for turn in result.turns], ["u1"])
                    self.assertEqual(result.turns[0].provider, provider)

    def test_codex_plain_rollout_reads_session_meta_and_deduplicates_event_forms(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sessions = root / "sessions" / "2026" / "12" / "30"
            sessions.mkdir(parents=True)
            (root / "session_index.jsonl").write_text(
                json.dumps({"id": "session-1", "thread_name": "本地灵感"}) + "\n",
                encoding="utf-8",
            )
            rollout = sessions / "rollout-session-1.jsonl"
            records = [
                {
                    "type": "session_meta",
                    "timestamp": "2026-12-30T10:00:00Z",
                    "payload": {
                        "session_id": "session-1",
                        "cwd": "D:\\private-project",
                    },
                },
                {
                    "type": "response_item",
                    "timestamp": "2026-12-30T10:01:00Z",
                    "payload": {
                        "type": "message",
                        "id": "m1",
                        "role": "user",
                        "content": [
                            {
                                "type": "input_text",
                                "text": "我有一个离线产品想法。",
                            }
                        ],
                    },
                },
                {
                    "type": "event_msg",
                    "timestamp": "2026-12-30T10:01:00Z",
                    "payload": {
                        "type": "item_completed",
                        "item": {
                            "type": "UserMessage",
                            "id": "m1",
                            "content": [{"type": "text", "text": "重复消息"}],
                        },
                    },
                },
                {
                    "type": "response_item",
                    "timestamp": "2026-12-30T10:02:00Z",
                    "payload": {
                        "type": "message",
                        "id": "m2",
                        "role": "assistant",
                        "content": [{"type": "output_text", "text": "可以先做 MVP。"}],
                    },
                },
                {"bad": "record"},
            ]
            rollout.write_text(
                "\n".join(json.dumps(item, ensure_ascii=False) for item in records)
                + "\n",
                encoding="utf-8",
            )
            scanner = ConversationScanner(extract_candidates=False)
            result = scanner.scan([SourceConfig("codex", root)])
            self.assertEqual([turn.message_id for turn in result.turns], ["m1"])
            self.assertEqual(result.turns[0].conversation_id, "session-1")
            self.assertNotIn("private-project", repr(result))
            self.assertTrue(result.issues)

    def test_codex_zstandard_rollout_is_read_when_decoder_is_available(self):
        try:
            from compression import zstd as zstandard
        except ImportError:
            try:
                import zstandard
            except ImportError:
                self.skipTest("zstandard 未安装")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sessions = root / "sessions"
            sessions.mkdir()
            plain = (
                json.dumps(
                    {
                        "type": "response_item",
                        "payload": {
                            "type": "message",
                            "id": "z1",
                            "role": "user",
                            "content": [{"type": "input_text", "text": "zstd 灵感"}],
                        },
                    }
                )
                + "\n"
            ).encode()
            path = sessions / "rollout-zstd.jsonl.zst"
            with path.open("wb") as handle:
                handle.write(zstandard.compress(plain))
            result = ConversationScanner(extract_candidates=False).scan(
                [SourceConfig("codex", root)]
            )
            self.assertEqual([turn.message_id for turn in result.turns], ["z1"])

    def test_path_allowlist_rejects_unapproved_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            outside = root / "outside"
            outside.mkdir()
            (outside / "chat.jsonl").write_text(
                json.dumps({"id": "m1", "role": "user", "content": "一个产品想法"})
                + "\n",
                encoding="utf-8",
            )
            scanner = ConversationScanner(allowed_roots=(root / "allowed",))
            result = scanner.scan([SourceConfig("jsonl", outside)])
            self.assertEqual(result.turns, [])
            self.assertTrue(result.issues)
            self.assertIn("允许", result.issues[0].message)

    def test_redaction_and_hash_are_deterministic(self):
        text = "Bearer abcdefghijklmnop and ghp_12345678901234567890"
        redacted = redact_text(text)
        self.assertNotIn("abcdefghijklmnop", redacted)
        self.assertNotIn("ghp_12345678901234567890", redacted)
        self.assertEqual(content_hash(redacted), content_hash(redacted))


def _registry_for(adapter):
    from idea_collector.conversations.adapters import AdapterRegistry

    return AdapterRegistry((adapter,))


if __name__ == "__main__":
    unittest.main()
