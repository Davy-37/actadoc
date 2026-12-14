"""PDF ingestion: native/scanned routing, image preprocessing and OCR.

Route the pages of a PDF with :func:`route_pdf`: a page whose text layer has
at least :data:`MIN_NATIVE_CHARS` visible characters is read from it
(``TextSource.NATIVE``); other pages go to OCR (``TextSource.OCR``).

Measure text quality with :func:`cer` and :func:`wer`, after normalization by
a :class:`TextNormalizer`; add :class:`ErrorCounts` of several pages to get
the error rate of a corpus.

Extract the text of a PDF with :func:`extract_text`: native pages are read
from their text layer, other pages are rendered and passed to an
:class:`OcrEngine` created by name with :func:`get_engine`
(``"tesseract"``: :class:`TesseractEngine`). Pass a :class:`Preprocessor`
(e.g. ``Preprocessor.from_label("deskew+adaptive")``) to clean scanned pages
before OCR.

Store the OCR text of a scanned corpus once with :func:`write_ocr_cache`,
with an :class:`OcrCacheManifest` of how it was produced;
:func:`read_ocr_cache` refuses a cache whose manifest differs from the
request; :func:`ocr_cache_folder` gives its standard folder.
"""

# Importing the engine modules registers them.
from actadoc.ingestion import _tesseract  # noqa: F401
from actadoc.ingestion._cache import (
    OcrCacheError,
    OcrCacheManifest,
    ocr_cache_folder,
    read_ocr_cache,
    write_ocr_cache,
)
from actadoc.ingestion._errors import (
    DEFAULT_NORMALIZER,
    ErrorCounts,
    cer,
    char_errors,
    wer,
    word_errors,
)
from actadoc.ingestion._extract import DocumentText, PageText, extract_text
from actadoc.ingestion._normalize import TextNormalizer
from actadoc.ingestion._ocr import (
    OcrEngine,
    OcrUnavailableError,
    available_engines,
    get_engine,
    register_engine,
)
from actadoc.ingestion._pdf import PdfReadError, read_text_layers, render_pages, route_pdf
from actadoc.ingestion._preprocess import (
    adaptive_binarize,
    deskew,
    estimate_skew,
    median_denoise,
    otsu_binarize,
)
from actadoc.ingestion._preprocessor import (
    STEPS,
    AdaptiveBinarize,
    Deskew,
    MedianDenoise,
    OtsuBinarize,
    Preprocessor,
    Step,
)
from actadoc.ingestion._routing import (
    MIN_NATIVE_CHARS,
    RoutedPage,
    TextSource,
    count_visible_chars,
    route_page,
)
from actadoc.ingestion._tesseract import TesseractEngine

__all__ = [
    "DEFAULT_NORMALIZER",
    "MIN_NATIVE_CHARS",
    "STEPS",
    "AdaptiveBinarize",
    "Deskew",
    "DocumentText",
    "ErrorCounts",
    "MedianDenoise",
    "OcrCacheError",
    "OcrCacheManifest",
    "OcrEngine",
    "OcrUnavailableError",
    "OtsuBinarize",
    "PageText",
    "PdfReadError",
    "Preprocessor",
    "RoutedPage",
    "Step",
    "TesseractEngine",
    "TextNormalizer",
    "TextSource",
    "adaptive_binarize",
    "available_engines",
    "cer",
    "char_errors",
    "count_visible_chars",
    "deskew",
    "estimate_skew",
    "extract_text",
    "get_engine",
    "median_denoise",
    "ocr_cache_folder",
    "otsu_binarize",
    "read_ocr_cache",
    "read_text_layers",
    "register_engine",
    "render_pages",
    "route_page",
    "route_pdf",
    "wer",
    "word_errors",
    "write_ocr_cache",
]
