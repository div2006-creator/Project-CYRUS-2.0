"""Hybrid spaCy + deterministic regex + structured-column entity extractor."""

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import spacy

from app.services.parsers import ParsedArtifactChunk

# Deterministic forensic patterns
PHONE_IN_RE = re.compile(r"(?<!\w)(?:\+91[\s.-]?|0)?[6-9]\d{4}[\s.-]?\d{5}(?!\w)")
PHONE_INTL_RE = re.compile(r"(?<!\w)\+[1-9]\d{1,2}[\s.-]?\d{3,5}[\s.-]?\d{4,6}(?!\w)")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
UPI_RE = re.compile(
    r"\b[A-Za-z0-9._-]{2,}@(?:oksbi|okaxis|okicici|okhdfcbank|ybl|ibl|axl|paytm|ptyes|ptaxis|upi|apl|fbl|icici|sbi|hdfcbank|axisbank)\b",
    re.IGNORECASE,
)
BANK_ACCOUNT_CTX_RE = re.compile(
    r"(?:A/C|Acct\.?|Account(?:\s*(?:No\.?|Number|#))?|From\s*Account|To\s*Account)\s*[:#-]?\s*([X*\d][X*\d-]{5,20}\d)\b",
    re.IGNORECASE,
)
TXN_ID_RE = re.compile(
    r"\b(?:UTR|TXN|IMPS|NEFT|RTGS|REF)[-_:/#]?(?=[A-Z0-9-]*\d)[A-Z0-9-]{6,24}\b",
    re.IGNORECASE,
)
PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
# Reused & corrected CYRUS 1.0 credential patterns
API_KEY_RE = re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}\b")
AWS_KEY_RE = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")

PERSON_NOISE = {
    "date",
    "time",
    "timestamp",
    "amount",
    "status",
    "utr",
    "upi",
    "ifsc",
    "bank",
    "account",
    "beneficiary",
    "complainant",
    "suspect",
    "witness",
    "accused",
    "victim",
    "number",
    "reference",
    "transfer",
    "complaint",
    "report",
    "location",
    "caller",
    "callee",
    "unknown",
    "n/a",
    "na",
    "none",
    "null",
    "inr",
    "usd",
    "pdf",
    "csv",
    "json",
    "txt",
}

LOCATION_NOISE = {"inr", "usd", "ist", "utc", "gmt", "pdf", "csv", "json", "txt", "upi", "utr"}

# Structured CSV/JSON column name hints
COLUMN_ENTITY_HINTS: List[Tuple[Tuple[str, ...], str]] = [
    (
        (
            "person",
            "name",
            "suspect",
            "victim",
            "complainant",
            "accused",
            "caller_name",
            "callee_name",
            "account_holder",
            "beneficiary",
            "sender_name",
            "receiver_name",
            "author",
        ),
        "PERSON",
    ),
    (("phone", "mobile", "caller", "callee", "msisdn", "contact_no"), "PHONE"),
    (("email", "e-mail", "mail_id"), "EMAIL"),
    (
        (
            "account",
            "from_account",
            "to_account",
            "bank_account",
            "acct",
            "ifsc",
            "upi",
            "vpa",
        ),
        "BANK_ACCOUNT",
    ),
    (("txn_id", "transaction_id", "utr", "reference_id", "ref_no"), "TRANSACTION"),
    (("location", "city", "tower_location", "cell_tower", "branch", "address", "place"), "LOCATION"),
]


@dataclass
class ExtractedMentionCandidate:
    """Raw extracted entity candidate anchored to a single artifact span."""

    entity_type: str
    matched_text: str
    extractor_source: str
    confidence_score: float
    char_start: Optional[int]
    char_end: Optional[int]
    context_snippet: str


@lru_cache(maxsize=1)
def get_spacy_nlp():
    """Load spaCy en_core_web_sm when installed, falling back to blank English pipeline."""
    try:
        return spacy.load("en_core_web_sm")
    except OSError:
        return spacy.blank("en")


def _snippet(text: str, start: Optional[int], end: Optional[int], radius: int = 60) -> str:
    if not text:
        return ""
    if start is None or end is None:
        return text[:200]
    s = max(0, start - radius)
    e = min(len(text), end + radius)
    prefix = "..." if s > 0 else ""
    suffix = "..." if e < len(text) else ""
    return f"{prefix}{text[s:e]}{suffix}"


def _infer_column_entity_type(col_name: str) -> Optional[str]:
    lower = col_name.strip().lower()
    if "timestamp" in lower or "date" in lower or "duration" in lower or "amount" in lower:
        return None
    for keywords, entity_type in COLUMN_ENTITY_HINTS:
        if any(kw == lower or kw in lower for kw in keywords):
            # Avoid matching "caller_name" as PHONE before PERSON
            return entity_type
    return None


