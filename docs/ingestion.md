# PDF ingestion

Status: **implemented**: page routing and native text extraction (#34), text quality metrics (#35), OCR with Tesseract (#36), image preprocessing (#37) and OCR text cache (#57).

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

Line breaks of the text layer are normalized to `\n` (PDFium returns `\r\n`). PDFium also returns U+FFFE for a hyphen that ends a line and joins the two lines; the hyphen is put back, so `Navarro-les-Bains` cut after `les` reads as written (#50). A hyphen added by word division (`docu-ment`) is kept as well, since the text layer does not tell the two apart. Measured on 120 generated documents (seed 11): the text layer had different words from the text in 2 documents before this fix, 0 after.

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

## OCR

### Installation

Tesseract is a system program, with one data file per language:

```bash
sudo apt install tesseract-ocr tesseract-ocr-fra     # Debian/Ubuntu
brew install tesseract tesseract-lang                # macOS (all languages)
tesseract --list-langs                               # must list fra
```

If Tesseract or the `fra` data is missing, creating the engine raises `OcrUnavailableError` with these instructions.

### Usage

```python
from actadoc.ingestion import extract_text, get_engine

engine = get_engine("tesseract", lang="fra")          # psm=3 by default
document = extract_text("contract.scan.pdf", engine)  # pages rendered at 300 dpi
document.text                  # text of all pages, separated by an empty line
document.pages[0].source       # TextSource.OCR
document.ocr_engine            # 'tesseract 5.3.4 (lang=fra, psm=3)'
```

Only pages routed to OCR are rendered and recognized; native pages keep their text layer. `extract_text(path)` without an engine works for PDFs that have a text layer on every page, and raises `ValueError` otherwise.

| Name | Role |
|---|---|
| `OcrEngine` | Abstract engine: `recognize(image)` checks a grayscale `uint8` page and calls `_recognize`; `version` describes the engine and its settings |
| `register_engine(name)`, `get_engine(name, **options)`, `available_engines()` | Registry of engines by name |
| `TesseractEngine(lang="fra", psm=3)` | Tesseract through pytesseract, registered as `"tesseract"` |
| `render_pages(path, dpi=300, pages=None)` | Grayscale images of PDF pages, by page number |
| `extract_text(path, engine=None, dpi=300)` | `DocumentText`: `pages` (`PageText`: number, source, text), `ocr_engine`, `dpi` |

### Adding an engine

```python
from actadoc.ingestion import OcrEngine, register_engine

@register_engine("my-engine")
class MyEngine(OcrEngine):
    @property
    def version(self) -> str:
        return "1.0"

    def _recognize(self, image) -> str:
        ...  # image: 2-D uint8 array, already checked
```

The module must be imported for the engine to be registered (Tesseract is imported by `actadoc.ingestion`). Engines that send pages to an external service must not be used on real documents.

### Preprocessing

Scanned pages can be cleaned before OCR. Native pages are never preprocessed.

```python
from actadoc.ingestion import Preprocessor, extract_text, get_engine

preprocessor = Preprocessor.from_label("deskew+adaptive")
document = extract_text("contract.scan.pdf", get_engine("tesseract"), preprocessor=preprocessor)
document.preprocessing          # 'deskew+adaptive'
```

| Step (label) | Function | What it does | Default |
|---|---|---|---|
| `deskew` | `estimate_skew`, `deskew` | Estimates the rotation by projection profile and rotates the page back | search within ±5° |
| `median` | `median_denoise` | Median filter: removes isolated noisy pixels | 3 × 3 |
| `otsu` | `otsu_binarize` | Black and white with one threshold for the page | |
| `adaptive` | `adaptive_binarize` | Black and white with a threshold per neighbourhood, for uneven lighting | block 51 px, offset 15 |

Steps are frozen Pydantic models (`Deskew`, `MedianDenoise`, `OtsuBinarize`, `AdaptiveBinarize`), so settings can be changed and saved: `Preprocessor(steps=(Deskew(max_angle=3), AdaptiveBinarize(block_size=31)))`. A step appears at most once, and a binarization must be the last step.

`estimate_skew` recovers the rotation applied by the scan simulation within **0.15°** (tested on generated scans of the 3 types at the `heavy` level; on 36 medium and heavy scans the largest error was 0.1°). It takes about 0.1 s per page at 300 dpi.

The configuration recommended for scanned pages is `psm 3` with `median` (corpus 2.0, [ADR 0009](adr/0009-ocr-preprocessing-corpus-2.md)); the protocol that chose it is in [ADR 0006](adr/0006-ocr-preprocessing.md), and the measured gain in [METRICS.md](../METRICS.md).

### Measuring the OCR error

```bash
python scripts/evaluate_ocr.py --n 200 --seed 42 --jobs 10
```

The script generates the documents, renders them, scans each one at the 4 levels with its own seed, reads them back with `extract_text` and prints the CER and WER per document type and level, with the protocol line to copy into `METRICS.md`. Options: `--levels`, `--scan-dpi` (200), `--ocr-dpi` (300), `--engine`, `--lang`, `--psm`, `--jobs`, and `--preprocess` with one or more labels (`none deskew deskew+adaptive`): each scanned page is then read once per variant, and the report compares the variants, with the relative change of the CER against the first one. Worker processes are started with `spawn`, and each runs Tesseract on one thread.

### OCR text cache

OCR takes about 2.5 s per scanned page. Blocks that need the OCR text of the synthetic corpus (classification on degraded text, later extraction) read it from a cache written once per corpus version, seed, scan level and OCR configuration.

```bash
python scripts/cache_ocr.py --n 200 --seed 42 --levels medium heavy --jobs 10
```

The script generates and scans the documents as `evaluate_ocr.py` does, reads them with `extract_text`, and writes one cache per level under `data/ocr/` (ignored by Git). Defaults follow ADR 0009: `psm 3`, `--preprocess median`. A level whose cache already matches the request is skipped; `--force` rewrites it.

```python
from actadoc.ingestion import OcrCacheManifest, Preprocessor, ocr_cache_folder, read_ocr_cache

manifest = OcrCacheManifest(
    corpus_version="2.0", corpus_seed=42, per_type=200, level="heavy",
    scan_dpi=200, ocr_dpi=300, ocr_engine="tesseract 5.3.4 (lang=fra, psm=3)",
    preprocessor=Preprocessor.from_label("median"), documents=600,
)
texts = read_ocr_cache(ocr_cache_folder(Path("data/ocr"), manifest), manifest)
texts["lease-00000"]            # OCR text of that document
```

A cache folder holds `texts.jsonl` (one `{"doc_id", "text"}` object per line) and `manifest.json`:

| Field | Meaning |
|---|---|
| `corpus_version`, `corpus_seed`, `per_type` | Which generated documents were scanned |
| `level`, `scan_dpi` | How they were scanned |
| `ocr_engine`, `ocr_dpi` | Engine name and version (with language and segmentation mode), image resolution |
| `preprocessor` | Preprocessing steps with their settings |
| `documents` | Number of texts, checked when reading |

`read_ocr_cache` raises `OcrCacheError` if the folder has no manifest, if any field differs from the request (the message names the fields), or if the number of texts differs from the manifest.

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

Recorded in [ADR 0003](adr/0003-page-routing.md) (routing), [ADR 0004](adr/0004-text-error-rates.md) (error rates), [ADR 0005](adr/0005-ocr-engines.md) (OCR engines) and [ADR 0006](adr/0006-ocr-preprocessing.md) (preprocessing).

- **A cache is read only if it was produced as requested.** The manifest is compared field by field with the request, preprocessing settings included: the label `median` alone would accept a cache made with another kernel size. The texts are written first and the manifest last, each through a temporary file renamed at the end, so an interrupted run leaves a folder without manifest, which is refused. The cache module does not import `actadoc.generation`: the manifest describes the corpus with plain values, and the script links generation and OCR.
- **One cache per level.** Classification uses `medium` and `heavy` only; a level can be added later without recomputing the others.
- **Pure core, input/output at the edge.** `_routing.py` holds the decision (`route_page`) and the `RoutedPage` model, with no file access; `_pdf.py` reads the file with pypdfium2 and calls it. The rule is tested without any PDF.
- **Library exceptions do not leak.** `pypdfium2.PdfiumError` is converted to `PdfReadError`, so callers do not depend on the PDF library.
- **rapidfuzz** (MIT, compiled) computes edit scripts: about 10 ms for a page of 1,100 characters, against 0.27 s for a pure Python implementation, which the tests keep as a reference to check it.
- **pypdfium2** reads the text layer. It is already used to rasterize pages in the generation block, and its licence (BSD/Apache) is compatible with MIT; PyMuPDF is AGPL.

## Planned

- docTR as a second engine, compared with Tesseract.
