"""Text normalization, secret redaction and stable hashes for local ingestion."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_SECRET_PATTERNS = (
    (
        re.compile(
            r"-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|\Z)",
            re.S,
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        re.compile(r"(?i)(?<![a-z0-9_])(?:Bearer|Basic)\s+[\w.~+/=-]+"),
        "[REDACTED_TOKEN]",
    ),
    (
        # A CJK character right before a credential label is common in prose.
        # Use ASCII identifier boundaries for English names, none for 密钥/密码.
        re.compile(
            r"(?ix)(?:密钥|密码|(?<![a-z0-9_])(?:[a-z0-9_.-]*[_-])?"
            r"(?:api[_-]?key|access[_-]?key|secret(?:[_-]?key)?|client[_-]?secret|"
            r"password|passwd|token|authorization|cookie))"
            r"""["']?\s*[:=：]\s*(?:"(?:\\.|[^"\\])*(?:"|\Z)|'(?:\\.|[^'\\])*(?:'|\Z)|[^\s,;，；"']+)"""
        ),
        "[REDACTED_SECRET]",
    ),
    (
        re.compile(
            r"(?i)(?<![a-z0-9])(?:sk-[a-z0-9_-]{8,}|AIza[0-9a-z_-]{20,}|gh[pousr]_[a-z0-9]{10,}|github_pat_[a-z0-9_]{10,}|xox[baprs]-[a-z0-9-]{10,}|AKIA[A-Z0-9]{16})"
        ),
        "[REDACTED_TOKEN]",
    ),
    (
        re.compile(r"(?i)(?<![a-z0-9_])eyJ[a-z0-9_-]+\.[a-z0-9_-]+\.[a-z0-9_-]+"),
        "[REDACTED_JWT]",
    ),
    (
        re.compile(
            r"""(?i)(?:file:/+|(?<![a-z])[a-z]:[\\/]|\\\\|/(?:home|Users|private|tmp|var|mnt)/|~/)[^\r\n"'<>|，。；！？]+"""
        ),
        "[REDACTED_PATH]",
    ),
    (
        re.compile(r"(?<![\w.+-])[\w.+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),
        "[REDACTED_EMAIL]",
    ),
)


def normalize_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8", "replace")).hexdigest()


def message_hash(
    provider: str, conversation_id: str, message_id: str, text: str = ""
) -> str:
    identity = "\x1f".join((provider, conversation_id, message_id, content_hash(text)))
    return hashlib.sha256(identity.encode("utf-8", "replace")).hexdigest()


def redact_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    redacted = text.replace("\x00", "").encode("utf-8", "replace").decode("utf-8")
    for pattern, replacement in _SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted
