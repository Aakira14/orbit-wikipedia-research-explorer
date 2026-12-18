import pytest

from orbit.core.tokenizer import term_frequencies, tokenize


def test_tokenize_normalizes_case_and_punctuation():
    assert tokenize("Python, PYTHON! don't stop.") == ["python", "python", "don't", "stop"]


def test_tokenize_supports_unicode_and_numbers():
    assert tokenize("東京 Python3 2026") == ["東京", "python3", "2026"]


def test_tokenize_requires_string():
    with pytest.raises(TypeError):
        tokenize(42)


def test_term_frequencies_counts_tokens():
    assert term_frequencies("code code builds ideas") == {"code": 2, "builds": 1, "ideas": 1}
