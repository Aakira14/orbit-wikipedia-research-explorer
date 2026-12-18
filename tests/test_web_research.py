from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen
import json

from orbit.web import create_handler
from test_research import FakeWikipedia
from orbit.research import WikipediaResearcher


def test_web_search_and_article_endpoints():
    server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(researcher=WikipediaResearcher(FakeWikipedia())))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urlopen(base + "/api/search?q=python&limit=2") as response:
            search_data = json.loads(response.read())
        assert search_data["source"] == "Wikipedia"
        assert search_data["count"] == 2

        with urlopen(base + "/api/article?title=Python") as response:
            article_data = json.loads(response.read())
        assert article_data["title"] == "Python (programming language)"
        assert len(article_data["sections"]) == 3

        with urlopen(base + "/") as response:
            html = response.read().decode()
        assert "Explore beyond" in html
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_returns_validation_error_for_empty_search():
    server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(researcher=WikipediaResearcher(FakeWikipedia())))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        try:
            urlopen(f"http://127.0.0.1:{server.server_port}/api/search?q=")
            assert False, "Expected HTTP 400"
        except HTTPError as error:
            assert error.code == 400
            data = json.loads(error.read())
            assert "Enter a topic" in data["error"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
