from pathlib import Path

from orbit.engine import OrbitEngine


def test_index_adds_documents_and_is_idempotent(workspace):
    _, docs, engine = workspace
    first = engine.index(docs)
    assert first["added"] == 3
    assert first["documents_total"] == 3
    second = engine.index(docs)
    assert second["unchanged"] == 3
    assert second["added"] == 0


def test_index_updates_changed_document(workspace):
    _, docs, engine = workspace
    engine.index(docs)
    file = docs / "python.md"
    file.write_text("Python programming and search engines.", encoding="utf-8")
    report = engine.index(docs)
    assert report["updated"] == 1
    assert report["documents_total"] == 3
    assert engine.search("search engines")[0].title == "Python"


def test_unsupported_files_are_ignored(tmp_path: Path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "image.png").write_bytes(b"not a document")
    engine = OrbitEngine(tmp_path / "db.sqlite")
    report = engine.index(docs)
    assert report["scanned"] == 0
    assert report["documents_total"] == 0
    assert report["issues"]


def test_large_and_binary_files_are_skipped(tmp_path: Path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "large.txt").write_text("x" * 100, encoding="utf-8")
    (docs / "binary.txt").write_bytes(b"hello\x00world")
    engine = OrbitEngine(tmp_path / "db.sqlite")
    report = engine.index(docs, max_file_bytes=50)
    assert report["scanned"] == 0
    assert len(report["issues"]) == 2


def test_incremental_and_fresh_indexes_produce_same_scores(tmp_path: Path):
    incremental_docs = tmp_path / "incremental"
    incremental_docs.mkdir()
    (incremental_docs / "alpha.md").write_text("alpha beta gamma", encoding="utf-8")
    incremental_engine = OrbitEngine(tmp_path / "incremental.db")
    incremental_engine.index(incremental_docs)
    (incremental_docs / "delta.md").write_text("delta epsilon zeta", encoding="utf-8")
    incremental_engine.index(incremental_docs)

    fresh_docs = tmp_path / "fresh"
    fresh_docs.mkdir()
    (fresh_docs / "alpha.md").write_text("alpha beta gamma", encoding="utf-8")
    (fresh_docs / "delta.md").write_text("delta epsilon zeta", encoding="utf-8")
    fresh_engine = OrbitEngine(tmp_path / "fresh.db")
    fresh_engine.index(fresh_docs)

    incremental_score = incremental_engine.search("alpha beta")[0].score
    fresh_score = fresh_engine.search("alpha beta")[0].score
    assert abs(incremental_score - fresh_score) < 1e-12


def test_scanner_skips_generated_and_hidden_directories(tmp_path: Path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "visible.md").write_text("visible searchable content", encoding="utf-8")
    for folder in (".private", ".venv", "node_modules", "__pycache__"):
        hidden = docs / folder
        hidden.mkdir()
        (hidden / "hidden.md").write_text("must not be indexed", encoding="utf-8")
    engine = OrbitEngine(tmp_path / "db.sqlite")
    report = engine.index(docs)
    assert report["added"] == 1
    assert engine.search("visible")
    assert engine.search("hidden") == []
