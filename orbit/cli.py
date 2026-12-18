"""Command-line interface for ORBIT."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

from orbit import __version__
from orbit.engine import OrbitEngine
from orbit.utils import human_size
from orbit.research import AmbiguousArticle, ResearchError, WikipediaResearcher


def default_database_path() -> Path:
    override = os.environ.get("ORBIT_DB")
    return Path(override).expanduser() if override else Path.home() / ".orbit" / "orbit.db"


def _supports_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _supports_color() else text


def banner() -> None:
    print(paint(r"""
   ____  ____  ____  ______
  / __ \/ __ \/ __ \/_  __/
 / / / / /_/ / /_/ / / /
/_/ /_/\____/\____/ /_/
""", "96;1"))
    print(paint(f"  WIKIPEDIA RESEARCH EXPLORER  ·  v{__version__}", "90"))
    print()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="orbit",
        description="ORBIT — a Wikipedia-powered research explorer with an optional local document index.",
        epilog="Wikipedia search requires an internet connection. Local indexing remains available as a separate feature.",
    )
    parser.add_argument("--db", type=Path, default=default_database_path(), help="database file (default: ~/.orbit/orbit.db)")
    parser.add_argument("--version", action="version", version=f"ORBIT {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="initialize the ORBIT database")

    index_parser = commands.add_parser("index", help="index a file or directory")
    index_parser.add_argument("path", type=Path, help="file or directory to scan recursively")
    index_parser.add_argument("--max-size-mb", type=float, default=5.0, help="maximum file size to read (default: 5 MB)")

    search_parser = commands.add_parser("search", help="search Wikipedia for a topic")
    search_parser.add_argument("query", help="topic or phrase to research")
    search_parser.add_argument("-n", "--limit", type=int, default=7, help="maximum Wikipedia results (1–10; default: 7)")

    article_parser = commands.add_parser("article", help="read a Wikipedia article in the terminal")
    article_parser.add_argument("title", help="Wikipedia article title")

    local_search_parser = commands.add_parser("local-search", help="search your separately indexed local documents")
    local_search_parser.add_argument("query", help="words to search for")
    local_search_parser.add_argument("-n", "--limit", type=int, default=10, help="maximum results (1–100; default: 10)")
    local_search_parser.add_argument("-t", "--type", dest="file_type", choices=["txt", "md", "py", "json"], help="filter by file type")

    stats_parser = commands.add_parser("stats", help="show your index statistics")
    history_parser = commands.add_parser("history", help="show recent searches")
    history_parser.add_argument("-n", "--limit", type=int, default=10)
    commands.add_parser("duplicates", help="find files with identical content")

    serve_parser = commands.add_parser("serve", help="launch the local web dashboard")
    serve_parser.add_argument("--host", default="127.0.0.1", help="host to bind (default: 127.0.0.1)")
    serve_parser.add_argument("--port", type=int, default=8765, help="port to bind (default: 8765)")
    return parser


def run(args: argparse.Namespace) -> int:
    engine = OrbitEngine(args.db)
    if args.command == "init":
        print(paint("✓ ORBIT database is ready", "92;1"))
        print(f"  Database: {args.db.expanduser().resolve()}")
        return 0

    if args.command == "index":
        max_bytes = int(max(0.1, args.max_size_mb) * 1024 * 1024)
        print(paint("Scanning documents…", "96"))
        report = engine.index(args.path, max_file_bytes=max_bytes)
        print(paint("\n  INDEX REPORT", "1;96"))
        print(f"  Scanned:   {report['scanned']}")
        print(f"  Added:     {paint(str(report['added']), '92;1')}")
        print(f"  Updated:   {report['updated']}")
        print(f"  Unchanged: {report['unchanged']}")
        print(f"  Total:     {report['documents_total']} documents")
        print(f"  Tokens:    {report['tokens_processed']:,} processed in this run")
        if report["issues"]:
            print(paint(f"\n  {len(report['issues'])} issue(s):", "93"))
            for issue in report["issues"]:
                print(f"  • {issue['path']}: {issue['message']}")
        return 0

    if args.command == "search":
        if args.limit < 1 or args.limit > 10:
            print("Error: --limit must be between 1 and 10.", file=sys.stderr)
            return 2
        results = WikipediaResearcher().search(args.query, limit=args.limit)
        print(paint(f'\n  WIKIPEDIA RESULTS FOR  “{args.query}”', "1;96"))
        print()
        if not results:
            print("  No articles found. Try another topic or a more specific phrase.")
            return 0
        for number, result in enumerate(results, 1):
            print(f"  {paint(f'{number:02d}', '96;1')}  {paint(result['title'], '1')}")
            print(f"      {result['summary']}\n")
            print(f"      {paint(result['url'], '36')}\n")
        print(paint(f"  {len(results)} article(s) · retrieved from Wikipedia", "90"))
        return 0

    if args.command == "article":
        article = WikipediaResearcher().article(args.title)
        print(paint(f"\n  {article['title']}", "1;96"))
        print(f"  {article['url']}\n")
        if article.get("summary"):
            print(f"  {article['summary']}\n")
        for section in article["sections"]:
            print(paint(f"\n  {section['title'].upper()}", "1;95"))
            print(section["content"])
        if article.get("truncated"):
            print("\n  [Article shortened. Open the source URL for the complete page.]")
        return 0

    if args.command == "local-search":
        if args.limit < 1 or args.limit > 100:
            print("Error: --limit must be between 1 and 100.", file=sys.stderr)
            return 2
        results = engine.search(args.query, limit=args.limit, file_type=args.file_type)
        print(paint(f'\n  LOCAL DOCUMENT RESULTS FOR  “{args.query}”', "1;96"))
        print()
        if not results:
            print("  No matches found. Index a folder first or try another query.")
            return 0
        for number, result in enumerate(results, 1):
            score = f"{result.score * 100:5.1f}%"
            print(f"  {paint(f'{number:02d}', '96;1')}  {paint(result.title, '1')}  {paint(score, '92')}")
            print(f"      {result.path}")
            print(f"      {paint(result.snippet, '90')}\n")
        return 0

    if args.command == "stats":
        stats = engine.database.stats()
        print(paint("\n  ORBIT INDEX", "1;96"))
        print(f"  Documents       {stats['documents']:,}")
        print(f"  Unique terms    {stats['terms']:,}")
        print(f"  Indexed tokens  {stats['tokens']:,}")
        print(f"  Disk content    {human_size(stats['bytes'])}")
        print(f"  Searches        {stats['searches']:,}")
        print(f"  Last indexed    {stats['last_indexed'] or 'Not yet indexed'}")
        return 0

    if args.command == "history":
        for item in engine.database.history(args.limit):
            print(f"  {item['searched_at']}  ·  {item['results_count']:>3} result(s)  ·  {item['query']}")
        return 0

    if args.command == "duplicates":
        groups = engine.database.duplicates()
        if not groups:
            print("  No duplicate documents found.")
        for group in groups:
            print(paint(f"\n  {group['copies']} identical copies", "93;1"))
            for path in group["paths"].splitlines():
                print(f"    {path}")
        return 0

    if args.command == "serve":
        if not 1 <= args.port <= 65535:
            print("Error: port must be between 1 and 65535.", file=sys.stderr)
            return 2
        from orbit.web import serve
        serve(args.db, host=args.host, port=args.port)
        return 0

    return 0


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    banner()
    try:
        exit_code = run(args)
    except AmbiguousArticle as exc:
        print(paint(str(exc), "93;1"), file=sys.stderr)
        for option in exc.options:
            print(f"  - {option}", file=sys.stderr)
        exit_code = 1
    except ResearchError as exc:
        print(paint(str(exc), "91;1"), file=sys.stderr)
        exit_code = 1
    except (OSError, ValueError) as exc:
        print(paint(f"Error: {exc}", "91;1"), file=sys.stderr)
        exit_code = 1
    except KeyboardInterrupt:
        print("\nStopped.")
        exit_code = 130
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
