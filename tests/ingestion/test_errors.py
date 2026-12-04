"""Character and word error rates."""

import random

import pytest
from pydantic import ValidationError

from actadoc.ingestion._errors import ErrorCounts, cer, char_errors, wer, word_errors
from actadoc.ingestion._normalize import TextNormalizer


def counts(s, d, i, n):
    return ErrorCounts(substitutions=s, deletions=d, insertions=i, reference_length=n)


def levenshtein(a, b):
    """Compute the edit distance by dynamic programming, to check the library."""
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, start=1):
        current = [i]
        for j, y in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


@pytest.mark.parametrize(
    ("reference", "hypothesis", "expected"),
    [
        ("chat", "chat", counts(0, 0, 0, 4)),
        ("chat", "chut", counts(1, 0, 0, 4)),
        ("bail", "bal", counts(0, 1, 0, 4)),
        ("bal", "bail", counts(0, 0, 1, 3)),
        ("850 €", "", counts(0, 5, 0, 5)),
        ("", "abc", counts(0, 0, 3, 0)),
    ],
)
def test_char_errors_by_hand(reference, hypothesis, expected):
    assert char_errors(reference, hypothesis) == expected


def test_word_errors_by_hand():
    # "bail" -> "bal" is one substitution, "signé" is missing
    assert word_errors("le bail est signé", "le bal est") == counts(1, 1, 0, 4)


@pytest.mark.parametrize(
    ("function", "reference", "hypothesis", "expected"),
    [
        (cer, "Loyer : 850 €", "Loyer : 850 €", 0.0),
        (cer, "chat", "chut", 0.25),
        (cer, "abc", "", 1.0),
        (cer, "ab", "xyzw", 2.0),  # insertions can push the rate above 1
        (wer, "le bail est signé", "le bal est", 0.5),
        (wer, "le bail", "", 1.0),
    ],
)
def test_rates(function, reference, hypothesis, expected):
    assert function(reference, hypothesis) == pytest.approx(expected)


@pytest.mark.parametrize("function", [cer, wer])
@pytest.mark.parametrize("reference", ["", " \n "])
def test_rate_of_an_empty_reference_is_undefined(function, reference):
    with pytest.raises(ValueError, match="empty reference"):
        function(reference, "texte")


def test_layout_differences_are_not_errors():
    reference = "Le présent contrat\nest conclu entre :"
    hypothesis = "Le  présent contrat est\r\nconclu entre :"
    assert cer(reference, hypothesis) == 0.0
    assert wer(reference, hypothesis) == 0.0


def test_case_counts_unless_the_normalizer_ignores_it():
    assert cer("BAIL", "bail") == 1.0
    assert cer("BAIL", "bail", TextNormalizer(lowercase=True)) == 0.0


def test_punctuation_is_part_of_the_word_by_default():
    assert wer("signé.", "signé") == 1.0
    assert wer("signé.", "signé", TextNormalizer(remove_punctuation=True)) == 0.0


def test_corpus_rate_weighs_pages_by_length():
    short = char_errors("ab", "xb")  # 1 error out of 2
    long = char_errors("a" * 98, "a" * 98)  # 0 out of 98
    assert sum([short, long]) == short + long == counts(1, 0, 0, 100)
    assert (short + long).rate == 0.01  # the mean of the page rates would give 0.25


def test_counts_add_to_zero_only():
    assert sum([counts(0, 0, 0, 3)]) == counts(0, 0, 0, 3)
    with pytest.raises(TypeError):
        1 + counts(0, 0, 0, 3)


@pytest.mark.parametrize("seed", range(25))
def test_counts_match_a_reference_implementation(seed):
    rng = random.Random(seed)
    alphabet = "abcé €,."
    reference = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 40)))
    hypothesis = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 40)))
    result = char_errors(reference, hypothesis, TextNormalizer())
    # the normalizer collapses spaces: compare on the normalized texts
    ref, hyp = TextNormalizer()(reference), TextNormalizer()(hypothesis)
    assert result.errors == levenshtein(ref, hyp)
    assert len(hyp) == len(ref) - result.deletions + result.insertions


@pytest.mark.parametrize(
    "fields",
    [
        {"substitutions": -1, "deletions": 0, "insertions": 0, "reference_length": 3},
        {"substitutions": 2, "deletions": 2, "insertions": 0, "reference_length": 3},
    ],
)
def test_impossible_counts_are_rejected(fields):
    with pytest.raises(ValidationError):
        ErrorCounts(**fields)


def test_counts_are_immutable():
    with pytest.raises(ValidationError):
        counts(0, 0, 0, 1).insertions = 2
