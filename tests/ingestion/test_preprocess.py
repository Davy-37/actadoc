"""Preprocessing of scanned pages: pure functions on grayscale pages."""

import numpy as np
import pytest

from actadoc.generation import DocumentType, generate_documents, render_pdf, scan_pdf
from actadoc.generation._degradation import rotate
from actadoc.ingestion._pdf import render_pages
from actadoc.ingestion._preprocess import (
    adaptive_binarize,
    deskew,
    estimate_skew,
    median_denoise,
    otsu_binarize,
)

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


def lit_page():
    """Page with dark strokes and a lighting gradient: the right half is much darker."""
    page = np.full((120, 200), 230, dtype=np.uint8)
    page[:, 100:] = 120  # darker paper on the right
    for top in range(10, 110, 20):  # text-like strokes on both halves
        page[top : top + 4, 10:90] = 40
        page[top : top + 4, 110:190] = 20
    return page


def test_median_filter_removes_isolated_pixels():
    page = np.full((20, 20), 255, dtype=np.uint8)
    page[10, 10] = 0  # one noisy pixel
    page[2:6, 2:18] = 0  # a stroke, wider than the kernel
    filtered = median_denoise(page)
    assert filtered[10, 10] == 255
    assert (filtered[3:5, 4:16] == 0).all()
    assert filtered.shape == page.shape and filtered.dtype == np.uint8


@pytest.mark.parametrize("binarize", [otsu_binarize, adaptive_binarize])
def test_binarized_page_is_black_and_white(page, binarize):
    binary = binarize(page)
    assert binary.shape == page.shape and binary.dtype == np.uint8
    assert set(np.unique(binary)) <= {0, 255}


def test_adaptive_threshold_keeps_dark_paper_white_and_otsu_does_not():
    page = lit_page()
    dark_paper = (slice(0, 8), slice(100, 200))  # right half, above the first stroke
    assert (otsu_binarize(page)[dark_paper] == 0).all()  # one threshold: dark paper becomes ink
    adaptive = adaptive_binarize(page, block_size=15, offset=10)
    assert (adaptive[dark_paper][:, 10:-10] == 255).all()
    assert (adaptive[12, 120:180] == 0).all()  # strokes on dark paper are kept


@pytest.mark.parametrize("kernel", [1, 2, 4])
def test_median_kernel_must_be_odd_and_at_least_three(kernel):
    with pytest.raises(ValueError, match="kernel"):
        median_denoise(lit_page(), kernel=kernel)


@pytest.mark.parametrize("block_size", [1, 2, 50])
def test_block_size_must_be_odd_and_at_least_three(block_size):
    with pytest.raises(ValueError, match="block_size"):
        adaptive_binarize(lit_page(), block_size=block_size)


@pytest.mark.parametrize("step", [median_denoise, otsu_binarize, adaptive_binarize])
def test_steps_reject_invalid_images(step):
    with pytest.raises(ValueError, match="2-D numpy array"):
        step(np.zeros((4, 3), dtype=np.float32))
