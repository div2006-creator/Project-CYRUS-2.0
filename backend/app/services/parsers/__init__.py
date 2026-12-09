"""Shared parser interfaces and exception types for CYRUS 2.0 evidence extraction."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class EvidenceParseError(Exception):
    """Raised when an evidence file is unsupported, encrypted, empty, or corrupted."""


@dataclass
class ParsedArtifactChunk:
    """Single extracted unit of evidence retaining exact structural coordinates."""

    artifact_type: str
    page_or_row_ref: str
    raw_text: str
    structured_data: Optional[Dict[str, Any]] = None
    char_offset_start: Optional[int] = None
    char_offset_end: Optional[int] = None


@dataclass
class ParseOutcome:
    """Complete parsing output for an immutable evidence file."""

    chunks: List[ParsedArtifactChunk] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
