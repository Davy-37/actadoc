"""Preprocessing of scanned pages: pure functions on grayscale pages."""

import numpy as np
import pytest

from actadoc.generation import DocumentType, generate_documents, render_pdf, scan_pdf
from actadoc.generation._degradation import rotate
from actadoc.ingestion._pdf import render_pages
from actadoc.ingestion._preprocess import deskew, estimate_skew

TOLERANCE = 0.15  # degrees, documented in docs/ingestion.md


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    doc = generate_documents(DocumentType.LEASE, n=1, seed=42)[0]
    return render_pdf(doc, tmp_path_factory.mktemp("rendered") / "lease-00000.pdf")


@pytest.fixture(scope="module")
def page(rendered):
    return render_pages(rendered, dpi=150)[1]


@pytest.mark.parametrize("angle", [-3.0, -1.37, 0.0, 0.4, 2.5])
def test_known_rotation_is_recovered(page, angle):
    assert estimate_skew(rotate(page, angle)) == pytest.approx(angle, abs=TOLERANCE)


@pytest.mark.parametrize("doc_type", list(DocumentType), ids=str)
def test_rotation_of_heavy_scans_is_recovered(doc_type, tmp_path):
    doc = generate_documents(doc_type, n=1, seed=3)[0]
    pdf = render_pdf(doc, tmp_path / "doc.pdf")
    record = scan_pdf(pdf, tmp_path / "doc.scan.pdf", "doc", "heavy", doc.ground_truth.seed, 150)
    [applied] = [op.angle for op in record.pages[0] if op.name == "rotate"]
    scanned = render_pages(tmp_path / "doc.scan.pdf", dpi=150)[1]
    assert estimate_skew(scanned) == pytest.approx(applied, abs=TOLERANCE)


def test_deskewed_page_is_straight(page):
    straightened = deskew(rotate(page, 2.0))
    assert straightened.shape == page.shape and straightened.dtype == np.uint8
    assert estimate_skew(straightened) == pytest.approx(0.0, abs=TOLERANCE)


def test_search_is_limited_to_max_angle(page):
    assert abs(estimate_skew(rotate(page, 8.0), max_angle=5.0)) <= 5.0


def test_blank_page_has_no_skew_and_is_returned_unchanged():
    blank = np.full((50, 40), 255, dtype=np.uint8)
    assert estimate_skew(blank) == 0.0
    result = deskew(blank)
    assert np.array_equal(result, blank) and result is not blank


@pytest.mark.parametrize(
    "image",
    [
        np.zeros((4, 3), dtype=np.float32),
        np.zeros((4, 3, 3), dtype=np.uint8),
        np.zeros((0, 3), np.uint8),
    ],
)
def test_invalid_images_are_rejected(image):
    with pytest.raises(ValueError, match="image"):
        estimate_skew(image)


@pytest.mark.parametrize("max_angle", [0.0, -1.0])
def test_max_angle_must_be_positive(page, max_angle):
    with pytest.raises(ValueError, match="max_angle"):
        deskew(page, max_angle=max_angle)
