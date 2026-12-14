# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- PDF text layers: a hyphen at a line end, returned by PDFium as U+FFFE with the line break removed, is read as `-` (#50).
- PDF rendering: words containing a slash (`kWh/m²/an`) are no longer split across lines, which cut them in the PDF text layer (#46).

### Changed

- OCR preprocessing: chosen again on the validation data of corpus 2.0 with the protocol of ADR 0006; the recommended configuration becomes `psm 3` with `median` (CER of the test corpus −6.6 %), replacing `deskew+median+otsu`; ADR 0009 (#53).
- README: outdated week-by-week schedule replaced by the list of blocks and target metrics; progress now tracked in issues and milestones (#14).
- Tests: one sub-folder per block in `tests/`, mirroring the package (`tests/generation/`); pytest runs in `importlib` import mode (#16).
- Contributing guide: several small commits per pull request; branch protection documented as configured (0 required approvals while there is a single maintainer) (#20).
- Dependencies: the `ingestion` extra holds `pypdfium2` and `pytesseract` (later also `rapidfuzz`, `numpy`, `pillow`); PyMuPDF (AGPL), pdfplumber and docTR removed until used; CI installs the `ingestion` extra (#34).

### Added

- OCR inputs of the classification protocol: `ocr_samples`, `OCR_LEVELS`, `evaluation_samples(split, ocr_texts)`; `scripts/evaluate_classifier.py` reads the `ocr-medium` and `ocr-heavy` texts from the OCR caches of the validation and test corpora (ADR 0008 settings: `psm 3`, no preprocessing) and stops if a cache is missing or does not match (#64).
- OCR text cache: `write_ocr_cache`, `read_ocr_cache` (refuses a cache whose manifest differs from the request), `OcrCacheManifest`, `ocr_cache_folder`, `OcrCacheError`; `scripts/cache_ocr.py` writes the OCR text of a scanned corpus, one cache per level, under `data/ocr/` (#57).
- TF-IDF baseline classifier: `Classifier` interface and `TfidfClassifier` (TF-IDF and logistic regression); metrics `confusion_matrix`, `accuracy`, `macro_f1`, `bootstrap_macro_f1` (resampling documents); `evaluate`, `select` and `seconds_per_sample`; `scripts/evaluate_classifier.py` runs the protocol of ADR 0008; new `classification` extra with scikit-learn (#56).
- Classification protocol (ADR 0008, written before any measure): train, validation and test corpora (seeds 1, 7, 42), input kinds (full documents, excerpts of 5 and 20 words, OCR text later), metrics; `actadoc.classification` builds the labelled samples (`training_samples`, `evaluation_samples`, `excerpt_samples`); `docs/classification.md` (#55).
- Corpus version: `CORPUS_VERSION` (2.0 since the text variation) is recorded in every ground truth (schema 1.1, field required) and in the protocol lines of `METRICS.md`; difficulty indicators `vocabulary_overlap`, `excerpts`, `classification_accuracy` and `scripts/corpus_difficulty.py` (TF-IDF and logistic regression on full documents and excerpts, also on a corpus read from disk); new `evaluation` extra with scikit-learn; corpus statistics and OCR measured again on corpus 2.0, results on corpus 1.0 kept (#47).
- Text variation of energy certificates: 4 titles, 3 layouts of the identification and energy blocks, dates at the top or the end, optional context (sale or rental), heating equipment and recommended works; `heading_styles` lets a generator restrict its heading styles; `STATED_CLASS` reads the class from any layout; entity values and class counts unchanged for a given seed (#46).
- Text variation of sale agreements: 4 titles, phrasings, order of the loan contingency and deed sections, optional lot number, habitable area, energy class, notary and withdrawal period; entity values unchanged for a given seed; `city_of` shared by the generators (#45).
- Text variation of synthetic documents: `TextVariation` and `HeadingStyle` choose heading numbering, phrasings, optional sections and section order from a random stream separate from the values; leases now vary in title, wording, section order and optional sections (inventory, diagnostics, payment day, signature block), with unchanged entity values for a given seed; ADR 0007 (#44).
- Preprocessing of scanned pages: `estimate_skew` and `deskew` (projection profile, within 0.15°), `median_denoise`, `otsu_binarize`, `adaptive_binarize`; typed steps chained by a `Preprocessor` built from labels such as `deskew+adaptive`; `extract_text(..., preprocessor=...)`; `--preprocess` option of `scripts/evaluate_ocr.py` to compare variants; OpenCV added to the `ingestion` extra; ADR 0006 (#37).
- OCR: `OcrEngine` interface and registry (`register_engine`, `get_engine`, `available_engines`), `TesseractEngine` (pytesseract, `fra`, `psm` option), `render_pages`, and `extract_text` returning a `DocumentText` with OCR on routed pages only; `scripts/evaluate_ocr.py` measures CER and WER per document type and scan level; CI installs Tesseract with French data on Ubuntu and macOS; ADR 0005 (#36).
- Text quality metrics: `cer`, `wer`, `char_errors`, `word_errors` returning additive `ErrorCounts` (corpus rate = total errors / total reference length), `TextNormalizer` (NFC and whitespace by default; case, accents, punctuation optional); rapidfuzz added to the `ingestion` extra; ADR 0004 (#35).
- PDF page routing: `route_pdf` reads the text layer of each page with pypdfium2 and routes the page to `native` (at least 25 visible characters) or `ocr`; `PdfReadError` for unreadable, empty or password-protected PDFs; ADR 0003 (#34).
- Documentation: `docs/problem-and-metrics.md` explains the problem, the approach and the choice of metrics per block; short summary at the top of the README (#32).
- Corpus statistics: `entity_counts`, `word_counts`, `energy_class_counts`, `operation_rates`, `count_pages`, and `scripts/corpus_stats.py`; measured composition of the 600-document corpus in `METRICS.md` (#28).
- Scan simulation: degradations (rotation, noise, blur, JPEG, lighting, stamp, fold) at levels `clean`, `light`, `medium`, `heavy`; image-only scanned PDFs with a replayable `ScanRecord`; `--scan` and `--dpi` options in `scripts/generate_corpus.py` (#26).
- PDF rendering of generated documents: `to_html` and `render_pdf` (WeasyPrint, A4), reproducible bytes with `SOURCE_DATE_EPOCH`; `--pdf` option in `scripts/generate_corpus.py` (#24).
- Synthetic energy performance certificates (`EnergyCertificateGenerator`) with ground truth: owner, diagnostician, living area, annual cost range, issue and expiry dates; `energy_class` implementing the 2021 DPE double threshold (#22).
- Synthetic sale agreements (`SaleAgreementGenerator`) with ground truth: parties, cadastral reference, Carrez area, price, deposit, loan contingency, deed deadline and signature date; `format_cadastral_reference` formatter (#18).
- Open source governance: MIT license, contributing guide, code of conduct, security policy, issue templates (bug, feature, documentation) and pull request template.
- Quality tooling: pre-commit (Black, Ruff with NumPy docstring rules), coverage configuration, Makefile.
- CI workflow: mandatory issue link on pull requests, pre-commit checks, tests on Ubuntu and macOS with Python 3.11 and 3.12.
- Release workflow: build, wheel smoke test and PyPI Trusted Publishing on GitHub Release.
- Technical documentation in `docs/`.
- First test checking that the package version is a valid semantic version, so that CI passes (#1).
- Synthetic residential lease generation with exact ground truth, reproducible from a seed (`actadoc.generation`, `scripts/generate_corpus.py`) (#12).
- Technical documentation of the generator and first Architecture Decision Record (#12).
