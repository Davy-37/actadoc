"""Routing rule: read a page from its text layer, or send it to OCR."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

MIN_NATIVE_CHARS = 25
"""Default number of visible characters above which a text layer is used.

Generated native pages hold 510 to 872 visible characters and scanned pages
none. A page number or a short footer added to a scan stays below 25.
"""


class TextSource(StrEnum):
    """Where the text of a page comes from."""

    NATIVE = "native"
    OCR = "ocr"


def count_visible_chars(text: str) -> int:
    r"""Count the characters of a text that are not whitespace.

    Parameters
    ----------
    text : str
        Any text, e.g. the text layer of a PDF page.

    Returns
    -------
    int
        Number of non-whitespace characters.

    Examples
    --------
    >>> count_visible_chars(" Page 1\r\n")
    5
    """
    return sum(not c.isspace() for c in text)


def route_page(text_layer: str, min_chars: int = MIN_NATIVE_CHARS) -> TextSource:
    """Decide whether a page is read from its text layer or sent to OCR.

    Parameters
    ----------
    text_layer : str
        Text extracted from the page without OCR; empty for a scanned page.
    min_chars : int, default=MIN_NATIVE_CHARS
        Minimum number of visible characters for the text layer to be used,
        ``>= 1``.

    Returns
    -------
    TextSource
        ``NATIVE`` if the text layer has at least ``min_chars`` visible
        characters, ``OCR`` otherwise.

    Raises
    ------
    ValueError
        If ``min_chars`` is lower than 1.

    Examples
    --------
    >>> route_page("CONTRAT DE LOCATION, logement nu à usage de résidence principale")
    <TextSource.NATIVE: 'native'>
    >>> route_page("Page 1")
    <TextSource.OCR: 'ocr'>
    """
    if min_chars < 1:
        raise ValueError(f"min_chars must be at least 1, got {min_chars}")
    if count_visible_chars(text_layer) >= min_chars:
        return TextSource.NATIVE
    return TextSource.OCR


class RoutedPage(BaseModel):
    r"""Routing decision for one page of a PDF.

    Parameters
    ----------
    number : int
        Page number, starting at 1.
    source : TextSource
        ``NATIVE`` if ``text_layer`` is the text of the page, ``OCR`` if the
        page must go through OCR.
    text_layer : str
        Text found in the PDF without OCR, line breaks normalized to ``\n``.
        For an ``OCR`` page it is usually empty and is not used as the text.

    Raises
    ------
    pydantic.ValidationError
        If ``number`` is lower than 1.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int = Field(ge=1)
    source: TextSource
    text_layer: str
