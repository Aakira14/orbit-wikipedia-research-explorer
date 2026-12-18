"""TF-IDF weighting helpers used by the search engine."""

from __future__ import annotations

import math
from collections.abc import Mapping


def inverse_document_frequency(total_documents: int, document_frequency: int) -> float:
    """Smoothed IDF: log((N + 1) / (df + 1)) + 1.

    Smoothing keeps weights finite for very common terms and gives every known
    term a positive weight. Empty corpora return 1.0 for predictable behavior.
    """
    if total_documents < 0 or document_frequency < 0:
        raise ValueError("Document counts cannot be negative")
    if document_frequency > total_documents:
        raise ValueError("Document frequency cannot exceed corpus size")
    return math.log((total_documents + 1) / (document_frequency + 1)) + 1.0


def sublinear_tf(frequency: int) -> float:
    """Dampen repeated terms using 1 + log(frequency)."""
    if frequency < 0:
        raise ValueError("Term frequency cannot be negative")
    return 0.0 if frequency == 0 else 1.0 + math.log(frequency)


def vector_norm(
    frequencies: Mapping[str, int],
    document_frequencies: Mapping[str, int],
    total_documents: int,
) -> float:
    """Compute the L2 norm of a document's TF-IDF vector."""
    squared = 0.0
    for term, frequency in frequencies.items():
        idf = inverse_document_frequency(total_documents, document_frequencies[term])
        weight = sublinear_tf(frequency) * idf
        squared += weight * weight
    return math.sqrt(squared)


def cosine_tfidf_score(
    document_term_frequencies: Mapping[str, int],
    query_term_frequencies: Mapping[str, int],
    corpus_document_frequencies: Mapping[str, int],
    total_documents: int,
) -> float:
    """Compute cosine similarity between two TF-IDF vectors.

    Terms absent from the corpus are ignored. The document vector includes all
    of its terms, while the query vector includes all known query terms.
    """
    if total_documents <= 0:
        return 0.0

    def weight(term: str, frequency: int) -> float:
        df = corpus_document_frequencies.get(term)
        if df is None or frequency <= 0:
            return 0.0
        return sublinear_tf(frequency) * inverse_document_frequency(total_documents, df)

    document_weights = {
        term: weight(term, frequency)
        for term, frequency in document_term_frequencies.items()
        if frequency > 0
    }
    query_weights = {
        term: weight(term, frequency)
        for term, frequency in query_term_frequencies.items()
        if frequency > 0 and term in corpus_document_frequencies
    }
    if not document_weights or not query_weights:
        return 0.0

    document_norm = math.sqrt(sum(value * value for value in document_weights.values()))
    query_norm = math.sqrt(sum(value * value for value in query_weights.values()))
    if document_norm == 0 or query_norm == 0:
        return 0.0
    dot_product = sum(
        document_weight * query_weights.get(term, 0.0)
        for term, document_weight in document_weights.items()
    )
    return max(0.0, min(dot_product / (document_norm * query_norm), 1.0))
