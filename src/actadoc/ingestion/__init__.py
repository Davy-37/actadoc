"""PDF ingestion: native/scanned routing, image preprocessing and OCR.

Route the pages of a PDF with :func:`route_pdf`: a page whose text layer has
at least :data:`MIN_NATIVE_CHARS` visible characters is read from it
(``TextSource.NATIVE``); other pages go to OCR (``TextSource.OCR``).
"""

from actadoc.ingestion._pdf import PdfReadError, read_text_layers, route_pdf
from actadoc.ingestion._routing import (
    MIN_NATIVE_CHARS,
    RoutedPage,
    TextSource,
    count_visible_chars,
    route_page,
)

__all__ = [
    "MIN_NATIVE_CHARS",
    "PdfReadError",
    "RoutedPage",
    "TextSource",
    "count_visible_chars",
    "read_text_layers",
    "route_page",
    "route_pdf",
]
