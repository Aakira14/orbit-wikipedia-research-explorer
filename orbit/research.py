"""Wikipedia-backed research search for ORBIT.

The wikipedia package is loaded lazily so the rest of ORBIT (including its
local document-indexing tools) can still be imported if the dependency has
not yet been installed.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any
from urllib.parse import quote


class ResearchError(RuntimeError):
    """A user-facing error while searching Wikipedia."""


class AmbiguousArticle(ResearchError):
    """Raised when a title resolves to a Wikipedia disambiguation page."""

    def __init__(self, title: str, options: list[str]):
        self.title = title
        self.options = options
        super().__init__(f'"{title}" can refer to several topics.')


@dataclass(frozen=True)
class SearchResult:
    title: str
    summary: str
    url: str
    options: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "summary": self.summary,
            "url": self.url,
            "options": list(self.options),
        }


def _page_url(title: str) -> str:
    """Build a safe English Wikipedia URL for a search-result title."""
    slug = quote(title.replace(" ", "_"), safe="()_,.-")
    return f"https://en.wikipedia.org/wiki/{slug}"


def _split_sections(content: str, *, max_chars: int = 60000) -> tuple[list[dict[str, str]], bool]:
    """Convert Wikipedia's plain-text heading markers into reader sections."""
    content = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    truncated = len(content) > max_chars
    if truncated:
        content = content[:max_chars]

    sections: list[dict[str, str]] = []
    current_title = "Overview"
    current_lines: list[str] = []

    def flush() -> None:
        text = "\n".join(current_lines).strip()
        if text:
            sections.append({"title": current_title, "content": text})

    for line in content.split("\n"):
        match = re.match(r"^(={2,6})\s*(.+?)\s*\1\s*$", line.strip())
        if match:
            flush()
            current_title = match.group(2).strip(" =")
            current_lines = []
        else:
            current_lines.append(line)
    flush()

    if not sections:
        sections = [{"title": "Overview", "content": content or "No article text was returned."}]
    return sections[:35], truncated


class WikipediaResearcher:
    """Small application service around the ``wikipedia`` Python package."""

    def __init__(self, client: Any | None = None):
        self._client = client

    @property
    def client(self):
        if self._client is None:
            try:
                import wikipedia
            except ImportError as exc:
                raise ResearchError(
                    "The Wikipedia package is not installed."
                    "Run: python -m pip install -e."
                ) from exc
            #Configure Wikipedia API access.
            wikipedia.set_lang("en")
            wikipedia.set_user_agent(
                "ORBIT/1.1 (https://github.com/Aakira14/orbit-wikipedia-research-explorer)"
            )
            wikipedia.set_rate_limiting(True)

            self._client = wikipedia

        return self._client

    def search(self, query: str, limit: int = 7) -> list[dict[str, Any]]:
        clean_query = " ".join(query.split())
        if not clean_query:
            return []
        if len(clean_query) > 160:
            raise ResearchError("Search queries must be 160 characters or fewer.")
        limit = max(1, min(int(limit), 10))

        try:
            titles = self.client.search(clean_query, results=limit)
            results: list[dict[str, Any]] = []
            for title in titles[:limit]:
                try:
                    summary = self.client.summary(
                        title, sentences=3, auto_suggest=False, redirect=True
                    )
                    options: list[str] = []
                except self.client.exceptions.DisambiguationError as exc:
                    summary = "This title has several possible meanings. Choose a more specific topic or open the page to explore its options."
                    options = list(exc.options[:6])
                except self.client.exceptions.PageError:
                    continue

                results.append(
                    SearchResult(
                        title=title,
                        summary=(summary or "No summary is available for this page.").strip(),
                        url=_page_url(title),
                        options=tuple(options),
                    ).as_dict()
                )
            return results
        except ResearchError:
            raise
        except Exception as exc:
            raise ResearchError(
                "Wikipedia could not be reached. Check your internet connection and try again."
            ) from exc

    def article(self, title: str) -> dict[str, Any]:
        clean_title = " ".join(title.split())
        if not clean_title or len(clean_title) > 180:
            raise ResearchError("Choose a valid article title (up to 180 characters).")
        try:
            page = self.client.page(clean_title, auto_suggest=False, redirect=True)
            sections, truncated = _split_sections(page.content)
            summary = (getattr(page, "summary", "") or "").strip()
            categories = [str(item).removeprefix("Category:") for item in page.categories[:8]]
            return {
                "title": page.title,
                "url": page.url,
                "summary": summary,
                "sections": sections,
                "categories": categories,
                "truncated": truncated,
            }
        except self.client.exceptions.DisambiguationError as exc:
            raise AmbiguousArticle(clean_title, list(exc.options[:10])) from exc
        except self.client.exceptions.PageError as exc:
            raise ResearchError("Wikipedia couldn't find that article. Try another search.") from exc
        except ResearchError:
            raise
        except Exception as exc:
            raise ResearchError(
                "The article couldn't be loaded. Check your internet connection and try again."
            ) from exc
