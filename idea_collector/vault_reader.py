"""Read local Markdown notes without loading plugins or following links."""

from __future__ import annotations

import hashlib
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 128 * 1024 * 1024
MAX_FILES = 10_000
MAX_ENTRIES = 50_000
_EXCLUDED = {"backup", "backups", "bak", "config", "logseq", "node_modules"}


def _linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def normalize_root(root: str) -> str:
    if (
        not isinstance(root, str)
        or "\0" in root
        or root.strip().replace("\\", "/").startswith("//")
    ):
        raise ValueError("知识库目录无效")
    path = Path(root.strip())
    if not path.is_absolute() or not path.name or ".." in path.parts:
        raise ValueError("请填写本地知识库目录的绝对路径")
    if os.name == "nt":
        import ctypes

        # Reject mapped network drives before probing any path on them.
        if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3, 6):
            raise ValueError("请选择本地磁盘上的知识库")
    try:
        current = Path(path.anchor)
        for part in path.parts[1:]:
            current /= part
            info = current.lstat()
            if _linked(info) or not stat.S_ISDIR(info.st_mode):
                raise ValueError("请选择真实的知识库目录，不能使用链接")
        if path.resolve(strict=True) != path:
            raise ValueError("知识库目录不能包含链接")
    except (OSError, RuntimeError) as exc:
        raise ValueError("无法访问知识库目录") from exc
    return str(path)


def normalize_tag(tag: str) -> str:
    if not isinstance(tag, str):
        raise ValueError("知识库标签无效")
    tag = tag.strip()
    if not tag:
        return ""
    tag = tag.removeprefix("#")
    if len(tag) > 64 or not re.fullmatch(r"[\w-]+(?:/[\w-]+)*", tag):
        raise ValueError("请填写单个标签，最多 64 个字符")
    return tag


def _files(root):
    pending = [root]
    entries = files = 0
    try:
        while pending:
            directory = pending.pop()
            if (
                _linked(directory.lstat())
                or directory.resolve(strict=True) != directory
            ):
                raise ValueError("知识库目录已变化，请重试")
            with os.scandir(directory) as iterator:
                for entry in iterator:
                    entries += 1
                    if entries > MAX_ENTRIES:
                        raise ValueError("知识库目录项过多，请选择更小的子目录")
                    if entry.name.startswith((".", "~")):
                        continue
                    path = directory / entry.name
                    info = path.lstat()
                    if (
                        _linked(info)
                        or getattr(info, "st_file_attributes", 0)
                        & stat.FILE_ATTRIBUTE_HIDDEN
                    ):
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        if entry.name.casefold() not in _EXCLUDED:
                            pending.append(path)
                    elif stat.S_ISREG(info.st_mode) and path.suffix.lower() == ".md":
                        files += 1
                        if files > MAX_FILES:
                            raise ValueError("Markdown 笔记过多，请选择更小的子目录")
                        yield path, info
    except (OSError, RuntimeError) as exc:
        # An incomplete directory listing must never be interpreted as deletion.
        raise ValueError("无法完整读取知识库目录，请检查权限后重试") from exc


