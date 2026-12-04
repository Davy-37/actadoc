"""Reading text layers and routing the pages of a PDF file."""

import numpy as np
import pypdfium2 as pdfium
import pytest
from pypdf import PdfWriter

from actadoc.generation import (
    DocumentBuilder,
    DocumentType,
    generate_documents,
    render_pdf,
    scan_pdf,
)
from actadoc.ingestion import PdfReadError, TextSource, read_text_layers, render_pages, route_pdf


@pytest.fixture(scope="module")
def lease():
    return generate_documents(DocumentType.LEASE, n=1, seed=42)[0]


@pytest.fixture(scope="module")
def native(lease, tmp_path_factory):
    return render_pdf(lease, tmp_path_factory.mktemp("native") / "lease-00000.pdf")


@pytest.fixture(scope="module")
def scanned(native, tmp_path_factory):
    out = tmp_path_factory.mktemp("scanned") / "lease-00000.scan.pdf"
    scan_pdf(native, out, doc_id="lease-00000", level="light", seed=1, dpi=72)
    return out


def write_pdf(path, *sources, password=None, owner_password=None):
    """Write a PDF made of the pages of ``sources``, optionally encrypted."""
    writer = PdfWriter()
    for source in sources:
        writer.append(source)
    if password is not None or owner_password is not None:
        writer.encrypt(user_password=password or "", owner_password=owner_password)
    writer.write(path)
    return path


def test_native_text_layer_has_the_generated_words(lease, native):
    layers = read_text_layers(native)
    assert len(layers) == 1
    assert layers[0].split() == lease.text.split()


def test_hyphens_at_line_ends_are_restored(tmp_path):
    # Regression test for #50: pdfium returns U+FFFE for a hyphen that ends a
    # line. Words of growing length move the hyphenated name across line ends.
    lines = [f"Le logement est situé {'a' * k} à Navarro-les-Bains." for k in range(40, 70)]
    text = "TITRE\n" + "\n".join(lines) + "\n"
    doc = (
        DocumentBuilder()
        .text(text)
        .build(doc_id="lease-00000", doc_type=DocumentType.LEASE, seed=0)
    )
    path = render_pdf(doc, tmp_path / "hyphens.pdf")

    pdf = pdfium.PdfDocument(path)
    raw = "".join(page.get_textpage().get_text_range() for page in pdf)
    pdf.close()
    assert "\ufffe" in raw  # the layout does cut the name at a hyphen
    layers = read_text_layers(path)
    assert "\ufffe" not in "".join(layers)
    assert " ".join(layers).split() == text.split()


def test_line_breaks_are_normalized(native):
    assert "\r" not in read_text_layers(native)[0]


def test_scanned_page_has_no_text_layer(scanned):
    assert read_text_layers(scanned) == [""]


def test_native_pdf_is_routed_to_its_text_layer(native):
    [page] = route_pdf(native)
    assert (page.number, page.source) == (1, TextSource.NATIVE)
    assert page.text_layer == read_text_layers(native)[0]


def test_scanned_pdf_is_routed_to_ocr(scanned):
    [page] = route_pdf(scanned)
    assert (page.number, page.source, page.text_layer) == (1, TextSource.OCR, "")


def test_mixed_pdf_is_routed_page_by_page(native, scanned, tmp_path):
    mixed = write_pdf(tmp_path / "mixed.pdf", native, scanned, native)
    pages = route_pdf(mixed)
    assert [p.number for p in pages] == [1, 2, 3]
    assert [p.source for p in pages] == [TextSource.NATIVE, TextSource.OCR, TextSource.NATIVE]


def test_threshold_is_passed_to_the_routing_rule(native):
    [page] = route_pdf(native, min_chars=100_000)
    assert page.source is TextSource.OCR


def test_invalid_threshold_is_rejected(native):
    with pytest.raises(ValueError, match="min_chars"):
        route_pdf(native, min_chars=0)


def test_pdf_with_owner_password_only_is_readable(native, tmp_path):
    protected = write_pdf(tmp_path / "owner.pdf", native, owner_password="owner")
    assert route_pdf(protected)[0].source is TextSource.NATIVE


def test_missing_file_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        route_pdf(tmp_path / "missing.pdf")


def test_directory_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        route_pdf(tmp_path)


def test_file_that_is_not_a_pdf_is_rejected(tmp_path):
    path = tmp_path / "notes.pdf"
    path.write_text("not a PDF", encoding="utf-8")
    with pytest.raises(PdfReadError, match="cannot read"):
        route_pdf(path)


def test_pdf_without_pages_is_rejected(tmp_path):
    with pytest.raises(PdfReadError):
        route_pdf(write_pdf(tmp_path / "empty.pdf"))


def test_pdf_with_user_password_is_rejected(native, tmp_path):
    with pytest.raises(PdfReadError, match="password"):
        route_pdf(write_pdf(tmp_path / "locked.pdf", native, password="secret"))


def test_read_error_is_a_value_error():
    assert issubclass(PdfReadError, ValueError)


def test_pages_are_rendered_in_grayscale_at_the_requested_resolution(native):
    images = render_pages(native, dpi=50)
    assert list(images) == [1]
    image = images[1]
    assert image.dtype == np.uint8 and image.ndim == 2
    height, width = image.shape
    assert (width, height) == pytest.approx((8.27 * 50, 11.69 * 50), abs=2)  # A4 in inches
    assert image.min() < 128 < image.max()  # dark text on a light page


def test_only_requested_pages_are_rendered_in_order(native, scanned, tmp_path):
    mixed = write_pdf(tmp_path / "mixed.pdf", native, scanned, native)
    assert list(render_pages(mixed, dpi=20, pages=[3, 2, 3])) == [2, 3]
    assert render_pages(mixed, dpi=20, pages=[]) == {}


@pytest.mark.parametrize("number", [0, 2])
def test_page_out_of_range_is_rejected(native, number):
    with pytest.raises(ValueError, match="out of range 1..1"):
        render_pages(native, dpi=20, pages=[number])


def test_invalid_resolution_is_rejected(native):
    with pytest.raises(ValueError, match="dpi"):
        render_pages(native, dpi=0)


def test_rendering_a_missing_file_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        render_pages(tmp_path / "missing.pdf")
