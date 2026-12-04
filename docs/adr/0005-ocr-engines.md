# ADR 0005 — OCR engines behind an interface, Tesseract first

- Status: Accepted
- Date: 2026-12-04
- Issue: #36 (sub-issue of #3)

## Context

Pages routed to OCR (ADR 0003) must be turned into text. Several engines are candidates: Tesseract (classic, CPU, Apache 2.0), docTR (deep learning, PyTorch), cloud APIs. The project needs to:

1. **Compare engines** on the same pages with the same metric (ADR 0004), and possibly change the default engine later.
2. **Keep the pipeline independent of an engine library**: the extraction, the evaluation script and later the API should not change when an engine is added.
3. **Fail early and clearly** when an engine is not installed (Tesseract is a system binary, not a Python package).
4. **Report what was measured**: every number in `METRICS.md` names the engine, its version and its settings.
5. **Run the same OCR in CI on Ubuntu and macOS.**
6. **Keep real documents local** (GDPR, project rules): no engine that sends pages to an external service is used on real documents.

## Decision

1. **Interface (Strategy).** `OcrEngine` is an abstract class. Its public `recognize(image)` checks the image (2-D `uint8`, not empty) and calls `_recognize`, the only method an engine implements (Template Method), with a `version` property.
2. **Registry.** Engines register by name with `@register_engine("tesseract")`; `get_engine(name, **options)` creates one. The evaluation script takes `--engine` and needs no change for a new engine.
3. **Tesseract first, through an adapter.** `TesseractEngine` wraps pytesseract. It checks the binary and the language data when created, and converts pytesseract errors to `OcrUnavailableError` with installation instructions. `version` returns the Tesseract version, language and page segmentation mode, e.g. `5.3.4 (lang=fra, psm=3)`.
4. **Untuned baseline.** The baseline uses Tesseract's defaults (`psm=3`, language `fra`). Settings such as `psm` are options, chosen later on a validation split, never on the documents used to report results.
5. **OCR only on routed pages.** `extract_text(path, engine)` renders only the pages routed to OCR, at 300 dpi by default; the engine is optional for fully native PDFs.
6. **Same model in CI.** Ubuntu installs `tesseract-ocr-fra` (tessdata 4.1.0); macOS installs Tesseract with Homebrew and downloads `fra.traineddata` from the `tesseract-ocr/tessdata` repository at tag 4.1.0. Tesseract tests are skipped locally when the binary is missing, but `ACTADOC_REQUIRE_TESSERACT=1` makes them mandatory in CI.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Call pytesseract directly in `extract_text` | Shortest, but every new engine would add an `if/elif` branch and the tests would need Tesseract installed |
| docTR first | Often more accurate on degraded scans, but needs PyTorch (about 1 GB in CI) and a model download; kept as the second engine behind the same interface |
| Cloud OCR APIs | Good accuracy, but pages leave the machine: excluded for real documents by the project rules, and a cost per page |
| `tesseract-lang` on macOS | Installs every language (several hundred MB) and possibly another tessdata version than Ubuntu |
| Tune `psm` on the evaluation documents | A first test on one heavy scan gave CER 16 % with `psm=3` and 5 % with `psm=6`; choosing on the same documents that are reported would overstate the result |
| Fork worker processes | Default on Linux, but Python 3.12 warns that forking a multi-threaded process can deadlock; the evaluation script uses `spawn` on every system |

## Consequences

- A new engine is one class with `_recognize` and `version`, and one decorator line; callers do not change.
- The pipeline and the evaluation script are tested with fake engines, without any OCR installed.
- Each measurement names the engine and its settings; two results with different settings are not mixed.
- Tesseract and its language data are system dependencies, documented in `docs/ingestion.md` and installed in CI.
- The baseline is deliberately not tuned: it is the reference for the preprocessing gain (#37), not the best achievable result.
