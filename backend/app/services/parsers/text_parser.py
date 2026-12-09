"""Plain-text evidence parser preserving line-range and character-offset coordinates."""

from pathlib import Path
from typing import List

from app.services.parsers import EvidenceParseError, ParseOutcome, ParsedArtifactChunk

MAX_LINES_PER_CHUNK = 80


def parse_txt(file_path: Path) -> ParseOutcome:
    """Decode plain-text evidence into line-referenced text blocks."""
    raw_bytes = file_path.read_bytes()
    if not raw_bytes:
        raise EvidenceParseError("TXT file is empty (0 bytes).")
    if b"\x00" in raw_bytes:
        raise EvidenceParseError("TXT file contains binary null bytes.")

    decoded = None
    used_encoding = "utf-8"
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            decoded = raw_bytes.decode(enc)
            used_encoding = enc
            break
        except UnicodeDecodeError:
            continue

    if decoded is None:
        raise EvidenceParseError("Unable to decode TXT evidence file.")

    if not decoded.strip():
        raise EvidenceParseError("TXT file contains only whitespace.")

    lines = decoded.splitlines()
    chunks: List[ParsedArtifactChunk] = []
    running_offset = 0

    for start_idx in range(0, len(lines), MAX_LINES_PER_CHUNK):
        end_idx = min(start_idx + MAX_LINES_PER_CHUNK, len(lines))
        block_text = "\n".join(lines[start_idx:end_idx])
        start_off = running_offset
        end_off = start_off + len(block_text)
        running_offset = end_off + 1

        chunks.append(
            ParsedArtifactChunk(
                artifact_type="TEXT_BLOCK",
                page_or_row_ref=f"lines:{start_idx + 1}-{end_idx}",
                raw_text=block_text,
                structured_data={
                    "start_line": start_idx + 1,
                    "end_line": end_idx,
                    "line_count": end_idx - start_idx,
                },
                char_offset_start=start_off,
                char_offset_end=end_off,
            )
        )

    metadata = {
        "encoding": used_encoding,
        "total_lines": len(lines),
        "total_chars": len(decoded),
    }
    return ParseOutcome(chunks=chunks, metadata=metadata, warnings=[])
