"""Search result model and snippet extraction."""

from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True, slots=True)
class SearchResult:
    document_id: int
    title: str
    path: str
    file_type: str
    score: float
    snippet: str
    indexed_at: str
    token_count: int


def make_snippet(content: str, query_terms: set[str], width: int = 220) -> str:
    """Return a compact snippet around the earliest matching query term."""
    if not content:
        return "No extractable text was found in this document."
    lowered = content.casefold()
    positions = [lowered.find(term.casefold()) for term in query_terms if term]
    positions = [position for position in positions if position >= 0]
    if not positions:
        return _compact(content[:width], width)
    position = min(positions)
    start = max(0, position - width // 3)
    end = min(len(content), start + width)
    if end - start < width:
        start = max(0, end - width)
    snippet = content[start:end]
    if start:
        snippet = "…" + snippet
    if end < len(content):
        snippet += "…"
    return _compact(snippet, width + 2)


def _compact(text: str, width: int) -> str:
    compacted = re.sub(r"\s+", " ", text).strip()
    return compacted if len(compacted) <= width else compacted[: width - 1].rstrip() + "…"
