"""Import a small, client-curated batch without giving the client a file source."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

from ..config import CATEGORIES, title_key
from ..store import Radar, now
from .redaction import content_hash, redact_text

CLIENTS = {"codex": "Codex", "claude": "Claude", "antigravity": "Antigravity"}
MAX_BYTES = 32 * 1024


def board_key(path: Path) -> str:
    """Catch a task running in a different checkout without copying the DB path."""
    location = os.path.normcase(str(path.resolve()))
    return hashlib.sha256(location.encode("utf-8")).hexdigest()[:20]


class _DuplicateField(Exception):
    pass


def _unique_fields(pairs: list[tuple[str, object]]) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise _DuplicateField
    return fields


def _read_report(report: str) -> list:
    try:
        if report == "-":
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            with Path(report).open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
    except OSError:
        raise ValueError("无法读取客户端报告，请检查文件或标准输入") from None
    if len(raw) > MAX_BYTES:
        raise ValueError("客户端报告不能超过 32 KB")
    try:
        items = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_fields)
    except _DuplicateField:
        raise ValueError("客户端报告中同一候选不能包含重复字段") from None
    except (ValueError, RecursionError):
        raise ValueError("客户端报告必须为 UTF-8 JSON") from None
    if not isinstance(items, list) or len(items) > 3:
        raise ValueError("每次请提供 0 至 3 条候选组成的数组")
    return items


def _candidate(item: dict) -> dict:
    if not isinstance(item, dict) or set(item) != {"title", "detail", "category"}:
        raise ValueError("对话候选仅接收 title、detail 和 category")
    fields = {}
    for key, size in (("title", 60), ("detail", 500), ("category", 20)):
        value = item[key]
        if (
            not isinstance(value, str)
            or not 1 <= len(value.strip()) <= size
            or "\0" in value
            or any(0xD800 <= ord(c) <= 0xDFFF for c in value)
        ):
            raise ValueError(f"请检查 {key}，最多 {size} 个字符")
        fields[key] = redact_text(value.strip())[:size]
    key = title_key(fields["title"])
    if not key or fields["category"] not in CATEGORIES:
        raise ValueError("请检查候选标题与分类")
    # A client may rewrite its summary on every run. Keep the first version
    # and the review decision for a given title across clients and retries.
    digest = content_hash("client-task:" + key)
    return dict(
        fields, conversation_id="client-task", message_id=digest, canonical_hash=digest
    )


def import_candidates(database: Path, client: str, report: str) -> dict:
    if client not in CLIENTS:
        raise ValueError("客户端请选择 codex、claude 或 antigravity")
    items = [_candidate(item) for item in _read_report(report)]
    store = Radar(database)
    stamp = now()
    with store.connect() as db:
        db.execute(
            """INSERT OR IGNORE INTO conversation_sources(provider,root,enabled)
               VALUES(?,'',0)""",
            (client,),
        )
        source_id = db.execute(
            "SELECT id FROM conversation_sources WHERE provider=? AND root=''",
            (client,),
        ).fetchone()[0]
    result = store.save_conversation_scan(source_id, {"candidates": items})
    count = result["candidates"]
    skipped = len(items) - count
    with store.connect() as db:
        db.execute(
            "INSERT INTO runs(label,started,finished,summary) VALUES(?,?,?,?)",
            (
                "客户端导入",
                stamp,
                now(),
                f"{CLIENTS[client]} · 新增 {count} 条候选，跳过 {skipped} 条",
            ),
        )
    return {"client": client, "added": count, "skipped": skipped}
