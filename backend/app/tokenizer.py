from __future__ import annotations

import math
import re


TOKEN_PATTERN = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def estimate_tokens(text: str) -> int:
    if not text.strip():
        return 0
    token_like = TOKEN_PATTERN.findall(text)
    return max(1, math.ceil(len(token_like) * 1.1))
