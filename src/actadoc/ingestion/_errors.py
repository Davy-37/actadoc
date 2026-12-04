"""Character and word error rates between a reference text and an OCR output."""

from __future__ import annotations

from collections.abc import Hashable, Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator
from rapidfuzz.distance import Levenshtein

from actadoc.ingestion._normalize import TextNormalizer

DEFAULT_NORMALIZER = TextNormalizer()
"""Normalization used when none is given: NFC and collapsed whitespace only."""


class ErrorCounts(BaseModel):
    """Edit operations that turn a reference into a hypothesis.

    Counts of several pages add up with ``+`` or :func:`sum`, so that the
    error rate of a corpus is the total number of errors divided by the total
    reference length, and long pages weigh more than short ones.

    Parameters
    ----------
    substitutions : int
        Reference units replaced by another unit.
    deletions : int
        Reference units missing from the hypothesis.
    insertions : int
        Hypothesis units absent from the reference.
    reference_length : int
        Number of units (characters or words) in the reference.

    Raises
    ------
    pydantic.ValidationError
        If a count is negative, or if substitutions and deletions together
        exceed the reference length.

    Examples
    --------
    >>> page_1 = ErrorCounts(substitutions=1, deletions=0, insertions=0, reference_length=10)
    >>> page_2 = ErrorCounts(substitutions=0, deletions=3, insertions=0, reference_length=90)
    >>> (page_1 + page_2).rate
    0.04
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    substitutions: int = Field(ge=0)
    deletions: int = Field(ge=0)
    insertions: int = Field(ge=0)
    reference_length: int = Field(ge=0)

    @model_validator(mode="after")
    def _check_reference_length(self) -> ErrorCounts:
        """Check that substitutions and deletions fit in the reference."""
        if self.substitutions + self.deletions > self.reference_length:
            raise ValueError(
                f"{self.substitutions} substitutions and {self.deletions} deletions "
                f"do not fit in a reference of length {self.reference_length}"
            )
        return self

    @property
    def errors(self) -> int:
        """Total number of edit operations (the edit distance)."""
        return self.substitutions + self.deletions + self.insertions

    @property
    def rate(self) -> float:
        """Errors divided by the reference length.

        Can exceed 1 when the hypothesis has many insertions.

        Raises
        ------
        ValueError
            If the reference is empty: the rate is undefined.
        """
        if self.reference_length == 0:
            raise ValueError("the error rate is undefined for an empty reference")
        return self.errors / self.reference_length

    def __add__(self, other: ErrorCounts) -> ErrorCounts:
        """Add the counts of two texts."""
        return ErrorCounts(
            substitutions=self.substitutions + other.substitutions,
            deletions=self.deletions + other.deletions,
            insertions=self.insertions + other.insertions,
            reference_length=self.reference_length + other.reference_length,
        )

    def __radd__(self, other: int) -> ErrorCounts:
        """Support ``sum(counts)``, which starts from ``0``."""
        if other != 0:
            raise TypeError(f"cannot add {other!r} to ErrorCounts")
        return self


def _count(reference: Sequence[Hashable], hypothesis: Sequence[Hashable]) -> ErrorCounts:
    """Count the operations of a minimal edit script between two sequences."""
    tags = [op.tag for op in Levenshtein.editops(reference, hypothesis)]
    return ErrorCounts(
        substitutions=tags.count("replace"),
        deletions=tags.count("delete"),
        insertions=tags.count("insert"),
        reference_length=len(reference),
    )


def char_errors(
    reference: str, hypothesis: str, normalizer: TextNormalizer = DEFAULT_NORMALIZER
) -> ErrorCounts:
    """Count character edits between a reference text and a hypothesis.

    Parameters
    ----------
    reference : str
        Expected text, e.g. the generated text of a document.
    hypothesis : str
        Text to evaluate, e.g. an OCR output.
    normalizer : TextNormalizer, default=DEFAULT_NORMALIZER
        Applied to both texts before counting.

    Returns
    -------
    ErrorCounts
        Substitutions, deletions and insertions of a minimal edit script
        (Levenshtein distance), and the normalized reference length.
    """
    return _count(normalizer(reference), normalizer(hypothesis))


def word_errors(
    reference: str, hypothesis: str, normalizer: TextNormalizer = DEFAULT_NORMALIZER
) -> ErrorCounts:
    """Count word edits between a reference text and a hypothesis.

    Words are the whitespace-separated tokens of the normalized texts, so a
    punctuation mark attached to a word is part of it unless the normalizer
    removes punctuation.

    Parameters
    ----------
    reference : str
        Expected text.
    hypothesis : str
        Text to evaluate.
    normalizer : TextNormalizer, default=DEFAULT_NORMALIZER
        Applied to both texts before splitting them into words.

    Returns
    -------
    ErrorCounts
        Word substitutions, deletions and insertions, and the number of
        reference words.
    """
    return _count(normalizer(reference).split(), normalizer(hypothesis).split())


def cer(reference: str, hypothesis: str, normalizer: TextNormalizer = DEFAULT_NORMALIZER) -> float:
    """Character error rate of a hypothesis against a reference.

    Parameters
    ----------
    reference : str
        Expected text, not empty after normalization.
    hypothesis : str
        Text to evaluate.
    normalizer : TextNormalizer, default=DEFAULT_NORMALIZER
        Applied to both texts before counting.

    Returns
    -------
    float
        Character edits divided by the number of reference characters;
        ``0.0`` for identical texts, can exceed ``1.0``.

    Raises
    ------
    ValueError
        If the normalized reference is empty.

    Examples
    --------
    >>> cer("850 €", "850 C")
    0.2
    """
    return char_errors(reference, hypothesis, normalizer).rate


def wer(reference: str, hypothesis: str, normalizer: TextNormalizer = DEFAULT_NORMALIZER) -> float:
    """Word error rate of a hypothesis against a reference.

    Parameters
    ----------
    reference : str
        Expected text, with at least one word after normalization.
    hypothesis : str
        Text to evaluate.
    normalizer : TextNormalizer, default=DEFAULT_NORMALIZER
        Applied to both texts before splitting them into words.

    Returns
    -------
    float
        Word edits divided by the number of reference words; ``0.0`` for
        identical texts, can exceed ``1.0``.

    Raises
    ------
    ValueError
        If the normalized reference has no word.

    Examples
    --------
    >>> wer("Loyer : 850 €", "Loyer : 850 C")
    0.25
    """
    return word_errors(reference, hypothesis, normalizer).rate
