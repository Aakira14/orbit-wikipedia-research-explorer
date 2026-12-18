from types import SimpleNamespace

import pytest

from orbit.research import (
    AmbiguousArticle,
    ResearchError,
    WikipediaResearcher,
    _page_url,
    _split_sections,
)


class FakeDisambiguationError(Exception):
    def __init__(self, title, options):
        self.title = title
        self.options = options
        super().__init__(title)


class FakePageError(Exception):
    pass


class FakeWikipedia:
    exceptions = SimpleNamespace(
        DisambiguationError=FakeDisambiguationError,
        PageError=FakePageError,
    )

    def __init__(self):
        self.search_calls = []
        self.summary_calls = []
        self.page_calls = []

    def set_lang(self, language):
        self.language = language

    def set_rate_limiting(self, enabled):
        self.rate_limiting = enabled

    def search(self, query, results=10):
        self.search_calls.append((query, results))
        return ["Python (programming language)", "Python"][:results]

    def summary(self, title, sentences=0, auto_suggest=True, redirect=True):
        self.summary_calls.append((title, sentences, auto_suggest, redirect))
        if title == "Python":
            raise FakeDisambiguationError(title, ["Python (programming language)", "Python (mythology)"])
        return "Python is a high-level programming language. It is widely used."

    def page(self, title, auto_suggest=True, redirect=True):
        self.page_calls.append((title, auto_suggest, redirect))
        if title == "Ambiguous":
            raise FakeDisambiguationError(title, ["Choice A", "Choice B"])
        if title == "Missing":
            raise FakePageError(title)
        return SimpleNamespace(
            title="Python (programming language)",
            url="https://en.wikipedia.org/wiki/Python_(programming_language)",
            content="Python is a programming language.\n\n== History ==\nIt was created by Guido van Rossum.\n\n== Design ==\nIt emphasizes readability.",
            summary="Python is a high-level programming language.",
            categories=["Category:Programming languages", "Category:Python"]
        )


def test_search_returns_wikipedia_summaries_and_source_urls():
    fake = FakeWikipedia()
    results = WikipediaResearcher(fake).search("python", limit=2)

    assert len(results) == 2
    assert results[0]["title"] == "Python (programming language)"
    assert results[0]["summary"].startswith("Python is a high-level")
    assert results[0]["url"].startswith("https://en.wikipedia.org/wiki/")
    assert results[1]["options"] == ["Python (programming language)", "Python (mythology)"]
    assert fake.search_calls == [("python", 2)]


def test_search_rejects_blank_and_oversized_queries():
    fake = FakeWikipedia()
    service = WikipediaResearcher(fake)
    assert service.search("   ") == []
    with pytest.raises(ResearchError):
        service.search("x" * 161)
    assert fake.search_calls == []


def test_article_returns_readable_sections_and_categories():
    article = WikipediaResearcher(FakeWikipedia()).article("Python (programming language)")

    assert article["title"] == "Python (programming language)"
    assert article["sections"][0]["title"] == "Overview"
    assert article["sections"][1]["title"] == "History"
    assert "Guido van Rossum" in article["sections"][1]["content"]
    assert article["categories"] == ["Programming languages", "Python"]
    assert article["truncated"] is False


def test_article_raises_choices_for_ambiguous_title():
    with pytest.raises(AmbiguousArticle) as error:
        WikipediaResearcher(FakeWikipedia()).article("Ambiguous")
    assert error.value.options == ["Choice A", "Choice B"]


def test_article_not_found_is_friendly_error():
    with pytest.raises(ResearchError, match="couldn't find"):
        WikipediaResearcher(FakeWikipedia()).article("Missing")


def test_page_url_encodes_spaces_and_unicode_safely():
    assert _page_url("Alan Turing") == "https://en.wikipedia.org/wiki/Alan_Turing"
    assert "%C3%A9" in _page_url("Café")


def test_split_sections_truncates_long_article():
    sections, truncated = _split_sections("A" * 100, max_chars=25)
    assert truncated is True
    assert len(sections[0]["content"]) == 25
