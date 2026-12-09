"""Deterministic entity normalization and conservative canonicalization rules."""

import re
from dataclasses import dataclass
from typing import Tuple

_HONORIFIC_RE = re.compile(
    r"^(?:mr|mrs|ms|miss|dr|prof|shri|smt|kumari|insp|inspector|si|asi|dsp|acp|sp|complainant|witness|suspect|accused|victim)\.?\s+",
    re.IGNORECASE,
)
_WHITESPACE_RE = re.compile(r"\s+")
_NON_DIGIT_KEEP_PLUS_RE = re.compile(r"[^\d+]")
_IFSC_RE = re.compile(r"^[A-Za-z]{4}0[A-Za-z0-9]{6}$")


@dataclass(frozen=True)
class CanonicalResult:
    """Normalized canonical key, display label, and explicit matching rationale."""

    canonical_value: str
    display_label: str
    matching_reason: str


def normalize_phone(raw_value: str) -> CanonicalResult:
    """Normalize phone numbers (with Indian +91 standardization) preserving raw variants."""
    cleaned = _NON_DIGIT_KEEP_PLUS_RE.sub("", raw_value.strip())
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]

    digits_only = cleaned.lstrip("+")
    if not cleaned.startswith("+"):
        if len(digits_only) == 10 and digits_only[0] in "6789":
            normalized = f"+91{digits_only}"
            return CanonicalResult(
                canonical_value=normalized,
                display_label=normalized,
                matching_reason="EXACT_NORMALIZED_PHONE_IN_E164",
            )
        if len(digits_only) == 11 and digits_only.startswith("0") and digits_only[1] in "6789":
            normalized = f"+91{digits_only[1:]}"
            return CanonicalResult(
                canonical_value=normalized,
                display_label=normalized,
                matching_reason="EXACT_NORMALIZED_PHONE_IN_E164",
            )
        if len(digits_only) == 12 and digits_only.startswith("91") and digits_only[2] in "6789":
            normalized = f"+{digits_only}"
            return CanonicalResult(
                canonical_value=normalized,
                display_label=normalized,
                matching_reason="EXACT_NORMALIZED_PHONE_IN_E164",
            )
        return CanonicalResult(
            canonical_value=digits_only,
            display_label=raw_value.strip(),
            matching_reason="EXACT_NORMALIZED_PHONE_DIGITS",
        )

    normalized = f"+{digits_only}"
    return CanonicalResult(
        canonical_value=normalized,
        display_label=normalized,
        matching_reason="EXACT_NORMALIZED_PHONE_E164",
    )


def normalize_email(raw_value: str) -> CanonicalResult:
    norm = raw_value.strip().lower()
    return CanonicalResult(
        canonical_value=norm,
        display_label=norm,
        matching_reason="EXACT_LOWERCASE_EMAIL",
    )


def normalize_bank_account(raw_value: str) -> CanonicalResult:
    stripped = raw_value.strip()
    if "@" in stripped:
        norm = stripped.lower()
        return CanonicalResult(
            canonical_value=norm,
            display_label=norm,
            matching_reason="EXACT_NORMALIZED_UPI_VPA",
        )
    if _IFSC_RE.match(stripped):
        norm = stripped.upper()
        return CanonicalResult(
            canonical_value=norm,
            display_label=norm,
            matching_reason="EXACT_NORMALIZED_IFSC_CODE",
        )
    compact = re.sub(r"[\s-]+", "", stripped).upper()
    return CanonicalResult(
        canonical_value=compact,
        display_label=compact,
        matching_reason="EXACT_NORMALIZED_ACCOUNT_NUMBER",
    )


def normalize_person_name(raw_value: str) -> CanonicalResult:
    """Conservatively normalize full person names without fuzzy or partial merging."""
    collapsed = _WHITESPACE_RE.sub(" ", raw_value.strip()).strip(".,;:\"'()[]")
    without_honorific = _HONORIFIC_RE.sub("", collapsed).strip()
    base = without_honorific or collapsed
    canonical_key = base.lower()
    display = base.title() if base.islower() or base.isupper() else base
    return CanonicalResult(
        canonical_value=canonical_key,
        display_label=display,
        matching_reason="EXACT_NORMALIZED_FULL_NAME",
    )


def normalize_location(raw_value: str) -> CanonicalResult:
    collapsed = _WHITESPACE_RE.sub(" ", raw_value.strip()).strip(".,;:\"'")
    # Preserve GPS coordinate formatting cleanly
    if re.match(r"^-?\d+\.\d+,\s*-?\d+\.\d+$", collapsed):
        parts = [p.strip() for p in collapsed.split(",")]
        norm = f"{parts[0]}, {parts[1]}"
        return CanonicalResult(
            canonical_value=norm,
            display_label=norm,
            matching_reason="EXACT_GPS_COORDINATES",
        )
    return CanonicalResult(
        canonical_value=collapsed.lower(),
        display_label=collapsed.title() if collapsed.islower() or collapsed.isupper() else collapsed,
        matching_reason="EXACT_NORMALIZED_LOCATION",
    )


def normalize_identifier(raw_value: str, entity_type: str) -> CanonicalResult:
    compact = _WHITESPACE_RE.sub("", raw_value.strip()).strip(",;.\"'").upper()
    reason = (
        "EXACT_NORMALIZED_TRANSACTION_ID"
        if entity_type == "TRANSACTION"
        else "EXACT_NORMALIZED_IDENTIFIER"
    )
    return CanonicalResult(
        canonical_value=compact,
        display_label=compact,
        matching_reason=reason,
    )


def canonicalize_entity(entity_type: str, raw_value: str) -> CanonicalResult:
    """Route normalization strictly by entity_type without fuzzy name merging."""
    etype = entity_type.upper()
    if etype == "PHONE":
        return normalize_phone(raw_value)
    if etype == "EMAIL":
        return normalize_email(raw_value)
    if etype == "BANK_ACCOUNT":
        return normalize_bank_account(raw_value)
    if etype == "PERSON":
        return normalize_person_name(raw_value)
    if etype == "LOCATION":
        return normalize_location(raw_value)
    return normalize_identifier(raw_value, etype)
