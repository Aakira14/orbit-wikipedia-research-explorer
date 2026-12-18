"""Vercel-compatible ASGI entrypoint for ORBIT.

The existing ``python -m orbit serve`` command remains available for local use.
Vercel imports the top-level ``app`` object from this file.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from orbit.research import AmbiguousArticle, ResearchError, WikipediaResearcher

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "orbit" / "static"

app = FastAPI(
    title="ORBIT — Wikipedia Research Explorer",
    version="1.1.0",
    docs_url=None,
    redoc_url=None,
)

# The research client is initialized lazily by WikipediaResearcher. Reusing this
# object lets a warm Vercel instance reuse its configured Wikipedia client.
researcher = WikipediaResearcher()


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers[
        "Content-Security-Policy"
    ] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    return response


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html")


@app.get("/api/health")
def health():
    return {"status": "ready", "source": "Wikipedia", "language": "English"}


@app.get("/api/search")
def search(q: str = "", limit: int = 7):
    query = q.strip()
    if not query:
        return JSONResponse({"error": "Enter a topic to search."}, status_code=400)
    if len(query) > 160:
        return JSONResponse(
            {"error": "Search queries are limited to 160 characters."},
            status_code=400,
        )
    if not 1 <= limit <= 10:
        return JSONResponse(
            {"error": "limit must be between 1 and 10."}, status_code=400
        )

    try:
        results = researcher.search(query, limit=limit)
    except ResearchError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)

    return {
        "query": query,
        "source": "Wikipedia",
        "count": len(results),
        "results": results,
    }


@app.get("/api/article")
def article(title: str = ""):
    clean_title = title.strip()
    if not clean_title:
        return JSONResponse(
            {"error": "Enter an article title."}, status_code=400
        )
    try:
        return researcher.article(clean_title)
    except AmbiguousArticle as exc:
        return JSONResponse(
            {"error": str(exc), "options": exc.options}, status_code=409
        )
    except ResearchError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)


# Keep the frontend URLs unchanged: index.html requests /assets/style.css
# and /assets/app.js, so FastAPI serves the existing static directory there.
app.mount(
    "/assets",
    StaticFiles(directory=STATIC_DIR, check_dir=True),
    name="assets",
)
