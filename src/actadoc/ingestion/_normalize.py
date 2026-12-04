"""Text normalization applied before comparing a reference text with an OCR output."""

from __future__ import annotations

import unicodedata

from pydantic import BaseModel, ConfigDict


class TextNormalizer(BaseModel):
    r"""Normalize a text before computing error rates.

    Always applied: Unicode NFC composition, then every run of whitespace
    (spaces, non-breaking spaces, tabs, line breaks) becomes one space, and
    leading and trailing whitespace is removed. Layout differences between a
    reference text and an OCR output are therefore not counted as errors.

    The options below remove more information; all are off by default, so
    that case, accents and punctuation errors count.

    Parameters
    ----------
    lowercase : bool, default=False
        Convert the text to lowercase.
    remove_accents : bool, default=False
        Remove combining marks (``é`` becomes ``e``). Ligatures such as
        ``œ`` are kept.
    remove_punctuation : bool, default=False
        Remove Unicode punctuation characters (category ``P``: ``.,;:!?«»()-'``
        and others). Symbols such as ``€``, ``²`` or ``°`` are kept.

    Examples
    --------
    >>> normalize = TextNormalizer()
    >>> normalize("Loyer : 850 €\r\n  par mois")
    'Loyer : 850 € par mois'
    >>> TextNormalizer(lowercase=True, remove_accents=True)("Été")
    'ete'
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    lowercase: bool = False
    remove_accents: bool = False
    remove_punctuation: bool = False

    def __call__(self, text: str) -> str:
        """Return the normalized text.

        Parameters
        ----------
        text : str
            Text to normalize.

        Returns
        -------
        str
            Normalized text, in NFC form, words separated by single spaces.
        """
        text = unicodedata.normalize("NFC", text)
        if self.lowercase:
            text = text.lower()
        if self.remove_accents:
            decomposed = unicodedata.normalize("NFD", text)
            text = unicodedata.normalize(
                "NFC", "".join(c for c in decomposed if not unicodedata.combining(c))
            )
        if self.remove_punctuation:
            text = "".join(c for c in text if not unicodedata.category(c).startswith("P"))
        return " ".join(text.split())
