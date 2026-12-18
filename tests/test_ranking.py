import math
import pytest

from orbit.core.ranking import inverse_document_frequency, sublinear_tf


def test_idf_is_higher_for_rarer_terms():
    assert inverse_document_frequency(10, 1) > inverse_document_frequency(10, 10)


def test_idf_handles_zero_documents():
    assert inverse_document_frequency(0, 0) == 1.0


def test_invalid_document_frequencies_raise():
    with pytest.raises(ValueError):
        inverse_document_frequency(3, 4)


def test_sublinear_tf_dampens_repetition():
    assert sublinear_tf(1) == 1.0
    assert sublinear_tf(4) < 4
    assert sublinear_tf(0) == 0.0


def test_cosine_similarity_matches_direction():
    from orbit.core.ranking import cosine_tfidf_score

    dfs = {"python": 2, "code": 2, "robot": 1}
    same = cosine_tfidf_score({"python": 1, "code": 1}, {"python": 1, "code": 1}, dfs, 3)
    orthogonal = cosine_tfidf_score({"robot": 2}, {"python": 1}, dfs, 3)
    assert math.isclose(same, 1.0, rel_tol=1e-9)
    assert orthogonal == 0.0
