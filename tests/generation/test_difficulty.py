"""Indicators of corpus difficulty."""

import random

import pytest

from actadoc.generation import (
    DocumentType,
    VocabularyShare,
    classification_accuracy,
    excerpts,
    generate_documents,
    vocabulary,
    vocabulary_overlap,
)


def samples(n, seed):
    return [
        (t.value, doc.text) for t in DocumentType for doc in generate_documents(t, n=n, seed=seed)
    ]


@pytest.fixture(scope="module")
def train():
    return samples(30, seed=1)


@pytest.fixture(scope="module")
def test():
    return samples(10, seed=2)


def test_vocabulary_ignores_case_digits_and_punctuation():
    assert vocabulary("Bail : 850 €, BAIL n° 12 l'été") == {"bail", "n", "l", "été"}


def test_vocabulary_overlap_counts_shared_and_exclusive_words():
    overlap = vocabulary_overlap(
        [("a", "bail loyer"), ("a", "charges"), ("b", "vente loyer"), ("c", "vente")]
    )
    assert overlap == {
        "a": VocabularyShare(words=3, shared=1),
        "b": VocabularyShare(words=2, shared=2),
        "c": VocabularyShare(words=1, shared=1),
    }
    assert (overlap["a"].exclusive, overlap["a"].shared_share) == (2, pytest.approx(1 / 3))


def test_empty_vocabulary_has_no_shared_share():
    assert VocabularyShare(words=0, shared=0).shared_share == 0.0


def test_generated_types_share_part_of_their_vocabulary(train):
    overlap = vocabulary_overlap(train)
    assert set(overlap) == {t.value for t in DocumentType}
    for share in overlap.values():
        assert 0 < share.shared < share.words


def test_excerpts_are_consecutive_words_of_the_text():
    text = " ".join(f"w{i}" for i in range(30))
    for excerpt in excerpts(text, 5, 20, random.Random(0)):
        words = excerpt.split()
        assert len(words) == 5
        first = int(words[0][1:])
        assert words == [f"w{i}" for i in range(first, first + 5)]


def test_short_text_gives_itself():
    assert excerpts("un deux", 5, 2, random.Random(0)) == ["un deux", "un deux"]


@pytest.mark.parametrize(("length", "count"), [(0, 1), (1, 0)])
def test_invalid_excerpt_settings_are_rejected(length, count):
    with pytest.raises(ValueError, match=">= 1"):
        excerpts("un deux", length, count, random.Random(0))


def test_full_documents_are_classified(train, test):
    assert classification_accuracy(train, test) > 0.9


def test_excerpts_are_harder_than_full_documents(train, test):
    full = classification_accuracy(train, test)
    short = classification_accuracy(train, test, length=3, count=5, seed=0)
    assert 1 / 3 < short <= full
    assert classification_accuracy(train, test, length=3, seed=0) == short  # reproducible


def test_invalid_training_or_test_sets_are_rejected(train):
    with pytest.raises(ValueError, match="2 document types"):
        classification_accuracy([("a", "bail")], [("a", "bail")])
    with pytest.raises(ValueError, match="empty"):
        classification_accuracy(train, [])