def _read(path, info):
    if path.resolve(strict=True) != path:
        raise OSError("Note path changed")
    with path.open("rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise OSError("Note replaced")
        data = stream.read(info.st_size + 1)
        if (
            len(data) != info.st_size
            or info.st_mtime_ns != os.fstat(stream.fileno()).st_mtime_ns
        ):
            raise OSError("Note changed during scan")
    text = data.decode("utf-8-sig")
    if "\0" in text:
        raise ValueError("Binary note")
    return text, hashlib.sha256(data).hexdigest()


def _plain(line):
    line = re.sub(r"!?\[\[([^\[\]]+)\]\]", lambda m: m[1].split("|")[-1], line)
    line = re.sub(r"!?\[([^\[\]]*)\]\([^()]*\)", r"\1", line)
    line = re.sub(r"<[^<>]+>", "", line)
    line = re.sub(r"^(?:#+|[-*+])\s+", "", line)
    return " ".join(line.replace("**", "").replace("__", "").split())


def _tagged(value, tag):
    return any(
        part.strip("[]'\"#").casefold() == tag for part in re.split(r"[\s,，]+", value)
    )


def _extract_tag(line, tag):
    # Logseq can write a page tag as #[[topic]]. Do not match prefixes,
    # escaped hashes or fragments of URLs.
    line = re.sub(r"#\[\[([\w/-]+)\]\]", r"#\1", line)
    cleaned = re.sub(
        r"(?<![\w\\/#])#([\w/-]+)",
        lambda match: "" if match[1].casefold() == tag else match[0],
        line,
    )
    return cleaned, cleaned != line


def _parse(text, fallback, tag):
    """Handle common note metadata only. Never interpret YAML directives."""
    lines = text.splitlines()
    meta, matched = {}, not tag
    heading = detail = ""
    start = 0
    if lines and lines[0].strip() == "---":
        tags = False
        for start, raw in enumerate(lines[1:], 1):
            if raw.strip() in {"---", "..."}:
                start += 1
                break
            key, sep, value = raw.partition(":")
            if sep and not raw.startswith((" ", "\t", "-")):
                key = key.strip().lower()
                tags = key in {"tag", "tags"}
                if key in {"id", "title"}:
                    meta[key] = value.strip().strip("'\"")
                if tags:
                    matched = matched or _tagged(value, tag)
            elif tags and raw.strip().startswith("- "):
                matched = matched or _tagged(raw.strip()[2:], tag)
        else:
            start = 0
            meta.clear()
            matched = not tag

    fence = ""
    for raw in lines[start:]:
        line = raw.strip()
        if not line:
            continue
        content = line.removeprefix("- ").lstrip()
        if fence:
            if content.startswith(fence) and not content.strip(fence[0]):
                fence = ""
            continue
        marker = re.match(r"`{3,}|~{3,}", content)
        if marker:
            fence = marker[0]
            continue
        if raw.startswith(("    ", "\t")) and not line.startswith("- "):
            continue
        key, sep, value = content.partition("::")
        if sep and re.fullmatch(r"[\w-]+", key):
            if key.lower() in {"tags", "tag"}:
                matched = matched or _tagged(value, tag)
            elif raw.rstrip() == content and key.lower() in {"id", "title"}:
                meta.setdefault(key.lower(), value.strip().strip("'\""))
            continue
        line = re.sub(r"`[^`]*`", "", content)
        if tag and "#" in line:
            line, found = _extract_tag(line, tag)
            matched = matched or found
        if not heading and line.startswith("# "):
            heading = _plain(re.sub(r"\s#+$", "", line[2:]))
        elif len(detail) < 500:
            detail = (detail + " " + _plain(line)).strip()[:500]
    if matched:
        title = heading or _plain(meta.get("title", "")) or fallback
        uid = meta.get("id", "")
        return title[:60].strip(), detail, uid if len(uid) <= 256 else ""


def scan_notes(root: str, provider: str, tag: str) -> tuple[list[dict], int]:
    """Return a deterministic snapshot and a count of files we couldn't inspect."""
    if provider not in ("obsidian", "logseq", "markdown"):
        raise ValueError("不支持的知识库类型")
    base = Path(normalize_root(root))
    tag = normalize_tag(tag).casefold()
    notes = []
    skipped = total = 0
    for path, info in _files(base):
        if info.st_size > MAX_FILE_BYTES or info.st_nlink != 1:
            skipped += 1
            continue
        total += info.st_size
        if total > MAX_TOTAL_BYTES:
            raise ValueError("知识库内容过多，请选择更小的子目录")
        try:
            text, digest = _read(path, info)
            modified = datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat()
        except (OSError, ValueError, OverflowError, RuntimeError):
            skipped += 1
            continue
        parsed = _parse(text, path.stem, tag)
        if parsed:
            title, detail, uid = parsed
            notes.append(
                dict(
                    path=path.relative_to(base).as_posix(),
                    title=title,
                    detail=detail,
                    uid=uid,
                    digest=digest,
                    modified=modified,
                )
            )
    return sorted(notes, key=lambda note: note["path"]), skipped
