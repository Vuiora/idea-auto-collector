"""Safe incremental scanning and local candidate extraction."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping

from .adapters import AdapterRegistry, make_default_registry
from .redaction import content_hash, message_hash, redact_text
from .types import Cursor, RawTurn, ScanIssue, ScannedTurn, ScanResult, SourceFile


class PathPolicyError(ValueError):
    """Raised when a configured source escapes its allowed root."""


@dataclass(frozen=True)
class SourceConfig:
    """A user-approved local source root."""

    provider: str
    root: Path
    enabled: bool = True
    allow_symlinks: bool = False
    include_roles: tuple[str, ...] = ("user",)
    max_message_chars: int = 100_000
    metadata: Mapping[str, Any] = field(default_factory=dict)


def source_key(provider: str, root: Path, path: Path) -> str:
    """Return a stable, non-path-revealing key for a source file."""

    try:
        relative = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        relative = path.name
    return hashlib.sha256(
        f"{provider}\x1f{root.resolve()}\x1f{relative}".encode("utf-8")
    ).hexdigest()


def _inside(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _stable_stat(path: Path) -> tuple[int, ...] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _opaque_local_value(value: str | None) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    return "local:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


_IDEA_TERMS = re.compile(
    r"(?i)(?:\b(?:idea|feature request|suggestion|proposal|what if|how about|"
    r"i wish|i want to|i'd like|we should|let's|could we|can we|build a|create a|add a)\b|"
    r"灵感|想法|建议|需求|痛点|想做|想要|想开发|希望|可以做|应该做|能不能|"
    r"能否|要不|做一[个套款]|开发一[个套款]|设计一[个套款]|加一[个项]|增加|新增|实现一个)"
)
_INJECTED = re.compile(
    r"(?im)(?:<\s*/?(?:environment_context|instructions|system[-_]?reminder|"
    r"app-context|command-(?:name|message)|local-command|turn_aborted|"
    r"subagent_notification|automation|external_automation_run|heartbeat|"
    r"developer|task_notification|tool_result|"
    r"system|codex_apps_client_time_context|user_instructions)\b|"
    # A copied task prompt is a regular user message before it is scheduled.
    r"-m\s+idea_collector\s+--(?:import-conversations|scan-local)\b|"
    r"^\s*(?:#+\s*)?(?:AGENTS\.md instructions|automation(?: id| memory| task)?\s*[:：]|"
    r"scheduled task\b|自动化(?:任务)?\s*[:：]|定时任务\s*[:：]|system prompt\b|"
    r"you are (?:codex|chatgpt|claude|an? )|(?:system|developer|tool)\s*[:：]|"
    r"(?:(?:系统)?提示词|prompt|system instructions)\s*[:：]|```|ignore (?:all )?(?:previous|prior) instructions|"
    r"忽略(?:之前|以上|此前).{0,8}指令)|"
    r"(?:^|\n)\s*(?:Automation ID|Last run|Current time|Workspace roots):)"
)


@lru_cache(maxsize=1)
def _dashboard_prompts() -> frozenset[str]:
    """Recognize copied prompt bodies without rejecting discussion of the app."""
    path = Path(__file__).resolve().parents[1] / "static" / "prompts.md"
    try:
        guide = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return frozenset()
    return frozenset(
        content_hash(redact_text(body))
        for body in re.findall(r"```text\n(.*?)\n```", guide, re.S)
    )


def _candidate_from_turn(turn: ScannedTurn) -> dict[str, Any] | None:
    if turn.role != "user" or len(turn.text.strip()) < 8:
        return None
    if re.search(
        r"(?i)(?:给我|帮我(?:找|想|生成)|推荐|收集|搜集|提供).{0,12}(?:灵感|建议|想法|提示词)|"
        r"(?:give me|generate|brainstorm|suggest|collect|find)\b.{0,25}\b(?:ideas?|suggestions?|prompts?)\b",
        turn.text,
    ):
        return None
    score = 0.35
    if _IDEA_TERMS.search(turn.text):
        score += 0.45
    if "?" in turn.text or "？" in turn.text:
        score += 0.05
    if len(turn.text) > 4_000:
        score -= 0.15
    score = max(0.0, min(1.0, score))
    if score < 0.55:
        return None
    first_line = next(
        (line.strip(" -*#\t") for line in turn.text.splitlines() if line.strip()),
        "",
    )
    title = re.split(r"[。！？.!?\n]", first_line, maxsplit=1)[0].strip()
    title = title[:60].strip() or "未命名对话灵感"
    detail = turn.text[:500].strip()
    return {
        "provider": turn.provider,
        "conversation_id": turn.conversation_id,
        "message_id": turn.message_id,
        "title": title,
        "detail": detail,
        "score": round(score, 4),
        "content_hash": turn.content_hash,
        "canonical_hash": turn.content_hash,
        "message_hash": turn.message_hash,
        "created_at": turn.created_at,
        "source_locator": turn.turn.source_locator,
    }


def candidates_from_turns(turns: Iterable[ScannedTurn]) -> list[dict[str, Any]]:
    """Group redacted messages while preserving their individual evidence."""
    grouped = {}
    for turn in turns:
        candidate = _candidate_from_turn(turn)
        if candidate is None:
            continue
        digest = candidate["canonical_hash"]
        if digest not in grouped:
            grouped[digest] = dict(candidate, evidence=[])
        grouped[digest]["evidence"].append(
            dict(
                provider=turn.provider,
                conversation_id=turn.conversation_id,
                message_id=turn.message_id,
                message_hash=turn.message_hash,
                redacted_excerpt=turn.text[:500],
                created_at=turn.created_at,
                locator_hash=turn.source_locator,
            )
        )
    return list(grouped.values())


class ConversationScanner:
    """Scan approved roots while keeping raw text out of the result."""

    def __init__(
        self,
        *,
        registry: AdapterRegistry | None = None,
        allowed_roots: Iterable[Path] | None = None,
        extract_candidates: bool = True,
    ):
        self.registry = registry or make_default_registry()
        self.allowed_roots = tuple(
            Path(root).expanduser().resolve() for root in (allowed_roots or ())
        )
        self.extract_candidates = extract_candidates

    def _check_root(self, root: Path) -> Path:
        root = Path(root).expanduser()
        if not root.exists():
            raise PathPolicyError("对话来源不存在")
        resolved = root.resolve()
        if self.allowed_roots and not any(
            _inside(allowed, resolved) for allowed in self.allowed_roots
        ):
            raise PathPolicyError("对话来源超出允许的本地根目录")
        return resolved

    @staticmethod
    def _check_source_file(
        root: Path, source: SourceFile, allow_symlinks: bool
    ) -> None:
        path = source.path
        if not _inside(root, path):
            raise PathPolicyError("适配器返回了根目录之外的文件")
        if not allow_symlinks and (
            path.is_symlink()
            or any(part.is_symlink() for part in path.parents if part != root)
        ):
            raise PathPolicyError("默认拒绝通过符号链接读取对话文件")

    @staticmethod
    def _coerce_cursor(value: Cursor | Mapping[str, Any] | None) -> Cursor:
        if isinstance(value, Cursor):
            return value
        return Cursor.from_dict(value)

    def scan(
        self,
        sources: Iterable[SourceConfig],
        cursors: Mapping[str, Cursor | Mapping[str, Any]] | None = None,
    ) -> ScanResult:
        """Scan sources and return redacted turns plus new cursors.

        ``cursors`` is keyed by :func:`source_key`.  A caller can serialize
        ``result.cursors`` with ``Cursor.to_dict`` and pass it to the next run.
        """

        source_list = [source for source in sources if source.enabled]
        providers = {source.provider for source in source_list}
        result = ScanResult(provider=",".join(sorted(providers)))
        cursors = cursors or {}
        seen_messages: set[tuple[str, str, str]] = set()

        for config in source_list:
            try:
                root = self._check_root(config.root)
                adapter = self.registry.get(config.provider)
                source_files = adapter.discover(root)
            except (OSError, ValueError, RuntimeError) as exc:
                result.issues.append(
                    ScanIssue(
                        config.provider,
                        "",
                        str(exc)
                        if isinstance(exc, PathPolicyError)
                        else "无法读取对话来源",
                    )
                )
                continue
            for source in source_files:
                result.source_files += 1
                key = ""
                try:
                    self._check_source_file(root, source, config.allow_symlinks)
                    key = source_key(config.provider, root, source.path)
                    cursor = self._coerce_cursor(cursors.get(key))
                    before = _stable_stat(source.path)
                    if before is None:
                        raise OSError
                    turns, new_cursor, issues = adapter.read(source, cursor)
                    if before != _stable_stat(source.path):
                        result.issues.append(
                            ScanIssue(
                                config.provider,
                                key,
                                "文件在扫描时仍在变化，已跳过",
                            )
                        )
                        result.cursors[key] = cursor
                        continue
                    result.issues.extend(replace(issue, path=key) for issue in issues)
                    result.cursors[key] = new_cursor
                    result.records_seen += max(
                        len(turns), new_cursor.line - cursor.line
                    )
                    codex_forms = {}
                    for raw in turns:
                        if raw.role != "user" or raw.role not in config.include_roles:
                            continue
                        if not isinstance(raw.text, str) or _INJECTED.search(raw.text):
                            continue
                        text = raw.text[: config.max_message_chars]
                        redacted = redact_text(text)
                        if not redacted.strip():
                            continue
                        digest = content_hash(redacted)
                        if digest in _dashboard_prompts():
                            continue
                        locator = _opaque_local_value(f"{key}:{raw.source_locator}")
                        normalized_turn = RawTurn(
                            provider=raw.provider,
                            conversation_id=raw.conversation_id,
                            message_id=raw.message_id,
                            role=raw.role,
                            text=redacted,
                            created_at=raw.created_at,
                            updated_at=raw.updated_at,
                            project_path=_opaque_local_value(raw.project_path),
                            source_locator=locator,
                        )
                        scanned = ScannedTurn(
                            turn=normalized_turn,
                            content_hash=digest,
                            message_hash=message_hash(
                                raw.provider,
                                raw.conversation_id,
                                raw.message_id,
                                redacted,
                            ),
                        )
                        identity = (
                            scanned.provider,
                            scanned.conversation_id,
                            scanned.message_id,
                        )
                        if scanned.provider == "codex":
                            form = raw.metadata.get("form")
                            thread_text = (
                                scanned.conversation_id,
                                scanned.content_hash,
                            )
                            previous = codex_forms.get(thread_text)
                            if previous and previous[0] != form:
                                # A rollout can log the same input twice, with
                                # a usable timestamp on only one representation.
                                prior = result.turns[previous[1]]
                                if not prior.created_at and scanned.created_at and (
                                    identity not in seen_messages
                                    or prior.message_id == scanned.message_id
                                ):
                                    result.turns[previous[1]] = scanned
                                seen_messages.add(identity)
                                continue
                            if identity not in seen_messages:
                                codex_forms[thread_text] = (form, len(result.turns))
                        if identity in seen_messages:
                            continue
                        seen_messages.add(identity)
                        result.turns.append(scanned)
                except (OSError, ValueError, RuntimeError) as exc:
                    result.issues.append(
                        ScanIssue(
                            config.provider,
                            key,
                            str(exc)
                            if isinstance(exc, PathPolicyError)
                            else "无法读取文件",
                        )
                    )
        if self.extract_candidates:
            result.candidates = candidates_from_turns(result.turns)
        return result
