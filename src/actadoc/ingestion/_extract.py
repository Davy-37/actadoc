"""Text of a whole PDF: text layer for native pages, OCR for the others."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from actadoc.ingestion._ocr import OcrEngine
from actadoc.ingestion._pdf import render_pages, route_pdf
from actadoc.ingestion._preprocessor import Preprocessor
from actadoc.ingestion._routing import MIN_NATIVE_CHARS, TextSource


class PageText(BaseModel):
    """Text of one page and where it comes from.

    Parameters
    ----------
    number : int
        Page number, starting at 1.
    source : TextSource
        ``NATIVE`` if read from the text layer, ``OCR`` if recognized.
    text : str
        Text of the page.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int = Field(ge=1)
    source: TextSource
    text: str


class DocumentText(BaseModel):
    """Text of every page of a PDF.

    Parameters
    ----------
    pages : tuple of PageText
        Pages in order.
    ocr_engine : str or None, default=None
        Name and version of the OCR engine, if at least one page went
        through OCR.
    dpi : int or None, default=None
        Resolution of the page images given to OCR, if any.
    preprocessing : str or None, default=None
        Label of the preprocessing applied before OCR (``"none"`` if none),
        if at least one page went through OCR.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    pages: tuple[PageText, ...]
    ocr_engine: str | None = None
    dpi: int | None = None
    preprocessing: str | None = None

    @property
    def text(self) -> str:
        """Text of the whole document, pages separated by an empty line."""
        return "\n\n".join(page.text for page in self.pages)


def extract_text(
    path: Path,
    engine: OcrEngine | None = None,
    dpi: int = 300,
    min_chars: int = MIN_NATIVE_CHARS,
    preprocessor: Preprocessor | None = None,
) -> DocumentText:
    """Extract the text of a PDF, with OCR only on pages without a usable text layer.

    Parameters
    ----------
    path : pathlib.Path
        PDF to read.
    engine : OcrEngine or None, default=None
        Engine used for pages routed to OCR. May be ``None`` if every page
        has a text layer.
    dpi : int, default=300
        Resolution of the page images given to the engine.
    min_chars : int, default=MIN_NATIVE_CHARS
        Routing threshold, see :func:`route_page`.
    preprocessor : Preprocessor or None, default=None
        Steps applied to each page image before OCR; ``None`` applies none.
        Native pages are never preprocessed.

    Returns
    -------
    DocumentText
        Text and source of every page.

    Raises
    ------
    FileNotFoundError
        If ``path`` does not exist or is not a file.
    PdfReadError
        If the file is not a PDF, is damaged or empty, or needs a password.
    ValueError
        If a page needs OCR and ``engine`` is ``None``, or if ``dpi`` or
        ``min_chars`` is lower than 1.
    OcrUnavailableError
        If the engine cannot run.
    """
    if dpi < 1:
        raise ValueError(f"dpi must be positive, got {dpi}")
    routed = route_pdf(path, min_chars)
    to_ocr = [page.number for page in routed if page.source is TextSource.OCR]
    if not to_ocr:
        pages = tuple(PageText(number=p.number, source=p.source, text=p.text_layer) for p in routed)
        return DocumentText(pages=pages)
    if engine is None:
        raise ValueError(f"pages {to_ocr} need OCR but no engine was given")
    preprocessor = preprocessor or Preprocessor()
    images = {n: preprocessor(image) for n, image in render_pages(path, dpi, to_ocr).items()}
    pages = tuple(
        PageText(
            number=p.number,
            source=p.source,
            text=engine.recognize(images[p.number]) if p.source is TextSource.OCR else p.text_layer,
        )
        for p in routed
    )
    return DocumentText(
        pages=pages,
        ocr_engine=f"{engine.name} {engine.version}",
        dpi=dpi,
        preprocessing=preprocessor.label,
    )
