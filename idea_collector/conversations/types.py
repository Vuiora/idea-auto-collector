"""Data contracts shared by local conversation adapters and the scanner."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping


@dataclass(frozen=True)
class SourceFile:
    """One client-owned file that can be scanned incrementally."""

    path: Path
    kind: str = "jsonl"
    conversation_id: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RawTurn:
    """A client-neutral message extracted from a native transcript record."""

    provider: str
    conversation_id: str
    message_id: str
    role: str
    text: str
    created_at: str | None = None
    updated_at: str | None = None
    project_path: str | None = None
    source_locator: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ScannedTurn:
    """A redacted turn plus hashes used for idempotent ingestion."""

    turn: RawTurn
    content_hash: str
    message_hash: str

    @property
    def provider(self) -> str:
        return self.turn.provider

    @property
    def conversation_id(self) -> str:
        return self.turn.conversation_id

    @property
    def message_id(self) -> str:
        return self.turn.message_id

    @property
    def role(self) -> str:
        return self.turn.role

    @property
    def text(self) -> str:
        return self.turn.text

    @property
    def created_at(self) -> str | None:
        return self.turn.created_at

    @property
    def project_path(self) -> str | None:
        return self.turn.project_path

    @property
    def source_locator(self) -> str | None:
        return self.turn.source_locator


@dataclass
class Cursor:
    """Incremental position for a single source file.

    ``line`` is the number of physical records already examined.  Adapters may
    also fill ``native_cursor`` with a client ordinal or message ID.  Keeping
    both lets a parser change its preferred cursor without losing an
    idempotent fallback.
    """

    line: int = 0
    byte_offset: int = 0
    native_cursor: str | int | None = None
    fingerprint: str = ""
    parser_version: str = "1"
    complete: bool = False
    prefix_hash: str = ""
    conversation_id: str = ""
    automatic: bool = False
    automatic_turn: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "line": self.line,
            "byte_offset": self.byte_offset,
            "native_cursor": self.native_cursor,
            "fingerprint": self.fingerprint,
            "parser_version": self.parser_version,
            "complete": self.complete,
            "prefix_hash": self.prefix_hash,
            "conversation_id": self.conversation_id,
            "automatic": self.automatic,
            "automatic_turn": self.automatic_turn,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "Cursor":
        if not isinstance(data, Mapping):
            return cls()
        line = data.get("line", 0)
        offset = data.get("byte_offset", 0)
        return cls(
            line=line if type(line) is int and line >= 0 else 0,
            byte_offset=offset if type(offset) is int and offset >= 0 else 0,
            native_cursor=data.get("native_cursor"),
            fingerprint=str(data.get("fingerprint") or ""),
            parser_version=str(data.get("parser_version") or "1"),
            complete=bool(data.get("complete", False)),
            prefix_hash=str(data.get("prefix_hash") or ""),
            conversation_id=str(data.get("conversation_id") or ""),
            automatic=bool(data.get("automatic", False)),
            automatic_turn=bool(data.get("automatic_turn", False)),
        )


@dataclass(frozen=True)
class ScanIssue:
    """A recoverable source or record-level error."""

    provider: str
    path: str
    message: str
    line: int | None = None


@dataclass
class ScanResult:
    """Result returned by one scan pass."""

    provider: str
    source_files: int = 0
    records_seen: int = 0
    turns: list[ScannedTurn] = field(default_factory=list)
    cursors: dict[str, Cursor] = field(default_factory=dict)
    issues: list[ScanIssue] = field(default_factory=list)
    candidates: list[dict[str, Any]] = field(default_factory=list)
