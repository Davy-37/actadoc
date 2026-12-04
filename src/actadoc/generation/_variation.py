"""Variation of the wording and layout of generated documents."""

from __future__ import annotations

import random
from collections.abc import Sequence
from enum import StrEnum
from typing import TypeVar

T = TypeVar("T")

_ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")


class HeadingStyle(StrEnum):
    """How section headings are numbered."""

    ROMAN = "roman"  # I. DÉSIGNATION DES PARTIES
    ARABIC = "arabic"  # 1. DÉSIGNATION DES PARTIES
    ARTICLE = "article"  # ARTICLE 1 - DÉSIGNATION DES PARTIES
    PLAIN = "plain"  # DÉSIGNATION DES PARTIES


class TextVariation:
    """Choices of wording and layout for one document, drawn from its own random stream.

    A generator asks this object for headings, phrasings, optional sections
    and section orders. All choices come from ``rng``, which is separate from
    the stream that draws the values (names, amounts, dates): changing the
    wording does not change the values.

    Parameters
    ----------
    rng : random.Random
        Random generator reserved for wording and layout.
    style : HeadingStyle or None, default=None
        Heading style of the whole document; drawn from ``rng`` if ``None``.

    Attributes
    ----------
    style : HeadingStyle
        Heading style used by :meth:`heading`.

    Examples
    --------
    >>> variation = TextVariation(random.Random(0), style=HeadingStyle.ARTICLE)
    >>> variation.heading("Désignation des parties")
    'ARTICLE 1 - DÉSIGNATION DES PARTIES'
    >>> variation.heading("Objet du contrat")
    'ARTICLE 2 - OBJET DU CONTRAT'
    """

    def __init__(self, rng: random.Random, style: HeadingStyle | None = None) -> None:
        self.rng = rng
        self.style = style if style is not None else rng.choice(list(HeadingStyle))
        self._headings = 0

    @classmethod
    def for_document(
        cls, seed: int, styles: Sequence[HeadingStyle] = tuple(HeadingStyle)
    ) -> TextVariation:
        """Create the variation of the document with this seed.

        Parameters
        ----------
        seed : int
            Seed of the document.
        styles : sequence of HeadingStyle, default=all styles
            Heading styles allowed for this document type, not empty.

        Returns
        -------
        TextVariation
            Variation drawn from a stream derived from ``seed`` but distinct
            from ``random.Random(seed)``.

        Raises
        ------
        ValueError
            If ``styles`` is empty.
        """
        if not styles:
            raise ValueError("styles must not be empty")
        rng = random.Random(f"text-variation-{seed}")
        return cls(rng, style=rng.choice(list(styles)))

    def heading(self, title: str) -> str:
        """Return the next section heading, numbered in the document's style.

        Headings are in capital letters, which the PDF rendering shows as
        section titles.

        Parameters
        ----------
        title : str
            Title of the section, in any case.

        Returns
        -------
        str
            Numbered heading, e.g. ``"III. GARANTIES"``.

        Raises
        ------
        ValueError
            If more than 12 headings are requested in the roman style.
        """
        self._headings += 1
        number, title = self._headings, title.upper()
        if self.style is HeadingStyle.ROMAN:
            if number > len(_ROMAN):
                raise ValueError(f"at most {len(_ROMAN)} roman headings")
            return f"{_ROMAN[number - 1]}. {title}"
        if self.style is HeadingStyle.ARABIC:
            return f"{number}. {title}"
        if self.style is HeadingStyle.ARTICLE:
            return f"ARTICLE {number} - {title}"
        return title

    def pick(self, options: Sequence[T]) -> T:
        """Choose one of several equivalent options (phrasings, titles).

        Parameters
        ----------
        options : sequence
            Options to choose from, not empty.

        Returns
        -------
        object
            One of ``options``.

        Raises
        ------
        ValueError
            If ``options`` is empty.
        """
        if not options:
            raise ValueError("options must not be empty")
        return options[self.rng.randrange(len(options))]

    def maybe(self, probability: float) -> bool:
        """Decide whether an optional part is included.

        Parameters
        ----------
        probability : float
            Probability of including it, between 0 and 1.

        Returns
        -------
        bool
            ``True`` with the given probability.

        Raises
        ------
        ValueError
            If ``probability`` is outside ``[0, 1]``.
        """
        if not 0.0 <= probability <= 1.0:
            raise ValueError(f"probability must be between 0 and 1, got {probability}")
        return self.rng.random() < probability

    def shuffled(self, items: Sequence[T]) -> list[T]:
        """Return the items in a random order, for sections whose order is free.

        Parameters
        ----------
        items : sequence
            Items to reorder; not modified.

        Returns
        -------
        list
            A new list with the same items.
        """
        result = list(items)
        self.rng.shuffle(result)
        return result
