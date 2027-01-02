"""Read-only adapters for explicit exports and native Codex rollouts."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .redaction import content_hash, redact_text
from .types import Cursor, RawTurn, ScanIssue, SourceFile

try:
    from compression import zstd  # Python 3.14+
except ImportError:
    try:
        import zstandard as zstd  # Optional on older Python installations
    except ImportError:
        zstd = None


def _anchor(stream, offset: int) -> str:
    """Check both ends of the committed prefix to detect log rotation."""
    stream.seek(0)
    start = stream.read(min(4096, offset))
    stream.seek(max(0, offset - 4096))
    end = stream.read(min(4096, offset))
    return hashlib.sha256(start + end).hexdigest()


_VISIBLE_TYPES = {"text", "input_text", "output_text", "parts", "multimodal_text"}


def _visible_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(filter(None, map(_visible_text, content)))
    if isinstance(content, dict):
        # Check the envelope before descending into parts. Both fields can
        # identify tool results, thinking blocks or attachments.
        for field in ("type", "content_type"):
            if field in content and str(content[field]).lower() not in _VISIBLE_TYPES:
                return ""
        value = content.get("text")
        if str(content.get("type", "")).lower() == "parts" or not value:
            return _visible_text(content.get("parts"))
        return value if isinstance(value, str) else ""
    return ""


def _timestamp(record: Mapping[str, Any]) -> str | None:
    for key in ("timestamp", "created_at", "createdAt", "updated_at", "at", "time"):
        value = record.get(key)
        if isinstance(value, str):
            try:
                datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                continue
            return value
        if type(value) in (int, float):
            try:
                if value > 10**11:
                    value /= 1000
                return datetime.fromtimestamp(value, timezone.utc).isoformat()
            except (OverflowError, OSError, ValueError):
                continue
    return None


def _safe_id(*values: Any, fallback: str = "") -> str:
    # Some exports use zero-based numeric IDs. Do not skip zero via `or`.
    for value in values:
        if type(value) not in (str, int):
            continue
        text = str(value).strip()
        if re.fullmatch(r"[\w.-]{1,160}", text) and redact_text(text) == text:
            return text
    return fallback


def _automatic(record: Mapping[str, Any]) -> bool:
    if any(
        record.get(k)
        for k in (
            "isMeta",
            "isSidechain",
            "is_automation",
            "isSynthetic",
            "automation_id",
        )
    ):
        return True
    for name in ("source", "thread_source", "origin", "trigger", "turn_trigger"):
        value = record.get(name)
        if isinstance(value, (dict, str)) and re.search(
            r"automation|scheduled|subagent|agent_spawn|heartbeat|background_task",
            str(value),
            re.I,
        ):
            return True
    return False


def _generic_turn(record, provider, conversation_id, line):
    if _automatic(record):
        return None
    data = record.get("message") if isinstance(record.get("message"), dict) else record
    if _automatic(data):
        return None
    role = (
        data.get("role")
        or record.get("role")
        or record.get("sender")
        or record.get("author")
        or record.get("type")
    )
    if isinstance(role, dict):
        role = role.get("role") or role.get("type")
    role = str(role).strip().lower()
    if role in {"human", "user_message"}:
        role = "user"
    if role != "user":
        return None
    content = data.get("content")
    if (
        isinstance(content, dict)
        and "parts" in content
        and "type" not in content
        and "content_type" not in content
    ):
        content = content["parts"]
    if content is None or content == []:
        content = data.get("text") or data.get("parts") or record.get("message")
    text = _visible_text(content)
    if not text.strip():
        return None
    identifier = _safe_id(
        record.get("uuid"),
        data.get("id"),
        record.get("id"),
        record.get("message_id"),
        record.get("messageId"),
    )
    thread = _safe_id(
        data.get("conversation_id"),
        record.get("conversation_id"),
        record.get("conversationId"),
        record.get("session_id"),
        record.get("sessionId"),
        fallback=conversation_id,
    )
    return RawTurn(
        provider=provider,
        role=role,
        text=text,
        conversation_id=thread,
        message_id=identifier or f"line-{line}-{content_hash(text)[:16]}",
        created_at=_timestamp(record),
        source_locator=str(line),
    )


def _export_records(value, fallback):
    """Handle flat arrays, a single chat, and multi-chat Claude exports."""
    for index, record in enumerate(value if isinstance(value, list) else [value]):
        if isinstance(record, dict):
            children = next(
                (
                    record[k]
                    for k in (
                        "messages",
                        "chat_messages",
                        "turns",
                        "items",
                        "data",
                        "conversation",
                    )
                    if isinstance(record.get(k), list)
                ),
                None,
            )
            if children is not None:
                if not _automatic(record):
                    thread = _safe_id(
                        record.get("conversation_id"),
                        record.get("conversationId"),
                        record.get("session_id"),
                        record.get("sessionId"),
                        record.get("uuid"),
                        record.get("id"),
                        fallback=f"{fallback}-{index}",
                    )
                    for child in children:
                        yield child, thread
                continue
        yield record, fallback


@contextmanager
def _binary_input(path: Path):
    with path.open("rb") as stream:
        if path.suffix.lower() != ".zst":
            yield stream
        else:
            if zstd is None:
                raise OSError("zstd unavailable")
            try:
                with zstd.open(stream, "rb") as reader:
                    yield reader
            except (zstd.ZstdError, EOFError) as exc:
                raise OSError("zstd read failed") from exc


class ConversationAdapter(ABC):
    """Each adapter discovers files and returns records with a proposed cursor."""

    provider = "generic"
    parser_version = "1"

    @abstractmethod
    def discover(self, root: Path) -> list[SourceFile]: ...

    @abstractmethod
    def read(
        self, source: SourceFile, cursor: Cursor
    ) -> tuple[list[RawTurn], Cursor, list[ScanIssue]]: ...


def _directory_link(path: Path) -> bool:
    # A junction can lead back into the approved tree, even to an ancestor.
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or (
        os.name == "nt" and info.st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    )


def _files(root: Path, accepted):
    if root.is_file():
        if accepted(root):
            yield root
        return
    # Never walk junctions or symlinked directories, even for discovery.
    for directory, folders, files in os.walk(root):
        base = Path(directory)
        folders[:] = [
            name
            for name in folders
            if not name.startswith(".")
            and not _directory_link(base / name)
            and (base / name).resolve().is_relative_to(root.resolve())
        ]
        for name in sorted(files):
            path = base / name
            if accepted(path):
                yield path


class JsonlAdapter(ConversationAdapter):
    """Parse JSONL exports and whole JSON conversation snapshots."""

    provider = "jsonl"
    parser_version = "jsonl-3"

    def __init__(self, provider: str = "jsonl"):
        self.provider = provider

    def discover(self, root: Path) -> list[SourceFile]:
        # A generic export grant covers only the format selected in the Inbox.
        suffixes = {".json", ".jsonl"}
        if self.provider in {"json", "jsonl"}:
            suffixes = {"." + self.provider}
        files = _files(Path(root), lambda p: p.suffix.lower() in suffixes)
        return [SourceFile(p, p.suffix.lower()[1:]) for p in sorted(files)]

    def _parse(self, record, state, line, source):
        return _generic_turn(record, self.provider, state["id"], line)

    def _read_snapshot(self, source, state, fingerprint):
        with source.path.open("r", encoding="utf-8-sig") as handle:
            value = json.load(handle)
        turns, issues = [], []
        count = 0
        for count, (record, thread) in enumerate(
            _export_records(value, state["id"]), 1
        ):
            if not isinstance(record, dict):
                issues.append(
                    ScanIssue(self.provider, "", "跳过非对象 JSON 记录", count)
                )
                continue
            turn = _generic_turn(record, self.provider, thread, count)
            if turn:
                turns.append(turn)
        return (
            turns,
            Cursor(
                line=count,
                fingerprint=fingerprint,
                parser_version=self.parser_version,
                complete=True,
            ),
            issues,
        )

    def read(
        self, source: SourceFile, cursor: Cursor
    ) -> tuple[list[RawTurn], Cursor, list[ScanIssue]]:
        path = source.path
        original = cursor
        try:
            # A replacement can have the same size, timestamp and edge blocks.
            # Resume the previous byte offset only within the original file.
            info = path.stat()
            file_id = f"{info.st_dev}:{info.st_ino}:"
            fingerprint = (
                f"{file_id}{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"
            )
            if (
                cursor.parser_version != self.parser_version
                or not cursor.fingerprint.startswith(file_id)
            ):
                cursor = Cursor()
            elif cursor.complete and cursor.fingerprint == fingerprint:
                return [], cursor, []
            state = {
                "id": source.conversation_id
                or hashlib.sha256(f"{file_id}{path}".encode()).hexdigest()
            }
            if path.suffix.lower() == ".json":
                # Exports can replace arbitrary records. Re-read changed snapshots
                # and let canonical hashes coalesce unchanged candidates.
                return self._read_snapshot(source, state, fingerprint)
            compressed = path.suffix.lower() == ".zst"
            if compressed and zstd is None:
                return (
                    [],
                    original,
                    [
                        ScanIssue(
                            self.provider,
                            "",
                            "读取 zstd 需要 Python 3.14 或 zstandard 包",
                        )
                    ],
                )
            turns, issues = [], []
            with _binary_input(path) as stream:
                if (
                    not compressed
                    and cursor.byte_offset
                    and cursor.byte_offset < info.st_size
                    and _anchor(stream, cursor.byte_offset) == cursor.prefix_hash
                ):
                    line, offset = cursor.line, cursor.byte_offset
                    stream.seek(offset)
                    state["id"] = cursor.conversation_id or state["id"]
                    state["automatic"] = cursor.automatic
                    state["automatic_turn"] = cursor.automatic_turn
                else:
                    line, offset = 0, 0
                    if not compressed:
                        stream.seek(0)
                complete = True
                for raw in stream:
                    try:
                        record = json.loads(raw) if raw.strip() else None
                    except (ValueError, UnicodeError, RecursionError):
                        if not raw.endswith(b"\n") and not compressed:
                            # The writer may still be flushing this JSONL record.
                            complete = False
                            break
                        record = None
                    line += 1
                    offset += len(raw)
                    if not isinstance(record, dict) or (
                        self.provider == "codex" and "type" not in record
                    ):
                        if raw.strip():
                            issues.append(
                                ScanIssue(self.provider, "", "跳过无效 JSON 记录", line)
                            )
                        continue
                    turn = self._parse(record, state, line, source)
                    if turn:
                        turns.append(turn)
                next_cursor = Cursor(
                    line=line,
                    byte_offset=0 if compressed else offset,
                    prefix_hash="" if compressed else _anchor(stream, offset),
                    parser_version=self.parser_version,
                    fingerprint=fingerprint,
                    native_cursor=line,
                    complete=complete,
                    conversation_id=state["id"],
                    automatic=state.get("automatic", False),
                    automatic_turn=state.get("automatic_turn", False),
                )
            return turns, next_cursor, issues
        except (OSError, ValueError, UnicodeError, RecursionError, EOFError):
            return (
                [],
                original,
                [ScanIssue(self.provider, "", "文件读取失败，保留上次进度")],
            )


class JsonAdapter(JsonlAdapter):
    parser_version = "json-3"

    def __init__(self, provider: str = "json"):
        super().__init__(provider)


class CodexAdapter(JsonlAdapter):
    """Read Codex session IDs and visible messages, excluding private tooling."""

    provider = "codex"
    parser_version = "codex-rollout-3"
    _name = re.compile(r"rollout-.*\.jsonl(?:\.zst)?$", re.I)

    def __init__(self):
        super().__init__(self.provider)

    def discover(self, root: Path) -> list[SourceFile]:
        root = Path(root).resolve()
        sessions = root / "sessions"
        index = root / "session_index.jsonl"
        ids = set()
        if (
            index.is_file()
            and not index.is_symlink()
            and index.resolve().is_relative_to(root)
        ):
            with index.open("rb") as handle:
                for line in handle:
                    try:
                        record = json.loads(line)
                    except (ValueError, UnicodeError, RecursionError):
                        continue
                    if isinstance(record, dict):
                        identifier = _safe_id(record.get("id"))
                        if identifier:
                            ids.add(identifier)
        if sessions.is_dir():
            if _directory_link(sessions) or not sessions.resolve().is_relative_to(root):
                raise ValueError("会话目录不在授权范围内")
            root = sessions
        result = []
        for path in sorted(_files(root, lambda p: self._name.fullmatch(p.name))):
            stem = path.name.split(".jsonl")[0]
            identifier = stem[-36:]
            if identifier not in ids:
                identifier = (
                    next((i for i in ids if stem.endswith("-" + i)), None)
                    if len(stem) < 60
                    else None
                )
            result.append(SourceFile(path, "codex-rollout", identifier))
        return result

    def _parse(self, record, state, line, source):
        payload = record.get("payload")
        if not isinstance(payload, dict):
            return None
        kind = record.get("type")
        if kind == "session_meta":
            state["id"] = _safe_id(
                payload.get("session_id"), payload.get("id"), fallback=state["id"]
            )
            state["automatic"] = _automatic(payload)
            state["automatic_turn"] = False
            return None
        if kind == "event_msg" and payload.get("type") == "task_started":
            attribution = payload.get("turn_attribution")
            state["automatic_turn"] = _automatic(payload) or (
                isinstance(attribution, dict) and _automatic(attribution)
            )
            return None
        if state.get("automatic") or state.get("automatic_turn") or _automatic(payload):
            return None
        if kind == "response_item" and payload.get("type") == "message":
            data = payload
        elif kind == "event_msg" and payload.get("type") == "user_message":
            data = {
                "id": payload.get("id"),
                "role": "user",
                "text": payload.get("message"),
            }
        elif kind == "event_msg" and payload.get("type") == "item_completed":
            item = payload.get("item")
            if not isinstance(item, dict) or item.get("type") != "UserMessage":
                return None
            data = dict(item, role="user")
        else:
            return None
        turn = _generic_turn(data, self.provider, state["id"], line)
        if turn:
            return replace(turn, created_at=_timestamp(record), metadata={"form": kind})
        return None


class ClaudeAdapter(JsonlAdapter):
    """Read Claude Code transcripts and explicitly exported Claude chats."""

    provider = "claude"
    parser_version = "claude-export-3"

    def __init__(self):
        super().__init__(self.provider)


class AntigravityAdapter(JsonlAdapter):
    """Read an explicit Antigravity JSON or JSONL export directory."""

    provider = "antigravity"
    parser_version = "antigravity-export-3"

    def __init__(self):
        super().__init__(self.provider)


class AdapterRegistry:
    def __init__(self, adapters: Iterable[ConversationAdapter] = ()):
        self._adapters = {adapter.provider: adapter for adapter in adapters}

    def register(self, adapter: ConversationAdapter) -> None:
        self._adapters[adapter.provider] = adapter

    def get(self, provider: str) -> ConversationAdapter:
        try:
            return self._adapters[provider]
        except KeyError:
            raise ValueError("未注册的对话来源") from None

    def providers(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters))


def make_default_registry() -> AdapterRegistry:
    return AdapterRegistry(
        (
            CodexAdapter(),
            ClaudeAdapter(),
            AntigravityAdapter(),
            JsonlAdapter(),
            JsonAdapter(),
        )
    )
