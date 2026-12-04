"""Tesseract engine.

Tests that call the binary are skipped when Tesseract is not installed,
unless ``ACTADOC_REQUIRE_TESSERACT=1`` is set (as in CI): then they run and fail.
"""

import os
import shutil

import numpy as np
import pytesseract
import pytest

from actadoc.generation import DocumentType, generate_documents, render_pdf
from actadoc.ingestion import (
    OcrUnavailableError,
    TesseractEngine,
    available_engines,
    cer,
    get_engine,
    render_pages,
)

needs_tesseract = pytest.mark.skipif(
    shutil.which("tesseract") is None and not os.environ.get("ACTADOC_REQUIRE_TESSERACT"),
    reason="Tesseract is not installed",
)

BLANK_PAGE = np.full((10, 10), 255, dtype=np.uint8)


def test_tesseract_is_registered():
    assert "tesseract" in available_engines()


@pytest.mark.parametrize("psm", [-1, 14])
def test_invalid_segmentation_mode_is_rejected(psm):
    with pytest.raises(ValueError, match="psm"):
        TesseractEngine(psm=psm)


def test_missing_binary_is_reported(monkeypatch):
    monkeypatch.setattr(pytesseract.pytesseract, "tesseract_cmd", "missing-tesseract-binary")
    with pytest.raises(OcrUnavailableError, match="Tesseract was not found; install"):
        TesseractEngine()


@needs_tesseract
def test_missing_language_is_reported():
    with pytest.raises(OcrUnavailableError, match="language data missing: xyz"):
        TesseractEngine(lang="fra+xyz")


@needs_tesseract
def test_engine_is_created_by_name_and_reports_its_settings():
    engine = get_engine("tesseract", lang="fra", psm=6)
    assert isinstance(engine, TesseractEngine)
    assert engine.version.endswith("(lang=fra, psm=6)")
    assert engine.version[0].isdigit()


@needs_tesseract
def test_rendered_page_is_read_almost_exactly(tmp_path):
    doc = generate_documents(DocumentType.LEASE, n=1, seed=42)[0]
    image = render_pages(render_pdf(doc, tmp_path / "lease.pdf"), dpi=200)[1]
    text = get_engine("tesseract").recognize(image)
    assert cer(doc.text, text) < 0.02


@needs_tesseract
def test_failure_on_a_page_is_reported(monkeypatch):
    engine = TesseractEngine()

    def fail(*args, **kwargs):
        raise pytesseract.TesseractError(1, "broken page")

    monkeypatch.setattr(pytesseract, "image_to_string", fail)
    with pytest.raises(OcrUnavailableError, match="Tesseract failed"):
        engine.recognize(BLANK_PAGE)
