"""Text normalization before computing error rates."""

import unicodedata

import pytest
from pydantic import ValidationError

from actadoc.ingestion._normalize import TextNormalizer

DEFAULT = TextNormalizer()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", ""),
        ("   \n\t ", ""),
        ("Bail\r\nd'habitation", "Bail d'habitation"),
        ("850 €", "850 €"),  # non-breaking space, common in French typography
        ("  a   b  ", "a b"),
    ],
)
def test_whitespace_is_collapsed(text, expected):
    assert DEFAULT(text) == expected


def test_composed_and_decomposed_accents_are_equal():
    decomposed = unicodedata.normalize("NFD", "Société")
    assert decomposed != "Société"
    assert DEFAULT(decomposed) == DEFAULT("Société") == "Société"


def test_case_accents_and_punctuation_are_kept_by_default():
    text = "LOYER : 850,00 € (révisable)."
    assert DEFAULT(text) == text


def test_lowercase():
    assert TextNormalizer(lowercase=True)("Le BAILLEUR") == "le bailleur"


@pytest.mark.parametrize(
    ("text", "expected"),
    [("Désignation", "Designation"), ("à çà où", "a ca ou"), ("cœur", "cœur"), ("ÉTÉ", "ETE")],
)
def test_remove_accents(text, expected):
    assert TextNormalizer(remove_accents=True)(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("« le bailleur » ;", "le bailleur"),
        ("l'acquéreur, M. Dupont.", "lacquéreur M Dupont"),
        ("38,9 m² ; 850 € ; 20 °C", "389 m² 850 € 20 °C"),  # symbols are kept
    ],
)
def test_remove_punctuation(text, expected):
    assert TextNormalizer(remove_punctuation=True)(text) == expected


def test_all_options_together():
    normalize = TextNormalizer(lowercase=True, remove_accents=True, remove_punctuation=True)
    assert normalize("Été : « Bail »\n") == "ete bail"


def test_normalizer_is_immutable_and_rejects_unknown_options():
    with pytest.raises(ValidationError):
        DEFAULT.lowercase = True
    with pytest.raises(ValidationError):
        TextNormalizer(strip_digits=True)
