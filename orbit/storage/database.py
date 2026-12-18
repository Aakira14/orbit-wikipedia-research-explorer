"""SQLite database and persistence operations for ORBIT."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import math
from pathlib import Path
import sqlite3
from typing import Iterator

from orbit.core.search import SearchResult, make_snippet
from orbit.core.tokenizer import term_frequencies, tokenize
from orbit.indexer.scanner import ScannedDocument

SCHEMA_VERSION = 1
SQLITE_SAFE_PARAMETER_COUNT = 900


def _chunks(items: list[str], size: int = SQLITE_SAFE_PARAMETER_COUNT):
    for start in range(0, len(items), size):
        yield items[start:start + size]


class Database:
    """A small connection-per-operation SQLite repository."""

    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(str(self.path), timeout=15.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 15000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY,
                    path TEXT NOT NULL UNIQUE,
                    root_path TEXT NOT NULL,
                    title TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    mtime_ns INTEGER NOT NULL,
                    indexed_at TEXT NOT NULL,
                    token_count INTEGER NOT NULL DEFAULT 0,
                    vector_norm REAL NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS terms (
                    id INTEGER PRIMARY KEY,
                    term TEXT NOT NULL UNIQUE,
                    document_frequency INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS postings (
                    term_id INTEGER NOT NULL,
                    document_id INTEGER NOT NULL,
                    term_frequency INTEGER NOT NULL,
                    PRIMARY KEY (term_id, document_id),
                    FOREIGN KEY (term_id) REFERENCES terms(id) ON DELETE CASCADE,
                    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS search_history (
                    id INTEGER PRIMARY KEY,
                    query TEXT NOT NULL,
                    searched_at TEXT NOT NULL,
                    results_count INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_documents_file_type ON documents(file_type);
                CREATE INDEX IF NOT EXISTS idx_documents_indexed_at ON documents(indexed_at);
                CREATE INDEX IF NOT EXISTS idx_postings_document ON postings(document_id);
                CREATE INDEX IF NOT EXISTS idx_terms_term ON terms(term);
                CREATE INDEX IF NOT EXISTS idx_history_date ON search_history(searched_at DESC);
                """
            )
            connection.execute(
                "INSERT OR REPLACE INTO metadata(key, value) VALUES('schema_version', ?)",
                (str(SCHEMA_VERSION),),
            )

    def index_documents(self, documents: list[ScannedDocument]) -> dict[str, int]:
        """Insert or update scanned documents and rebuild only changed postings."""
        added = updated = unchanged = tokens_added = 0
        changed_ids: list[int] = []
        with self.connect() as connection:
            for document in documents:
                existing = connection.execute(
                    "SELECT id, content_hash FROM documents WHERE path = ?", (document.path,)
                ).fetchone()
                if existing and existing["content_hash"] == document.content_hash:
                    unchanged += 1
                    continue

                frequencies = term_frequencies(document.content)
                previous_id = existing["id"] if existing else None
                if existing:
                    document_id = previous_id
                    connection.execute(
                        """UPDATE documents SET root_path=?, title=?, file_type=?, content=?,
                           content_hash=?, size_bytes=?, mtime_ns=?, indexed_at=?, token_count=?,
                           vector_norm=0 WHERE id=?""",
                        (document.root_path, document.title, document.file_type, document.content,
                         document.content_hash, document.size_bytes, document.mtime_ns,
                         document.indexed_at, sum(frequencies.values()), document_id),
                    )
                    connection.execute("DELETE FROM postings WHERE document_id=?", (document_id,))
                    updated += 1
                else:
                    cursor = connection.execute(
                        """INSERT INTO documents(path, root_path, title, file_type, content,
                           content_hash, size_bytes, mtime_ns, indexed_at, token_count)
                           VALUES(?,?,?,?,?,?,?,?,?,?)""",
                        (document.path, document.root_path, document.title, document.file_type,
                         document.content, document.content_hash, document.size_bytes,
                         document.mtime_ns, document.indexed_at, sum(frequencies.values())),
                    )
                    document_id = cursor.lastrowid
                    added += 1

                if frequencies:
                    connection.executemany(
                        "INSERT OR IGNORE INTO terms(term) VALUES(?)",
                        ((term,) for term in frequencies),
                    )
                    term_ids: dict[str, int] = {}
                    all_terms = list(frequencies.keys())
                    for term_chunk in _chunks(all_terms):
                        term_ids.update({
                            row["term"]: row["id"]
                            for row in connection.execute(
                                "SELECT id, term FROM terms WHERE term IN (%s)" % ",".join("?" for _ in term_chunk),
                                tuple(term_chunk),
                            )
                        })
                    connection.executemany(
                        "INSERT INTO postings(term_id, document_id, term_frequency) VALUES(?,?,?)",
                        ((term_ids[term], document_id, frequency) for term, frequency in frequencies.items()),
                    )
                tokens_added += sum(frequencies.values())
                changed_ids.append(document_id)

            if changed_ids:
                connection.execute(
                    """UPDATE terms SET document_frequency = (
                           SELECT COUNT(*) FROM postings WHERE postings.term_id = terms.id
                       )"""
                )
                connection.execute("DELETE FROM terms WHERE document_frequency = 0")
                total_docs = connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                # Every corpus change can alter IDF, so refresh norms for the
                # entire corpus (not just changed files) to keep cosine scores valid.
                squared_norms: dict[int, float] = {}
                norm_rows = connection.execute(
                    """SELECT p.document_id, p.term_frequency, t.document_frequency
                       FROM postings p JOIN terms t ON t.id=p.term_id"""
                ).fetchall()
                for row in norm_rows:
                    tf_weight = 1.0 + math.log(row["term_frequency"])
                    idf = math.log((total_docs + 1) / (row["document_frequency"] + 1)) + 1.0
                    squared_norms[row["document_id"]] = (
                        squared_norms.get(row["document_id"], 0.0) + (tf_weight * idf) ** 2
                    )
                connection.executemany(
                    "UPDATE documents SET vector_norm=? WHERE id=?",
                    ((math.sqrt(squared_norms.get(row["id"], 0.0)), row["id"])
                     for row in connection.execute("SELECT id FROM documents")),
                )

            total_after = connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        return {
            "added": added,
            "updated": updated,
            "unchanged": unchanged,
            "documents_total": total_after,
            "tokens_processed": tokens_added,
        }

    def search(self, query: str, limit: int = 10, file_type: str | None = None) -> list[SearchResult]:
        """Search using cosine similarity over smoothed TF-IDF vectors."""
        query_counts = term_frequencies(query)
        if not query_counts:
            return []
        limit = max(1, min(int(limit), 100))
        normalized_type = file_type.casefold().lstrip(".") if file_type else None

        with self.connect() as connection:
            total_docs = connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            if total_docs == 0:
                return []
            query_terms = list(query_counts.keys())
            query_weights: dict[str, float] = {}
            for term_chunk in _chunks(query_terms):
                placeholders = ",".join("?" for _ in term_chunk)
                corpus_terms = connection.execute(
                    f"SELECT term, document_frequency FROM terms WHERE term IN ({placeholders})",
                    tuple(term_chunk),
                ).fetchall()
                for term_row in corpus_terms:
                    term = term_row["term"]
                    idf = math.log((total_docs + 1) / (term_row["document_frequency"] + 1)) + 1.0
                    query_weights[term] = (1.0 + math.log(query_counts[term])) * idf
            query_norm = math.sqrt(sum(weight * weight for weight in query_weights.values()))
            if not query_weights:
                return []

            rows = []
            for term_chunk in _chunks(list(query_weights.keys())):
                placeholders = ",".join("?" for _ in term_chunk)
                rows.extend(connection.execute(
                    f"""SELECT d.id, d.title, d.path, d.file_type, d.content, d.indexed_at,
                               d.token_count, d.vector_norm, t.term, t.document_frequency,
                               p.term_frequency
                        FROM postings p
                        JOIN terms t ON t.id=p.term_id
                        JOIN documents d ON d.id=p.document_id
                        WHERE t.term IN ({placeholders})
                        """ + (" AND d.file_type=?" if normalized_type else ""),
                    tuple(term_chunk) + ((normalized_type,) if normalized_type else ()),
                ).fetchall())
            if not rows:
                return []

            grouped: dict[int, dict] = {}
            for row in rows:
                doc_id = row["id"]
                record = grouped.setdefault(
                    doc_id,
                    {
                        "row": row,
                        "dot": 0.0,
                        "matched_terms": set(),
                    },
                )
                idf = math.log((total_docs + 1) / (row["document_frequency"] + 1)) + 1.0
                document_weight = (1.0 + math.log(row["term_frequency"])) * idf
                record["dot"] += document_weight * query_weights[row["term"]]
                record["matched_terms"].add(row["term"])

            ranked: list[SearchResult] = []
            for record in grouped.values():
                row = record["row"]
                denominator = row["vector_norm"] * query_norm
                score = record["dot"] / denominator if denominator > 0 else 0.0
                ranked.append(
                    SearchResult(
                        document_id=row["id"],
                        title=row["title"],
                        path=row["path"],
                        file_type=row["file_type"],
                        score=max(0.0, min(score, 1.0)),
                        snippet=make_snippet(row["content"], record["matched_terms"]),
                        indexed_at=row["indexed_at"],
                        token_count=row["token_count"],
                    )
                )
            ranked.sort(key=lambda result: (-result.score, result.title.casefold(), result.path.casefold()))
            return ranked[:limit]

    def record_search(self, query: str, results_count: int) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO search_history(query, searched_at, results_count) VALUES(?,?,?)",
                (query.strip(), datetime.now(timezone.utc).isoformat(timespec="seconds"), results_count),
            )

    def history(self, limit: int = 10) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT query, searched_at, results_count FROM search_history ORDER BY id DESC LIMIT ?",
                (max(1, min(int(limit), 100)),),
            ).fetchall()
            return [dict(row) for row in rows]

    def stats(self) -> dict:
        with self.connect() as connection:
            row = connection.execute(
                """SELECT COUNT(*) AS documents,
                          COALESCE(SUM(token_count), 0) AS tokens,
                          COALESCE(SUM(size_bytes), 0) AS bytes,
                          MAX(indexed_at) AS last_indexed
                   FROM documents"""
            ).fetchone()
            terms = connection.execute("SELECT COUNT(*) FROM terms").fetchone()[0]
            history = connection.execute("SELECT COUNT(*) FROM search_history").fetchone()[0]
        return {
            "documents": row["documents"],
            "terms": terms,
            "tokens": row["tokens"],
            "bytes": row["bytes"],
            "last_indexed": row["last_indexed"],
            "searches": history,
        }

    def duplicates(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT content_hash, COUNT(*) AS copies, GROUP_CONCAT(path, char(10)) AS paths
                   FROM documents GROUP BY content_hash HAVING COUNT(*) > 1
                   ORDER BY copies DESC, content_hash"""
            ).fetchall()
            return [dict(row) for row in rows]
