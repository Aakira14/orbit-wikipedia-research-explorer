"""Application-level orchestration for indexing and searching."""

from __future__ import annotations

from pathlib import Path

from orbit.indexer.scanner import scan_source
from orbit.storage.database import Database


class OrbitEngine:
    def __init__(self, database_path: str | Path):
        self.database = Database(database_path)

    def index(self, source: str | Path, max_file_bytes: int = 5 * 1024 * 1024) -> dict:
        records, issues = scan_source(source, max_file_bytes=max_file_bytes)
        report = self.database.index_documents(records)
        report["scanned"] = len(records)
        report["issues"] = [{"path": issue.path, "message": issue.message} for issue in issues]
        return report

    def search(self, query: str, limit: int = 10, file_type: str | None = None, save_history: bool = True):
        results = self.database.search(query, limit=limit, file_type=file_type)
        if save_history and query.strip():
            self.database.record_search(query, len(results))
        return results
