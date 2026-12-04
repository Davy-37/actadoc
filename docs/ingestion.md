# PDF ingestion

Status: **in progress**. Page routing, native text extraction (#34) and text quality metrics (#35) are implemented. OCR (#36) and image preprocessing (#37) are planned.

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

## Text quality metrics

The OCR and the preprocessing are judged by comparing their output with the generated text of the document.

```python
from actadoc.ingestion import TextNormalizer, cer, char_errors, wer

cer("Loyer : 850 €", "Loyer : 850 C")   # 1 error / 13 characters = 0.077
wer("Loyer : 850 €", "Loyer : 850 C")   # 1 error / 4 words = 0.25

# corpus rate: add the counts, then divide once
total = sum(char_errors(reference, ocr) for reference, ocr in pages)
total.rate
```

| Function | Returns |
|---|---|
| `char_errors(reference, hypothesis)` | `ErrorCounts`: character substitutions, deletions, insertions, reference length |
| `word_errors(reference, hypothesis)` | `ErrorCounts` on whitespace-separated words |
| `cer(reference, hypothesis)` | `char_errors(...).rate` |
| `wer(reference, hypothesis)` | `word_errors(...).rate` |

Definitions (ADR 0004):

- **Rate** = (substitutions + deletions + insertions) / reference length, from a minimal edit script (Levenshtein distance). `0.0` means identical texts; the rate can exceed `1.0` when the hypothesis adds many characters.
- **Normalization** is applied to both texts first. By default (`DEFAULT_NORMALIZER`) it only applies Unicode NFC and turns every run of whitespace, line breaks included, into one space: layout differences are not errors. Case, accents and punctuation count. `TextNormalizer(lowercase=True, remove_accents=True, remove_punctuation=True)` removes them; any result reported with options says which ones.
- **Words** are whitespace-separated tokens, so `signé.` and `signé` are different words unless punctuation is removed.
- **Corpus rate** is the sum of the errors divided by the sum of the reference lengths (add `ErrorCounts` with `+` or `sum`), not the mean of page rates: a 180-word page weighs twice as much as a 90-word one.
- **Empty reference**: the counts are valid (only insertions), but `rate` raises `ValueError`, since the rate is undefined.

## Design

Recorded in [ADR 0003](adr/0003-page-routing.md) (routing) and [ADR 0004](adr/0004-text-error-rates.md) (error rates).

- **Pure core, input/output at the edge.** `_routing.py` holds the decision (`route_page`) and the `RoutedPage` model, with no file access; `_pdf.py` reads the file with pypdfium2 and calls it. The rule is tested without any PDF.
- **Library exceptions do not leak.** `pypdfium2.PdfiumError` is converted to `PdfReadError`, so callers do not depend on the PDF library.
- **rapidfuzz** (MIT, compiled) computes edit scripts: about 10 ms for a page of 1,100 characters, against 0.27 s for a pure Python implementation, which the tests keep as a reference to check it.
- **pypdfium2** reads the text layer. It is already used to rasterize pages in the generation block, and its licence (BSD/Apache) is compatible with MIT; PyMuPDF is AGPL.

## Planned

- `OcrEngine` interface, Tesseract engine and baseline error per scan level (#36).
- OpenCV preprocessing (deskew, denoise, binarization) and its measured gain (#37).
