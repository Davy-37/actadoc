# PDF ingestion

Status: **in progress**. Page routing and native text extraction are implemented (#34). Text quality metrics (#35), OCR (#36) and image preprocessing (#37) are planned.

## Purpose

Turn every page of a PDF into text for the next blocks (classification, extraction, retrieval). A page that already has a text layer is read from it; a scanned page goes to OCR. Reading the text layer is faster than OCR and gives the exact characters, so OCR is used only where it is needed.

## Usage

```bash
pip install -e ".[ingestion]"
```

```python
# after: python scripts/generate_corpus.py --type lease --n 1 --seed 42 --pdf
from actadoc.ingestion import TextSource, route_pdf

pages = route_pdf("data/synthetic/lease/lease-00000.pdf")
for page in pages:
    print(page.number, page.source, len(page.text_layer))
# 1 native 1046   (the length depends on the fonts of the machine)

ocr_pages = [page.number for page in pages if page.source is TextSource.OCR]
```

| Function | Returns |
|---|---|
| `read_text_layers(path)` | One text per page, from the PDF text layer, without OCR (`""` for a scanned page) |
| `route_page(text_layer, min_chars=25)` | `TextSource.NATIVE` or `TextSource.OCR` for one page |
| `route_pdf(path, min_chars=25)` | One `RoutedPage` (`number`, `source`, `text_layer`) per page |
| `count_visible_chars(text)` | Number of non-whitespace characters |

Line breaks of the text layer are normalized to `\n` (PDFium returns `\r\n`).

## Routing rule

A page is **native** if its text layer has at least `MIN_NATIVE_CHARS = 25` visible (non-whitespace) characters, otherwise it goes to **OCR**. The decision is taken page by page, so a PDF that mixes typed and scanned pages is handled.

The threshold comes from the generated corpus: native pages hold 510 to 872 visible characters, scanned pages none. 25 leaves room for a page number, a date or a short footer added to a scan, which must not make the page count as native. It will be checked on the real corpus (#6).

Checked by the tests on generated documents of the 3 types: every page of a native PDF is routed `native` and its text layer has exactly the words of the generated text; every page of a scanned PDF, at the 4 scan levels, is routed `ocr`.

## Errors

| Input | Exception |
|---|---|
| Path that does not exist, or a directory | `FileNotFoundError` |
| File that is not a PDF, damaged PDF, PDF without pages | `PdfReadError` |
| PDF that needs a password to be opened | `PdfReadError` |
| `min_chars` lower than 1 | `ValueError` |

`PdfReadError` is a subclass of `ValueError`. A PDF protected by an owner password only (printing or copying restricted) opens without a password and is read normally.

## Design

Recorded in [ADR 0003](adr/0003-page-routing.md).

- **Pure core, input/output at the edge.** `_routing.py` holds the decision (`route_page`) and the `RoutedPage` model, with no file access; `_pdf.py` reads the file with pypdfium2 and calls it. The rule is tested without any PDF.
- **Library exceptions do not leak.** `pypdfium2.PdfiumError` is converted to `PdfReadError`, so callers do not depend on the PDF library.
- **pypdfium2** reads the text layer. It is already used to rasterize pages in the generation block, and its licence (BSD/Apache) is compatible with MIT; PyMuPDF is AGPL.

## Planned

- CER and WER between a reference text and an OCR output (#35).
- `OcrEngine` interface, Tesseract engine and baseline error per scan level (#36).
- OpenCV preprocessing (deskew, denoise, binarization) and its measured gain (#37).
