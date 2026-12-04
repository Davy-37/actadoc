"""PDF ingestion: native/scanned routing, image preprocessing and OCR.

Route the pages of a PDF with :func:`route_pdf`: a page whose text layer has
at least :data:`MIN_NATIVE_CHARS` visible characters is read from it
(``TextSource.NATIVE``); other pages go to OCR (``TextSource.OCR``).

Measure text quality with :func:`cer` and :func:`wer`, after normalization by
a :class:`TextNormalizer`; add :class:`ErrorCounts` of several pages to get
the error rate of a corpus.
"""

from actadoc.ingestion._errors import (
    DEFAULT_NORMALIZER,
    ErrorCounts,
    cer,
    char_errors,
    wer,
    word_errors,
)
from actadoc.ingestion._normalize import TextNormalizer
from actadoc.ingestion._pdf import PdfReadError, read_text_layers, route_pdf
from actadoc.ingestion._routing import (
    MIN_NATIVE_CHARS,
    RoutedPage,
    TextSource,
    count_visible_chars,
    route_page,
)

__all__ = [
    "DEFAULT_NORMALIZER",
    "MIN_NATIVE_CHARS",
    "ErrorCounts",
    "PdfReadError",
    "RoutedPage",
    "TextNormalizer",
    "TextSource",
    "cer",
    "char_errors",
    "count_visible_chars",
    "read_text_layers",
    "route_page",
    "route_pdf",
    "wer",
    "word_errors",
]
