"""Read-only local conversation ingestion for the idea collector.

The package intentionally stops at normalized, redacted messages and
deduplicated candidates.  Persisting candidates or turning them into ideas is
left to the existing store and dashboard layers.
"""

from .adapters import (
    AntigravityAdapter,
    ClaudeAdapter,
    CodexAdapter,
    ConversationAdapter,
    JsonAdapter,
    JsonlAdapter,
    make_default_registry,
)
from .scanner import ConversationScanner, SourceConfig
from .types import Cursor, RawTurn, ScanIssue, ScannedTurn, ScanResult, SourceFile

__all__ = [
    "AntigravityAdapter",
    "ClaudeAdapter",
    "ConversationAdapter",
    "CodexAdapter",
    "ConversationScanner",
    "Cursor",
    "JsonAdapter",
    "JsonlAdapter",
    "RawTurn",
    "ScannedTurn",
    "ScanIssue",
    "ScanResult",
    "SourceConfig",
    "SourceFile",
    "make_default_registry",
]
