"""Structured CSV and JSON evidence parsers preserving row/record provenance."""

import csv
import io
import json
from pathlib import Path
from typing import Any, Dict, List

from app.services.parsers import EvidenceParseError, ParseOutcome, ParsedArtifactChunk


def _decode_text_bytes(raw_bytes: bytes, label: str) -> str:
    if not raw_bytes:
        raise EvidenceParseError(f"{label} file is empty (0 bytes).")
    if b"\x00" in raw_bytes:
        raise EvidenceParseError(f"{label} file contains binary null bytes.")
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise EvidenceParseError(f"Unable to decode {label} file as UTF-8 or Latin-1.")


def parse_csv(file_path: Path) -> ParseOutcome:
    """Parse CSV rows into structured dictionaries and searchable row text."""
    text = _decode_text_bytes(file_path.read_bytes(), "CSV")
    if not text.strip():
        raise EvidenceParseError("CSV file contains only whitespace.")

    try:
        reader = csv.reader(io.StringIO(text))
        all_rows = list(reader)
    except csv.Error as exc:
        raise EvidenceParseError(f"Corrupted CSV syntax: {exc}") from exc

    if not all_rows:
        raise EvidenceParseError("CSV file contains no rows.")

    headers = [h.strip() or f"col_{i+1}" for i, h in enumerate(all_rows[0])]
    data_rows = all_rows[1:]
    chunks: List[ParsedArtifactChunk] = []
    warnings: List[str] = []

    if not data_rows:
        warnings.append("CSV contains header row only and 0 data rows.")

    running_offset = 0
    for row_idx, row in enumerate(data_rows, start=1):
        if not any(cell.strip() for cell in row):
            continue

        row_dict: Dict[str, Any] = {}
        for col_idx, header in enumerate(headers):
            val = row[col_idx].strip() if col_idx < len(row) else ""
            row_dict[header] = val

        # Handle extra unheaded columns gracefully if row is wider than header
        if len(row) > len(headers):
            row_dict["_extra_columns"] = [c.strip() for c in row[len(headers) :]]

        row_text = " | ".join(
            f"{k}: {v}" for k, v in row_dict.items() if v != "" and k != "_extra_columns"
        )
        start_off = running_offset
        end_off = start_off + len(row_text)
        running_offset = end_off + 1

        chunks.append(
            ParsedArtifactChunk(
                artifact_type="CSV_ROW",
                page_or_row_ref=f"row:{row_idx}",
                raw_text=row_text,
                structured_data={
                    "row_index": row_idx,
                    "columns": headers,
                    "values": row_dict,
                },
                char_offset_start=start_off,
                char_offset_end=end_off,
            )
        )

    metadata = {
        "columns": headers,
        "column_count": len(headers),
        "data_row_count": len(chunks),
    }
    return ParseOutcome(chunks=chunks, metadata=metadata, warnings=warnings)


def _flatten_json_record(obj: Any, prefix: str = "") -> Dict[str, str]:
    flat: Dict[str, str] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            flat.update(_flatten_json_record(v, key))
    elif isinstance(obj, list):
        if all(not isinstance(item, (dict, list)) for item in obj):
            flat[prefix or "items"] = ", ".join(str(item) for item in obj)
        else:
            for idx, item in enumerate(obj):
                flat.update(_flatten_json_record(item, f"{prefix}[{idx}]"))
    elif obj is not None:
        flat[prefix or "value"] = str(obj)
    return flat


def parse_json(file_path: Path) -> ParseOutcome:
    """Parse JSON object or array into structured records with exact references."""
    text = _decode_text_bytes(file_path.read_bytes(), "JSON")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise EvidenceParseError(f"Malformed JSON file at line {exc.lineno}: {exc.msg}") from exc

    records: List[tuple[str, Any]] = []
    if isinstance(parsed, list):
        for idx, item in enumerate(parsed):
            records.append((f"record:{idx}", item))
    elif isinstance(parsed, dict):
        # If dict contains list(s) of dicts (e.g., {"transactions": [...]}), emit each item cleanly
        list_keys = [
            k
            for k, v in parsed.items()
            if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)
        ]
        if list_keys:
            scalar_meta = {k: v for k, v in parsed.items() if k not in list_keys}
            if scalar_meta:
                records.append(("record:root_meta", scalar_meta))
            for lk in list_keys:
                for idx, item in enumerate(parsed[lk]):
                    records.append((f"{lk}[{idx}]", item))
        else:
            records.append(("record:root", parsed))
    else:
        records.append(("record:root", {"value": parsed}))

    chunks: List[ParsedArtifactChunk] = []
    running_offset = 0
    for ref, rec in records:
        flat = _flatten_json_record(rec)
        raw_text = " | ".join(f"{k}: {v}" for k, v in flat.items() if str(v).strip() != "")
        start_off = running_offset
        end_off = start_off + len(raw_text)
        running_offset = end_off + 1

        structured = rec if isinstance(rec, dict) else {"value": rec}
        chunks.append(
            ParsedArtifactChunk(
                artifact_type="JSON_RECORD",
                page_or_row_ref=ref,
                raw_text=raw_text,
                structured_data={"values": flat, "raw": structured},
                char_offset_start=start_off,
                char_offset_end=end_off,
            )
        )

    metadata = {
        "root_type": type(parsed).__name__,
        "record_count": len(chunks),
    }
    return ParseOutcome(chunks=chunks, metadata=metadata, warnings=[])
