"""Indicators of how hard a synthetic corpus is to classify.

A corpus whose document types can be told apart from a few fixed words
measures nothing useful about a classifier. These indicators are reported in
``METRICS.md`` for each corpus version.
"""

from __future__ import annotations

import random
import re
from collections.abc import Sequence
from dataclasses import dataclass

_WORD = re.compile(r"[^\W\d_]+")

Sample = tuple[str, str]
"""A document as ``(type, text)``."""


def vocabulary(text: str) -> set[str]:
    """Return the distinct words of a text, in lower case, without digits.

    Parameters
    ----------
    text : str
        Any text.

    Returns
    -------
    set of str
        Words made of letters only.

    Examples
    --------
    >>> sorted(vocabulary("Loyer : 850,00 € ; LOYER révisé l'an"))
    ['an', 'l', 'loyer', 'révisé']
    """
    return {word.lower() for word in _WORD.findall(text)}


@dataclass(frozen=True)
class VocabularyShare:
    """Vocabulary of one document type compared with the other types.

    Parameters
    ----------
    words : int
        Distinct words used by documents of this type.
    shared : int
        Words that also appear in at least one other type.

    Attributes
    ----------
    exclusive : int
        Words used by this type only.
    shared_share : float
        ``shared / words``, 0 for an empty vocabulary.
    """

    words: int
    shared: int

    @property
    def exclusive(self) -> int:
        """Words used by this type only."""
        return self.words - self.shared

    @property
    def shared_share(self) -> float:
        """Share of the vocabulary that also appears in another type."""
        return self.shared / self.words if self.words else 0.0


def vocabulary_overlap(samples: Sequence[Sample]) -> dict[str, VocabularyShare]:
    """Measure how much of each type's vocabulary the other types also use.

    Parameters
    ----------
    samples : sequence of (str, str)
        Documents as ``(type, text)``.

    Returns
    -------
    dict
        One :class:`VocabularyShare` per type, in order of first appearance.

    Examples
    --------
    >>> overlap = vocabulary_overlap([("a", "bail loyer"), ("b", "vente loyer")])
    >>> overlap["a"].words, overlap["a"].shared, overlap["a"].exclusive
    (2, 1, 1)
    """
    per_type: dict[str, set[str]] = {}
    for doc_type, text in samples:
        per_type.setdefault(doc_type, set()).update(vocabulary(text))
    result = {}
    for doc_type, words in per_type.items():
        others = set().union(*(w for t, w in per_type.items() if t != doc_type))
        result[doc_type] = VocabularyShare(words=len(words), shared=len(words & others))
    return result


def excerpts(text: str, length: int, count: int, rng: random.Random) -> list[str]:
    """Cut excerpts of consecutive words out of a text.

    Parameters
    ----------
    text : str
        Text of one document.
    length : int
        Words per excerpt, ``>= 1``. A text shorter than that gives itself.
    count : int
        Number of excerpts, ``>= 1``; their start positions are drawn with
        ``rng`` and may overlap.
    rng : random.Random
        Random generator for the start positions.

    Returns
    -------
    list of str
        ``count`` excerpts, words joined by single spaces.

    Raises
    ------
    ValueError
        If ``length`` or ``count`` is smaller than 1.
    """
    if length < 1 or count < 1:
        raise ValueError(f"length and count must be >= 1, got {length} and {count}")
    words = text.split()
    last_start = max(len(words) - length, 0)
    starts = [rng.randint(0, last_start) for _ in range(count)]
    return [" ".join(words[start : start + length]) for start in starts]


def classification_accuracy(
    train: Sequence[Sample],
    test: Sequence[Sample],
    length: int | None = None,
    count: int = 5,
    seed: int = 0,
) -> float:
    """Accuracy of a TF-IDF and logistic regression classifier of document types.

    The classifier is trained on full documents. It is tested either on full
    documents or on excerpts of ``length`` consecutive words, to show how
    little text it needs.

    Parameters
    ----------
    train : sequence of (str, str)
        Training documents as ``(type, text)``.
    test : sequence of (str, str)
        Held-out documents as ``(type, text)``; must not appear in ``train``.
    length : int or None, default=None
        Words per test excerpt; ``None`` tests on full documents.
    count : int, default=5
        Excerpts per test document when ``length`` is given.
    seed : int, default=0
        Seed of the excerpt positions.

    Returns
    -------
    float
        Share of test texts whose type is predicted correctly.

    Raises
    ------
    ValueError
        If ``train`` has fewer than 2 types or ``test`` is empty.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    if len({doc_type for doc_type, _ in train}) < 2:
        raise ValueError("train must contain at least 2 document types")
    if not test:
        raise ValueError("test must not be empty")
    model = make_pipeline(TfidfVectorizer(), LogisticRegression(max_iter=1000))
    model.fit([text for _, text in train], [doc_type for doc_type, _ in train])

    if length is None:
        texts, labels = [text for _, text in test], [doc_type for doc_type, _ in test]
    else:
        rng = random.Random(seed)
        texts, labels = [], []
        for doc_type, text in test:
            cut = excerpts(text, length, count, rng)
            texts += cut
            labels += [doc_type] * len(cut)
    predicted = model.predict(texts)
    return sum(p == label for p, label in zip(predicted, labels, strict=True)) / len(labels)
