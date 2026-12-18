from fastapi.testclient import TestClient

import app as vercel_app
from orbit.research import WikipediaResearcher
from test_research import FakeWikipedia


def test_vercel_home_and_assets_are_served():
    client = TestClient(vercel_app.app)

    home = client.get("/")
    assert home.status_code == 200
    assert "Explore beyond" in home.text

    css = client.get("/assets/style.css")
    js = client.get("/assets/app.js")
    assert css.status_code == 200
    assert "--bg" in css.text
    assert js.status_code == 200
    assert "performSearch" in js.text


def test_vercel_health_endpoint():
    client = TestClient(vercel_app.app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "source": "Wikipedia",
        "language": "English",
    }


def test_vercel_search_endpoint(monkeypatch):
    monkeypatch.setattr(
        vercel_app, "researcher", WikipediaResearcher(FakeWikipedia())
    )
    client = TestClient(vercel_app.app)
    response = client.get("/api/search", params={"q": "python", "limit": 2})

    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "Wikipedia"
    assert data["count"] == 2
    assert data["results"][0]["title"] == "Python (programming language)"


def test_vercel_search_validation_and_article_endpoints(monkeypatch):
    monkeypatch.setattr(
        vercel_app, "researcher", WikipediaResearcher(FakeWikipedia())
    )
    client = TestClient(vercel_app.app)

    empty = client.get("/api/search", params={"q": "   "})
    assert empty.status_code == 400
    assert "Enter a topic" in empty.json()["error"]

    article = client.get("/api/article", params={"title": "Python"})
    assert article.status_code == 200
    assert article.json()["title"] == "Python (programming language)"

    ambiguous = client.get("/api/article", params={"title": "Ambiguous"})
    assert ambiguous.status_code == 409
    assert ambiguous.json()["options"] == ["Choice A", "Choice B"]
