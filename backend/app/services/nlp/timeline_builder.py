"""Chronological timeline extraction preserving timezones and flagging ambiguities."""

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from dateutil import parser as dateutil_parser
from dateutil.tz import tzoffset

from app.services.parsers import ParsedArtifactChunk

# Explicit timezone mapping for common Indian & forensic timestamps
TZINFOS = {
    "IST": tzoffset("IST", 5 * 3600 + 30 * 60),
    "UTC": timezone.utc,
    "GMT": timezone.utc,
}

# Patterns ordered from highest specificity to partial/ambiguous
ISO_DATETIME_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:\s*(?:Z|IST|UTC|GMT|[+-]\d{2}:?\d{2}))?\b"
)
ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
NUMERIC_DATE_RE = re.compile(
    r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})(?:\s+(?:at\s+)?(\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:AM|PM|IST|UTC|GMT|[+-]\d{2}:?\d{2}))?))?\b",
    re.IGNORECASE,
)
NAMED_MONTH_FULL_RE = re.compile(
    r"\b(?:\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*,?\s+\d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})(?:\s+(?:at\s+)?\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:AM|PM|IST|UTC|GMT|[+-]\d{2}:?\d{2}))?)?\b",
    re.IGNORECASE,
)
MONTH_YEAR_ONLY_RE = re.compile(
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{4}\b",
    re.IGNORECASE,
)
DAY_MONTH_NO_YEAR_RE = re.compile(r"(?<!\d[/-])\b\d{1,2}/\d{1,2}\b(?![/-]\d)")

TZ_EXTRACT_RE = re.compile(r"(Z|IST|UTC|GMT|[+-]\d{2}:?\d{2})\s*$", re.IGNORECASE)
EXIF_DT_RE = re.compile(r"^(\d{4}):(\d{2}):(\d{2})\s+(\d{2}:\d{2}:\d{2})$")
PDF_DT_RE = re.compile(
    r"^D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?(Z|[+-]\d{2}'?\d{2}'?)?"
)


@dataclass
class ExtractedTimelineCandidate:
    """Chronological event extracted from an artifact with strict source provenance."""

    event_timestamp: Optional[datetime]
    timestamp_precision: str
    is_ambiguous: bool
    has_explicit_time: bool
    original_timezone: Optional[str]
    raw_date_text: str
    source_location: str
    event_type: str
    title: str
    description: str


def _extract_tz_label(raw_str: str) -> Optional[str]:
    m = TZ_EXTRACT_RE.search(raw_str.strip())
    if m:
        return m.group(1).upper()
    return None


def _parse_pdf_date(raw_val: str) -> Tuple[Optional[datetime], str, bool, bool, Optional[str]]:
    m = PDF_DT_RE.match(raw_val.strip())
    if not m:
        return None, "AMBIGUOUS", True, False, None

    year = int(m.group(1))
    month = int(m.group(2) or 1)
    day = int(m.group(3) or 1)
    hour = int(m.group(4) or 0)
    minute = int(m.group(5) or 0)
    second = int(m.group(6) or 0)
    tz_raw = m.group(7)

    tz_obj = timezone.utc
    orig_tz: Optional[str] = None
    if tz_raw:
        cleaned_tz = tz_raw.replace("'", "")
        orig_tz = cleaned_tz
        if cleaned_tz != "Z":
            sign = 1 if cleaned_tz[0] == "+" else -1
            hh = int(cleaned_tz[1:3])
            mm = int(cleaned_tz[3:5]) if len(cleaned_tz) >= 5 else 0
            tz_obj = tzoffset(cleaned_tz, sign * (hh * 3600 + mm * 60))

    has_time = m.group(4) is not None
    precision = "EXACT_SECOND" if has_time else "DAY"
    try:
        dt = datetime(year, month, day, hour, minute, second, tzinfo=tz_obj)
        return dt, precision, False, has_time, orig_tz
    except ValueError:
        return None, "AMBIGUOUS", True, False, orig_tz


