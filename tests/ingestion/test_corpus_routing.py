"""Routing of generated native and scanned PDFs, for every document type and scan level."""

import pytest

from actadoc.generation import DocumentType, ScanLevel, generate_documents, render_pdf, scan_pdf
from actadoc.ingestion._pdf import route_pdf
from actadoc.ingestion._routing import TextSource


@pytest.fixture(scope="module", params=list(DocumentType), ids=str)
def rendered(request, tmp_path_factory):
    doc = generate_documents(request.param, n=1, seed=7)[0]
    doc_id = doc.ground_truth.doc_id
    return doc, render_pdf(doc, tmp_path_factory.mktemp(doc_id) / f"{doc_id}.pdf")


def test_native_pdf_pages_are_native_with_the_generated_words(rendered):
    doc, path = rendered
    pages = route_pdf(path)
    assert {page.source for page in pages} == {TextSource.NATIVE}
    assert " ".join(page.text_layer for page in pages).split() == doc.text.split()


@pytest.mark.parametrize("level", list(ScanLevel), ids=str)
def test_scanned_pdf_pages_go_to_ocr(rendered, level, tmp_path):
    doc, path = rendered
    doc_id = doc.ground_truth.doc_id
    out = tmp_path / f"{doc_id}.scan.pdf"
    record = scan_pdf(path, out, doc_id=doc_id, level=level, seed=3, dpi=72)
    pages = route_pdf(out)
    assert len(pages) == len(record.pages)
    assert {page.source for page in pages} == {TextSource.OCR}