def _is_valid_person_text(value: str) -> bool:
    cleaned = value.strip(".,;:\"'()[] \t\n")
    if len(cleaned) < 2 or len(cleaned) > 100:
        return False
    if cleaned.lower() in PERSON_NOISE:
        return False
    words = [w.strip(".,;:") for w in cleaned.split() if w.strip(".,;:")]
    if words and all(w.lower() in PERSON_NOISE for w in words):
        return False
    if any(ch.isdigit() for ch in cleaned):
        return False
    if "@" in cleaned or "|" in cleaned or "/" in cleaned:
        return False
    return any(ch.isalpha() for ch in cleaned)


def _is_valid_location_text(value: str) -> bool:
    cleaned = value.strip(".,;:\"'()[] \t\n")
    if len(cleaned) < 2 or len(cleaned) > 120:
        return False
    if cleaned.lower() in LOCATION_NOISE:
        return False
    if "@" in cleaned or "|" in cleaned:
        return False
    return True


def _extract_structured_column_hints(chunk: ParsedArtifactChunk) -> List[ExtractedMentionCandidate]:
    results: List[ExtractedMentionCandidate] = []
    if not chunk.structured_data:
        return results

    values = chunk.structured_data.get("values")
    if not isinstance(values, dict):
        return results

    text = chunk.raw_text or ""
    for col, raw_val in values.items():
        if raw_val is None:
            continue
        val_str = str(raw_val).strip()
        if not val_str or val_str.lower() in {"n/a", "na", "none", "null", "-"}:
            continue

        hint_type = _infer_column_entity_type(col)
        if hint_type is None:
            continue

        if hint_type == "PERSON" and not _is_valid_person_text(val_str):
            continue
        if hint_type == "LOCATION" and not _is_valid_location_text(val_str):
            continue
        if hint_type == "PHONE" and not (PHONE_IN_RE.search(val_str) or PHONE_INTL_RE.search(val_str)):
            # Accept clean numeric phone values >= 7 digits in phone columns
            digits = re.sub(r"\D", "", val_str)
            if len(digits) < 7 or len(digits) > 15:
                continue
        if hint_type == "EMAIL" and not EMAIL_RE.search(val_str):
            continue

        # Locate exact span inside raw_text ("col: val")
        needle = f"{col}: {val_str}"
        pos = text.find(needle)
        if pos != -1:
            start = pos + len(col) + 2
            end = start + len(val_str)
        else:
            start = text.find(val_str)
            end = start + len(val_str) if start != -1 else None
            if start == -1:
                start = None

        results.append(
            ExtractedMentionCandidate(
                entity_type=hint_type,
                matched_text=val_str,
                extractor_source="STRUCTURED_COLUMN_HINT",
                confidence_score=0.92,
                char_start=start,
                char_end=end,
                context_snippet=_snippet(text, start, end),
            )
        )

    return results


def _extract_exif_entities(chunk: ParsedArtifactChunk) -> List[ExtractedMentionCandidate]:
    results: List[ExtractedMentionCandidate] = []
    if chunk.artifact_type != "IMAGE_EXIF" or not chunk.structured_data:
        return results

    lat = chunk.structured_data.get("gps_latitude")
    lon = chunk.structured_data.get("gps_longitude")
    if lat is not None and lon is not None:
        coord = f"{lat}, {lon}"
        results.append(
            ExtractedMentionCandidate(
                entity_type="LOCATION",
                matched_text=coord,
                extractor_source="IMAGE_EXIF_GPS",
                confidence_score=0.98,
                char_start=None,
                char_end=None,
                context_snippet=f"EXIF GPS coordinates: {coord}",
            )
        )

    artist = chunk.structured_data.get("Artist")
    if isinstance(artist, str) and _is_valid_person_text(artist):
        results.append(
            ExtractedMentionCandidate(
                entity_type="PERSON",
                matched_text=artist.strip(),
                extractor_source="IMAGE_EXIF_ARTIST",
                confidence_score=0.80,
                char_start=None,
                char_end=None,
                context_snippet=f"EXIF Artist tag: {artist.strip()}",
            )
        )
    return results


