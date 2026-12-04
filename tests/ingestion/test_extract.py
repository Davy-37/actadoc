"""Text of a whole PDF, with a fake OCR engine (no OCR binary needed)."""

import numpy as np
import pytest
from pydantic import ValidationError
from pypdf import PdfWriter

from actadoc.generation import DocumentType, generate_documents, render_pdf, scan_pdf
from actadoc.ingestion import DocumentText, OcrEngine, PageText, TextSource, extract_text
from actadoc.ingestion._preprocessor import Preprocessor


class RecordingEngine(OcrEngine):
    """Return a fixed text and remember the images it received."""

    name = "recording"

    def __init__(self):
        self.shapes = []
        self.images = []

    @property
    def version(self):
        return "0.1"

    def _recognize(self, image):
        self.shapes.append(image.shape)
        self.images.append(image)
        return "texte reconnu"


@pytest.fixture(scope="module")
def lease():
    return generate_documents(DocumentType.LEASE, n=1, seed=42)[0]


@pytest.fixture(scope="module")
def native(lease, tmp_path_factory):
    return render_pdf(lease, tmp_path_factory.mktemp("native") / "lease-00000.pdf")


@pytest.fixture(scope="module")
def mixed(native, tmp_path_factory):
    folder = tmp_path_factory.mktemp("mixed")
    scanned = folder / "lease-00000.scan.pdf"
    scan_pdf(native, scanned, doc_id="lease-00000", level="light", seed=1, dpi=72)
    writer = PdfWriter()
    for source in (native, scanned):
        writer.append(source)
    writer.write(folder / "mixed.pdf")
    return folder / "mixed.pdf"


def test_native_pdf_needs_no_engine(lease, native):
    document = extract_text(native)
    assert [p.source for p in document.pages] == [TextSource.NATIVE]
    assert document.text.split() == lease.text.split()
    assert (document.ocr_engine, document.dpi, document.preprocessing) == (None, None, None)


def test_only_scanned_pages_go_to_the_engine(native, mixed):
    engine = RecordingEngine()
    document = extract_text(mixed, engine, dpi=40)
    assert [p.source for p in document.pages] == [TextSource.NATIVE, TextSource.OCR]
    assert document.pages[0].text == extract_text(native).pages[0].text
    assert document.pages[1].text == "texte reconnu"
    assert len(engine.shapes) == 1
    height, width = engine.shapes[0]
    assert (width, height) == pytest.approx((8.27 * 40, 11.69 * 40), abs=2)
    assert (document.ocr_engine, document.dpi) == ("recording 0.1", 40)
    assert document.preprocessing == "none"


def test_scanned_page_without_engine_is_rejected(mixed):
    with pytest.raises(ValueError, match=r"pages \[2\] need OCR but no engine was given"):
        extract_text(mixed)


def test_invalid_resolution_is_rejected_even_without_ocr(native):
    with pytest.raises(ValueError, match="dpi"):
        extract_text(native, dpi=0)


def test_document_text_joins_pages_with_an_empty_line():
    pages = (
        PageText(number=1, source=TextSource.NATIVE, text="un"),
        PageText(number=2, source=TextSource.OCR, text="deux"),
    )
    assert DocumentText(pages=pages).text == "un\n\ndeux"


def test_page_text_is_immutable():
    page = PageText(number=1, source=TextSource.NATIVE, text="un")
    with pytest.raises(ValidationError):
        page.text = "deux"


def test_preprocessing_is_applied_to_ocr_pages_only(mixed):
    engine = RecordingEngine()
    document = extract_text(mixed, engine, dpi=40, preprocessor=Preprocessor.from_label("otsu"))
    [image] = engine.images  # the native page was not rendered nor preprocessed
    assert set(np.unique(image)) <= {0, 255}
    assert document.preprocessing == "otsu"
