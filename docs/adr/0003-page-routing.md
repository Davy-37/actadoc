# ADR 0003 — Routing PDF pages between the text layer and OCR

- Status: Accepted
- Date: 2026-12-04
- Issue: #34 (sub-issue of #3)

## Context

A real-estate file mixes PDFs produced by software (with a text layer) and scanned PDFs (images only). Some PDFs mix both: a typed contract with a scanned signed page or annex. The ingestion block must give the text of every page to the next blocks, with four constraints:

1. **Use OCR only when needed.** OCR is slow and adds character errors; a text layer gives the exact characters.
2. **Testable.** The decision must be checked against a known answer: the generated corpus has native PDFs (`<doc_id>.pdf`) and scanned PDFs (`<doc_id>.scan.pdf`) of the same documents.
3. **Independent of the PDF library.** Callers should not catch exceptions of a third-party library.
4. **Licences.** The project is MIT.

## Decision

1. **Decide page by page**, not per file.
2. **Count the visible characters of the text layer.** A page is native if its text layer has at least `MIN_NATIVE_CHARS = 25` non-whitespace characters, otherwise it goes to OCR. The threshold is a parameter (`min_chars`). On the generated corpus, native pages hold 510 to 872 visible characters and scanned pages none.
3. **Pure rule, file access at the edge.** `route_page(text_layer, min_chars)` in `_routing.py` takes a string and returns a `TextSource`; `route_pdf(path)` in `_pdf.py` reads the PDF and applies it. Each page gives a frozen Pydantic `RoutedPage` (`number`, `source`, `text_layer`).
4. **pypdfium2** reads the text layer, as it already rasterizes pages in the generation block. Its `PdfiumError` is converted to the project's `PdfReadError` (a `ValueError`).

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Decide once per file | Simpler, but a mixed PDF would lose either its scanned pages (no text) or the exact text of its typed pages (OCR errors) |
| Look at the page content (share of the page covered by images, presence of fonts) | Handles more cases, but needs the page objects and a second threshold; the generated corpus does not contain the cases it would solve. Can be added later if the real corpus (#6) shows misrouted pages |
| Check the quality of the text layer (dictionary words, replacement characters `�`) | Would catch broken text layers (bad font encodings), but needs a French word list and a quality threshold; not needed on the generated corpus. Recorded as a limit |
| Always run OCR | One code path, but slower and less accurate on native pages, which are the majority of files produced by software |
| pdfplumber (pdfminer.six) | MIT and gives word positions, but a second PDF library next to pypdfium2, and slower |
| PyMuPDF | Fast and complete, but AGPL |

## Consequences

- A mixed PDF is handled: each page has its own source.
- The rule is tested without any PDF file; file reading is tested on generated PDFs of the 3 types and the 4 scan levels.
- A scan that already has an OCR text layer (a "searchable" PDF) is routed `native`: its existing OCR text is used as is, with its errors. ACTADOC does not redo the OCR of such pages.
- A text layer with broken encoding (characters that do not match the visible glyphs) is routed `native` and gives wrong text.
- The threshold of 25 was chosen on synthetic data only; it must be checked on the real corpus (#6). See [LIMITATIONS.md](../../LIMITATIONS.md).
