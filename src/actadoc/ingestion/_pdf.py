"""Reading PDF files: text layers, page images and routing (input/output at the edge)."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np

from actadoc.ingestion._ocr import Image
from actadoc.ingestion._routing import MIN_NATIVE_CHARS, RoutedPage, route_page


class PdfReadError(ValueError):
    """Raised when a file cannot be read as a PDF.

    Covers files that are not PDFs, damaged or empty PDFs, and PDFs that
    need a password to be opened.
    """


# pdfium returns this code point for a hyphen that ends a line, and drops the
# line break after it.
_LINE_END_HYPHEN = "\ufffe"


def _clean_text_layer(text: str) -> str:
    r"""Normalize line breaks to ``\n`` and restore hyphens at line ends.

    pdfium replaces a hyphen that ends a line with U+FFFE and joins the two
    lines. The hyphen is put back, so that ``Navarro-les-Bains`` cut after
    ``les`` reads as written on the page. A hyphen added by word division
    (``docu-ment``) is kept too: it cannot be told apart from a hyphen that
    belongs to the word.
    """
    return text.replace("\r\n", "\n").replace("\r", "\n").replace(_LINE_END_HYPHEN, "-")


def _open(path: Path) -> Any:
    """Open a PDF with pypdfium2, converting its errors to the project's."""
    import pypdfium2 as pdfium

    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"{path} does not exist or is not a file")
    try:
        return pdfium.PdfDocument(path)
    except pdfium.PdfiumError as error:
        raise PdfReadError(f"cannot read {path} as a PDF: {error}") from error


def read_text_layers(path: Path) -> list[str]:
    r"""Extract the text layer of every page of a PDF, without OCR.

    Parameters
    ----------
    path : pathlib.Path
        PDF to read.

    Returns
    -------
    list of str
        One text per page, in page order, line breaks normalized to ``\n``.
        A page without text layer, such as a scanned page, gives ``""``.

    Raises
    ------
    FileNotFoundError
        If ``path`` does not exist or is not a file.
    PdfReadError
        If the file is not a PDF, is damaged or empty, or needs a password.
    """
    document = _open(path)
    try:
        return [_clean_text_layer(page.get_textpage().get_text_range()) for page in document]
    finally:
        document.close()


def render_pages(
    path: Path, dpi: int = 300, pages: Iterable[int] | None = None
) -> dict[int, Image]:
    """Render pages of a PDF to grayscale images, for OCR.

    Parameters
    ----------
    path : pathlib.Path
        PDF to read.
    dpi : int, default=300
        Resolution in dots per inch, ``>= 1``. 300 dpi is the usual
        resolution for OCR.
    pages : iterable of int or None, default=None
        Numbers of the pages to render, starting at 1; all pages if ``None``.

    Returns
    -------
    dict of int to numpy.ndarray
        Grayscale ``uint8`` image of each requested page, by page number, in
        increasing order.

    Raises
    ------
    FileNotFoundError
        If ``path`` does not exist or is not a file.
    PdfReadError
        If the file is not a PDF, is damaged or empty, or needs a password.
    ValueError
        If ``dpi`` is lower than 1 or a page number is out of range.
    """
    if dpi < 1:
        raise ValueError(f"dpi must be positive, got {dpi}")
    document = _open(path)
    try:
        count = len(document)
        numbers = range(1, count + 1) if pages is None else sorted(set(pages))
        for number in numbers:
            if not 1 <= number <= count:
                raise ValueError(f"page {number} is out of range 1..{count}")
        return {
            number: np.asarray(
                document[number - 1].render(scale=dpi / 72, grayscale=True).to_pil(),
                dtype=np.uint8,
            )
            for number in numbers
        }
    finally:
        document.close()


def route_pdf(path: Path, min_chars: int = MIN_NATIVE_CHARS) -> list[RoutedPage]:
    """Route every page of a PDF to its text layer or to OCR.

    Parameters
    ----------
    path : pathlib.Path
        PDF to read.
    min_chars : int, default=MIN_NATIVE_CHARS
        Minimum number of visible characters for a text layer to be used,
        see :func:`route_page`.

    Returns
    -------
    list of RoutedPage
        One decision per page, in page order. A PDF may mix native and
        scanned pages.

    Raises
    ------
    FileNotFoundError
        If ``path`` does not exist or is not a file.
    PdfReadError
        If the file is not a PDF, is damaged or empty, or needs a password.
    ValueError
        If ``min_chars`` is lower than 1.
    """
    return [
        RoutedPage(number=number, source=route_page(text, min_chars), text_layer=text)
        for number, text in enumerate(read_text_layers(path), start=1)
    ]
