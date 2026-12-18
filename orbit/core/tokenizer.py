"""Unicode-aware text normalization and tokenization."""

from __future__ import annotations

from collections import Counter
import re

# Keep letters and numbers from any language; underscores are separators.
_TOKEN_PATTERN = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", flags=re.UNICODE)


def tokenize(text: str) -> list[str]:
    """Return normalized word tokens from *text*.

    Case-folding provides stronger Unicode-aware case normalization than lower().
    Apostrophe variants are normalized so don't and don’t share one token.
    """
    if not isinstance(text, str):
        raise TypeError("tokenize() expects a string")
    normalized = text.casefold().replace("’", "'")
    return _TOKEN_PATTERN.findall(normalized)


def term_frequencies(text: str) -> Counter[str]:
    """Count normalized tokens in a piece of text."""
    return Counter(tokenize(text))
