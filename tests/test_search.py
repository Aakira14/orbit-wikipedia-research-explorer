def test_search_returns_relevant_documents(workspace):
    _, docs, engine = workspace
    engine.index(docs)
    results = engine.search("python programming")
    assert results
    assert results[0].title == "Python"
    assert 0 < results[0].score <= 1


def test_search_is_case_insensitive_and_handles_punctuation(workspace):
    _, docs, engine = workspace
    engine.index(docs)
    assert engine.search("PYTHON!!!")


def test_search_can_filter_file_type(workspace):
    _, docs, engine = workspace
    engine.index(docs)
    results = engine.search("programming", file_type="txt")
    assert results
    assert all(item.file_type == "txt" for item in results)


def test_search_unknown_terms_returns_empty_list(workspace):
    _, docs, engine = workspace
    engine.index(docs)
    assert engine.search("quantum banana spaceship") == []


def test_history_and_duplicates(workspace):
    _, docs, engine = workspace
    engine.index(docs)
    engine.search("robotics")
    assert engine.database.history()[0]["query"] == "robotics"
    duplicate = docs / "copy.txt"
    duplicate.write_text((docs / "robotics.txt").read_text(encoding="utf-8"), encoding="utf-8")
    engine.index(docs)
    assert engine.database.duplicates()


def test_filtered_search_keeps_full_query_weights(workspace):
    _, docs, engine = workspace
    engine.index(docs)
    results = engine.search("python machine", file_type="json")
    assert len(results) == 1
    # The unfiltered query vector contains both terms, so this is not a 100% match.
    assert results[0].score < 1.0


def test_large_vocabulary_document_and_query_are_chunked(tmp_path):
    from pathlib import Path
    from orbit.engine import OrbitEngine

    docs = tmp_path / "docs"
    docs.mkdir()
    terms = [f"word{index:04d}" for index in range(1100)]
    (docs / "large-vocabulary.txt").write_text(" ".join(terms), encoding="utf-8")
    engine = OrbitEngine(tmp_path / "orbit.db")
    assert engine.index(docs)["added"] == 1
    results = engine.search(" ".join(terms), limit=5)
    assert len(results) == 1
    assert results[0].score > 0.99
