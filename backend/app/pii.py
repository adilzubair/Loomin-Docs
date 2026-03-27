from __future__ import annotations

import re


MASK_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b[A-Z0-9]{20,}\b"), "[MASKED_API_KEY]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[MASKED_SSN]"),
    (re.compile(r"\b(?:\d[ -]*?){13,16}\b"), "[MASKED_CARD]"),
    (re.compile(r"\b[A-Z]{2}\d{6,10}\b"), "[MASKED_ID]"),
)


def sanitize_text(value: str) -> tuple[str, list[str]]:
    applied: list[str] = []
    masked = value
    for pattern, replacement in MASK_PATTERNS:
        if pattern.search(masked):
            masked = pattern.sub(replacement, masked)
            applied.append(replacement)
    return masked, applied
