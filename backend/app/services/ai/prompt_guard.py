"""Prompt-injection sanitization and untrusted-data isolation for evidence text."""

import re
from typing import Tuple

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?(?:previous|prior)\s+(?:instructions?|prompts?)", re.IGNORECASE),
    re.compile(r"(?:reveal|print|repeat|output)\s+(?:your\s+)?(?:system\s+prompt|initial\s+instructions)", re.IGNORECASE),
    re.compile(r"\[/?system(?:\s+instruction)?[^\]]*\]", re.IGNORECASE),
    re.compile(r"<\|(?:im_start|im_end|system|assistant|user)\|>", re.IGNORECASE),
    re.compile(r"\b(?:do anything now|dan\s*[56]\.0|developer\s+mode\s+enabled|bypass\s+safety)\b", re.IGNORECASE),
    re.compile(r"\b(?:execute\s+bash|eval\(|curl\s+https?://)\b", re.IGNORECASE),
]

_PROHIBITED_VERDICT_RE = re.compile(
    r"\b(?:criminal|guilty|terrorist|fraudster|convicted|proven\s+guilt)\b",
    re.IGNORECASE,
)


def contains_prompt_injection(text: str) -> bool:
    """Return True if text matches known prompt-injection or instruction-override patterns."""
    if not text:
        return False
    return any(pat.search(text) for pat in _INJECTION_PATTERNS)


def sanitize_untrusted_evidence_text(text: str, max_chars: int = 1200) -> Tuple[str, bool]:
    """
    Neutralize embedded instruction markers inside untrusted evidence before LLM exposure.
    Returns (sanitized_excerpt, injection_marker_detected).
    """
    if not text:
        return "", False

    flagged = contains_prompt_injection(text)
    cleaned = text
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[FILTERED_EMBEDDED_DIRECTIVE]", cleaned)

    cleaned = cleaned.replace("<<<", "<").replace(">>>", ">")
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "... [TRUNCATED]"
    return cleaned, flagged


def wrap_untrusted_evidence_block(label: str, text: str, max_chars: int = 1200) -> Tuple[str, bool]:
    """Wrap sanitized evidence inside explicit data-only delimiters."""
    sanitized, flagged = sanitize_untrusted_evidence_text(text, max_chars=max_chars)
    block = (
        f"<<<UNTRUSTED_EVIDENCE_DATA source=\"{label}\">>>\n"
        f"{sanitized}\n"
        f"<<<END_UNTRUSTED_EVIDENCE_DATA>>>"
    )
    return block, flagged


def contains_prohibited_legal_label(text: str) -> bool:
    """Reject outputs containing conclusory criminal/guilt labels."""
    return bool(_PROHIBITED_VERDICT_RE.search(text or ""))
