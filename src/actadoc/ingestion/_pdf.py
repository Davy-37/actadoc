"""Reading PDF files: text layers and routing (input/output at the edge)."""

from __future__ import annotations

from pathlib import Path

from actadoc.ingestion._routing import MIN_NATIVE_CHARS, RoutedPage, route_page


class PdfReadError(ValueError):
    """Raised when a file cannot be read as a PDF.

    Covers files that are not PDFs, damaged or empty PDFs, and PDFs that
    need a password to be opened.
    """


def _normalize_newlines(text: str) -> str:
    r"""Replace ``\r\n`` and ``\r`` line breaks with ``\n``."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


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
    import pypdfium2 as pdfium

    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"{path} does not exist or is not a file")
    try:
        document = pdfium.PdfDocument(path)
    except pdfium.PdfiumError as error:
        raise PdfReadError(f"cannot read {path} as a PDF: {error}") from error
    try:
        return [_normalize_newlines(page.get_textpage().get_text_range()) for page in document]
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