def extract_entities_from_chunk(chunk: ParsedArtifactChunk) -> List[ExtractedMentionCandidate]:
    """Run deterministic regexes, structured column hints, EXIF checks, and spaCy NER."""
    candidates: List[ExtractedMentionCandidate] = []
    text = chunk.raw_text or ""

    # 1. EXIF-specific entities
    candidates.extend(_extract_exif_entities(chunk))

    # 2. Structured CSV/JSON column hints
    candidates.extend(_extract_structured_column_hints(chunk))

    if not text.strip():
        return candidates

    # 3. Deterministic forensic regex extractors
    for match in EMAIL_RE.finditer(text):
        candidates.append(
            ExtractedMentionCandidate(
                entity_type="EMAIL",
                matched_text=match.group(0),
                extractor_source="REGEX_EMAIL",
                confidence_score=0.97,
                char_start=match.start(),
                char_end=match.end(),
                context_snippet=_snippet(text, match.start(), match.end()),
            )
        )

    for match in UPI_RE.finditer(text):
        candidates.append(
            ExtractedMentionCandidate(
                entity_type="BANK_ACCOUNT",
                matched_text=match.group(0),
                extractor_source="REGEX_UPI",
                confidence_score=0.95,
                char_start=match.start(),
                char_end=match.end(),
                context_snippet=_snippet(text, match.start(), match.end()),
            )
        )

    for match in IFSC_RE.finditer(text):
        candidates.append(
            ExtractedMentionCandidate(
                entity_type="BANK_ACCOUNT",
                matched_text=match.group(0),
                extractor_source="REGEX_IFSC",
                confidence_score=0.95,
                char_start=match.start(),
                char_end=match.end(),
                context_snippet=_snippet(text, match.start(), match.end()),
            )
        )

    for match in BANK_ACCOUNT_CTX_RE.finditer(text):
        acct_val = match.group(1)
        start = match.start(1)
        end = match.end(1)
        candidates.append(
            ExtractedMentionCandidate(
                entity_type="BANK_ACCOUNT",
                matched_text=acct_val,
                extractor_source="REGEX_BANK_ACCOUNT",
                confidence_score=0.91,
                char_start=start,
                char_end=end,
                context_snippet=_snippet(text, start, end),
            )
        )

    for match in TXN_ID_RE.finditer(text):
        candidates.append(
            ExtractedMentionCandidate(
                entity_type="TRANSACTION",
                matched_text=match.group(0),
                extractor_source="REGEX_TXN_ID",
                confidence_score=0.93,
                char_start=match.start(),
                char_end=match.end(),
                context_snippet=_snippet(text, match.start(), match.end()),
            )
        )

    for regex, src in (
        (PHONE_IN_RE, "REGEX_PHONE_IN"),
        (PHONE_INTL_RE, "REGEX_PHONE_INTL"),
    ):
        for match in regex.finditer(text):
            candidates.append(
                ExtractedMentionCandidate(
                    entity_type="PHONE",
                    matched_text=match.group(0),
                    extractor_source=src,
                    confidence_score=0.94,
                    char_start=match.start(),
                    char_end=match.end(),
                    context_snippet=_snippet(text, match.start(), match.end()),
                )
            )

    for regex, src in (
        (PAN_RE, "REGEX_PAN"),
        (API_KEY_RE, "REGEX_API_KEY"),
        (AWS_KEY_RE, "REGEX_AWS_KEY"),
        (JWT_RE, "REGEX_JWT"),
    ):
        for match in regex.finditer(text):
            candidates.append(
                ExtractedMentionCandidate(
                    entity_type="IDENTIFIER",
                    matched_text=match.group(0),
                    extractor_source=src,
                    confidence_score=0.95,
                    char_start=match.start(),
                    char_end=match.end(),
                    context_snippet=_snippet(text, match.start(), match.end()),
                )
            )

    # 4. spaCy NER (skip FILE_METADATA / IMAGE_EXIF raw key-value blobs to limit false positives)
    if chunk.artifact_type not in {"FILE_METADATA", "IMAGE_EXIF"}:
        nlp = get_spacy_nlp()
        if nlp.has_pipe("ner"):
            # Replace pipe delimiters with 3-char newline padding to preserve exact char offsets
            clean_for_ner = text.replace(" | ", "\n  ")
            doc = nlp(clean_for_ner)
            for ent in doc.ents:
                if ent.label_ == "PERSON" and _is_valid_person_text(ent.text):
                    candidates.append(
                        ExtractedMentionCandidate(
                            entity_type="PERSON",
                            matched_text=ent.text.strip(),
                            extractor_source="SPACY_NER",
                            confidence_score=0.82,
                            char_start=ent.start_char,
                            char_end=ent.end_char,
                            context_snippet=_snippet(text, ent.start_char, ent.end_char),
                        )
                    )
                elif ent.label_ in {"GPE", "LOC", "FAC"} and _is_valid_location_text(ent.text):
                    candidates.append(
                        ExtractedMentionCandidate(
                            entity_type="LOCATION",
                            matched_text=ent.text.strip(),
                            extractor_source="SPACY_NER",
                            confidence_score=0.80,
                            char_start=ent.start_char,
                            char_end=ent.end_char,
                            context_snippet=_snippet(text, ent.start_char, ent.end_char),
                        )
                    )

    # 5. Deduplicate identical/overlapping spans of the same entity_type, keeping highest confidence
    deduped: List[ExtractedMentionCandidate] = []
    candidates.sort(key=lambda c: (-c.confidence_score, c.char_start or 0))
    for cand in candidates:
        overlaps = False
        for kept in deduped:
            if cand.entity_type != kept.entity_type:
                continue
            if (
                cand.char_start is not None
                and cand.char_end is not None
                and kept.char_start is not None
                and kept.char_end is not None
            ):
                if not (cand.char_end <= kept.char_start or cand.char_start >= kept.char_end):
                    overlaps = True
                    break
            elif cand.matched_text.lower() == kept.matched_text.lower():
                overlaps = True
                break
        if not overlaps:
            deduped.append(cand)

    return deduped