def parse_timestamp_preserving_tz(
    raw_text: str,
) -> Tuple[Optional[datetime], str, bool, bool, Optional[str]]:
    """
    Parse a date/timestamp without inventing missing components.
    Returns (utc_or_tz_dt, precision, is_ambiguous, has_explicit_time, original_timezone).
    """
    raw = raw_text.strip()
    if not raw:
        return None, "AMBIGUOUS", True, False, None

    # EXIF format: YYYY:MM:DD HH:MM:SS
    exif_m = EXIF_DT_RE.match(raw)
    if exif_m:
        iso_equiv = f"{exif_m.group(1)}-{exif_m.group(2)}-{exif_m.group(3)} {exif_m.group(4)}"
        dt = datetime.strptime(iso_equiv, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        return dt, "EXACT_SECOND", False, True, None

    # PDF date format: D:YYYYMMDDHHMMSS+HH'mm'
    if raw.startswith("D:"):
        return _parse_pdf_date(raw)

    # Month + Year only (do NOT invent a day of month)
    if MONTH_YEAR_ONLY_RE.fullmatch(raw):
        return None, "MONTH", True, False, None

    # Day/Month without year (do NOT invent a year)
    if DAY_MONTH_NO_YEAR_RE.fullmatch(raw):
        return None, "AMBIGUOUS", True, False, None

    orig_tz = _extract_tz_label(raw)
    has_time = bool(re.search(r"\d{1,2}:\d{2}", raw))

    # Detect numeric DD/MM vs MM/DD ambiguity when both parts <= 12 and unequal
    is_ambig = False
    num_m = NUMERIC_DATE_RE.fullmatch(raw)
    if num_m:
        p1, p2 = int(num_m.group(1)), int(num_m.group(2))
        if p1 <= 12 and p2 <= 12 and p1 != p2:
            is_ambig = True

    try:
        # Use dayfirst=True for non-ISO numeric dates (Indian forensic convention)
        use_dayfirst = not bool(re.match(r"^\d{4}-\d{2}-\d{2}", raw))
        parsed = dateutil_parser.parse(raw, dayfirst=use_dayfirst, tzinfos=TZINFOS)
    except (ValueError, OverflowError):
        return None, "AMBIGUOUS", True, False, orig_tz

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    if has_time:
        precision = "EXACT_SECOND" if re.search(r"\d{1,2}:\d{2}:\d{2}", raw) else "MINUTE"
    else:
        precision = "DAY"

    return parsed, precision, is_ambig, has_time, orig_tz


def _classify_structured_event(values: Dict[str, Any]) -> Tuple[str, str]:
    keys_lower = {k.lower() for k in values.keys()}
    if keys_lower & {"caller", "callee", "duration", "duration_sec", "call_type", "tower_location"}:
        caller = values.get("caller") or values.get("caller_name") or "Unknown"
        callee = values.get("callee") or values.get("callee_name") or "Unknown"
        return "CALL_RECORD", f"Call record: {caller} -> {callee}"
    if keys_lower & {"utr", "txn_id", "transaction_id", "amount", "amount_inr", "from_account", "to_account"}:
        amt = values.get("amount_inr") or values.get("amount") or ""
        txn = values.get("utr") or values.get("txn_id") or values.get("transaction_id") or "Transaction"
        amt_str = f" (Amount: {amt})" if amt != "" else ""
        return "FINANCIAL_TXN", f"Transaction {txn}{amt_str}"
    return "STRUCTURED_RECORD", "Structured record timestamp"


def extract_timeline_from_chunk(chunk: ParsedArtifactChunk) -> List[ExtractedTimelineCandidate]:
    """Extract chronological events with provenance from a parsed evidence artifact."""
    events: List[ExtractedTimelineCandidate] = []
    text = chunk.raw_text or ""

    # 1. PDF metadata dates
    if chunk.artifact_type == "FILE_METADATA" and chunk.structured_data:
        for meta_key, label in (("creationDate", "PDF Created"), ("modDate", "PDF Modified")):
            raw_val = chunk.structured_data.get(meta_key)
            if isinstance(raw_val, str) and raw_val.strip():
                dt, prec, ambig, has_time, tz_lbl = parse_timestamp_preserving_tz(raw_val)
                events.append(
                    ExtractedTimelineCandidate(
                        event_timestamp=dt,
                        timestamp_precision=prec,
                        is_ambiguous=ambig,
                        has_explicit_time=has_time,
                        original_timezone=tz_lbl,
                        raw_date_text=raw_val.strip(),
                        source_location=f"{chunk.page_or_row_ref} ({meta_key})",
                        event_type="DOCUMENT_METADATA",
                        title=f"{label} metadata timestamp",
                        description=f"PDF {meta_key}: {raw_val.strip()}",
                    )
                )
        return events

    # 2. Image EXIF timestamps
    if chunk.artifact_type == "IMAGE_EXIF" and chunk.structured_data:
        for exif_key in ("DateTimeOriginal", "DateTimeDigitized", "DateTime"):
            raw_val = chunk.structured_data.get(exif_key)
            if isinstance(raw_val, str) and raw_val.strip():
                dt, prec, ambig, has_time, tz_lbl = parse_timestamp_preserving_tz(raw_val)
                events.append(
                    ExtractedTimelineCandidate(
                        event_timestamp=dt,
                        timestamp_precision=prec,
                        is_ambiguous=ambig,
                        has_explicit_time=has_time,
                        original_timezone=tz_lbl,
                        raw_date_text=raw_val.strip(),
                        source_location=f"exif:{exif_key}",
                        event_type="IMAGE_CAPTURE",
                        title=f"Image EXIF {exif_key}",
                        description=f"Image EXIF {exif_key}: {raw_val.strip()}",
                    )
                )
                break  # Prefer DateTimeOriginal over duplicate DateTime
        return events

    # 3. Structured CSV / JSON date/timestamp columns
    if chunk.artifact_type in {"CSV_ROW", "JSON_RECORD"} and chunk.structured_data:
        values = chunk.structured_data.get("values") or {}
        if isinstance(values, dict):
            ev_type, ev_title = _classify_structured_event(values)
            matched_col = False
            for col, val in values.items():
                col_l = col.lower()
                if any(tok in col_l for tok in ("timestamp", "date", "time", "created_at", "txn_at")) and "duration" not in col_l:
                    raw_val = str(val).strip()
                    if not raw_val:
                        continue
                    matched_col = True
                    dt, prec, ambig, has_time, tz_lbl = parse_timestamp_preserving_tz(raw_val)
                    events.append(
                        ExtractedTimelineCandidate(
                            event_timestamp=dt,
                            timestamp_precision=prec,
                            is_ambiguous=ambig,
                            has_explicit_time=has_time,
                            original_timezone=tz_lbl,
                            raw_date_text=raw_val,
                            source_location=f"{chunk.page_or_row_ref} (col:{col})",
                            event_type=ev_type,
                            title=ev_title,
                            description=text[:400],
                        )
                    )
            if matched_col:
                return events

    # 4. Free-text date & timestamp extraction (PDF pages, TXT blocks, OCR text)
    spans_seen: List[Tuple[int, int]] = []
    for regex in (
        ISO_DATETIME_RE,
        NAMED_MONTH_FULL_RE,
        NUMERIC_DATE_RE,
        ISO_DATE_RE,
        MONTH_YEAR_ONLY_RE,
        DAY_MONTH_NO_YEAR_RE,
    ):
        for match in regex.finditer(text):
            s, e = match.start(), match.end()
            if any(not (e <= ks or s >= ke) for ks, ke in spans_seen):
                continue
            raw_date = match.group(0).strip()
            dt, prec, ambig, has_time, tz_lbl = parse_timestamp_preserving_tz(raw_date)
            spans_seen.append((s, e))

            snippet_start = max(0, s - 60)
            snippet_end = min(len(text), e + 80)
            snippet = text[snippet_start:snippet_end].replace("\n", " ").strip()

            events.append(
                ExtractedTimelineCandidate(
                    event_timestamp=dt,
                    timestamp_precision=prec,
                    is_ambiguous=ambig,
                    has_explicit_time=has_time,
                    original_timezone=tz_lbl,
                    raw_date_text=raw_date,
                    source_location=f"{chunk.page_or_row_ref} (char:{s}-{e})",
                    event_type="EXTRACTED_DATE",
                    title=f"Event reference ({raw_date})",
                    description=snippet,
                )
            )

    return events
