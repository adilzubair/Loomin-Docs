from __future__ import annotations

import re


MASK_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # Email addresses
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[MASKED_EMAIL]"),
    # US Social Security Numbers
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[MASKED_SSN]"),
    # Credit card numbers (13-16 digits, optionally separated)
    (re.compile(r"\b(?:\d[ -]*?){13,16}\b"), "[MASKED_CARD]"),
    # Phone numbers (various formats)
    (re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"), "[MASKED_PHONE]"),
    # JWT tokens (three base64 segments separated by dots)
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[MASKED_JWT]"),
    # API keys / secret keys (require mix of uppercase letters and digits, 20+ chars)
    (re.compile(r"\b(?=[A-Z0-9]*[A-Z])(?=[A-Z0-9]*[0-9])[A-Z0-9]{20,}\b"), "[MASKED_API_KEY]"),
    # Government ID patterns (2 uppercase letters followed by 6-10 digits)
    (re.compile(r"\b[A-Z]{2}\d{6,10}\b"), "[MASKED_ID]"),
)


def sanitize_text(value: str) -> tuple[str, list[str]]:
    """Scan text for sensitive patterns and replace them with safe labels."""
    applied: list[str] = []
    masked = value
    for pattern, replacement in MASK_PATTERNS:
        if pattern.search(masked):
            masked = pattern.sub(replacement, masked)
            applied.append(replacement)
    return masked, applied
