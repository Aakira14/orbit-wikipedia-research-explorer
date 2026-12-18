"""Local web application for ORBIT's Wikipedia research search."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from orbit.research import AmbiguousArticle, ResearchError, WikipediaResearcher

STATIC_DIR = Path(__file__).with_name("static")
MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}


def create_handler(database_path: str | Path | None = None, researcher: WikipediaResearcher | None = None):
    # database_path remains accepted for backwards compatibility with v1.0.
    service = researcher or WikipediaResearcher()

    class OrbitRequestHandler(BaseHTTPRequestHandler):
        server_version = "ORBIT/1.1"

        def _send(self, body: bytes, content_type: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, data: dict | list, status: int = 200) -> None:
            self._send(
                json.dumps(data, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
                status,
            )

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self._static("index.html")
                return
            if parsed.path in {"/assets/style.css", "/assets/app.js"}:
                self._static(parsed.path.rsplit("/", 1)[-1])
                return
            if parsed.path == "/api/health":
                self._json({"status": "ready", "source": "Wikipedia", "language": "English"})
                return
            if parsed.path == "/api/search":
                params = parse_qs(parsed.query)
                query = params.get("q", [""])[0].strip()
                try:
                    limit = int(params.get("limit", ["7"])[0])
                except ValueError:
                    self._json({"error": "limit must be a number"}, 400)
                    return
                if not query:
                    self._json({"error": "Enter a topic to search."}, 400)
                    return
                if len(query) > 160:
                    self._json({"error": "Search queries are limited to 160 characters."}, 400)
                    return
                try:
                    results = service.search(query, limit=limit)
                    self._json({
                        "query": query,
                        "source": "Wikipedia",
                        "count": len(results),
                        "results": results,
                    })
                except ResearchError as exc:
                    self._json({"error": str(exc)}, 503)
                return
            if parsed.path == "/api/article":
                params = parse_qs(parsed.query)
                title = params.get("title", [""])[0].strip()
                try:
                    article = service.article(title)
                    self._json(article)
                except AmbiguousArticle as exc:
                    self._json({"error": str(exc), "options": exc.options}, 409)
                except ResearchError as exc:
                    self._json({"error": str(exc)}, 503)
                return
            self._json({"error": "not found"}, 404)

        def _static(self, filename: str) -> None:
            path = STATIC_DIR / filename
            if not path.is_file():
                self._json({"error": "not found"}, 404)
                return
            self._send(path.read_bytes(), MIME_TYPES.get(path.suffix, "application/octet-stream"))

        def log_message(self, format: str, *args) -> None:
            return

    return OrbitRequestHandler


def serve(database_path: str | Path | None = None, host: str = "127.0.0.1", port: int = 8765) -> None:
    server = ThreadingHTTPServer((host, port), create_handler(database_path))
    print(f"\n  ORBIT Research running at http://{host}:{port}")
    print("  Search is powered by Wikipedia. An internet connection is required.")
    print("  Press Ctrl+C to stop. Keep this terminal open while using ORBIT.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Shutting down ORBIT…")
    finally:
        server.server_close()
