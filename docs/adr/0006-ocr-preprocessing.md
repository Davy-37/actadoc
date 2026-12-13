# ADR 0006 — Preprocessing of scanned pages and choice of the OCR settings

- Status: Accepted (protocol committed before any measurement, in b949a96; result added after the validation run). Choice superseded by [ADR 0009](0009-ocr-preprocessing-corpus-2.md) on corpus 2.0; steps and protocol still apply.
- Date: 2026-12-04
- Issue: #37 (sub-issue of #3)

## Context

The Tesseract baseline (ADR 0005, `METRICS.md`) has a CER of 0.27 % on `clean` scans and 14.25 % on `heavy` ones. Two kinds of changes may lower it:

- **image preprocessing** before OCR: deskew, denoising, binarization;
- **OCR settings**: on one heavy scan, Tesseract's page segmentation mode `psm 6` (one block of text) gave a CER of 5 % against 16 % with the default `psm 3`.

Each change can help on degraded scans and hurt on clean ones (binarization can erase thin strokes). The project rules require that settings are chosen on validation data, never on the documents used to report results; otherwise the published gain would be too optimistic.

## Decision

### Steps

Each step is a pure function on a grayscale page, wrapped in a frozen Pydantic model with an `apply` method (same pattern as the scan operations, ADR 0002). A `Preprocessor` applies its steps in order and is built from a label such as `"deskew+median+adaptive"`.

| Step | Function | Default |
|---|---|---|
| `deskew` | Rotation estimated by projection profile (angles every 0.5°, then 0.05° around the best, on a copy reduced to 800 pixels wide), then corrected | search within ±5° |
| `median` | Median filter, removes isolated noisy pixels | 3 × 3 |
| `otsu` | One threshold for the whole page (Otsu) | |
| `adaptive` | Gaussian local threshold, keeps the paper white where the lighting is darker | block 51 px, offset 15 |

Rules checked by the model: a step appears at most once; at most one binarization, and it is the last step (a rotation after binarization would bring back gray levels).

### Protocol

1. **Validation corpus**: corpus seed **7**, **30 documents per type** (90 documents, 360 scanned pages over the 4 levels). Document seeds are derived from the corpus seed, so these documents are different from the test corpus.
2. **Candidates**: 9 preprocessing variants (`none`, `deskew`, `median`, `otsu`, `adaptive`, `deskew+otsu`, `deskew+adaptive`, `deskew+median+otsu`, `deskew+median+adaptive`) × 2 segmentation modes (`psm 3`, `psm 6`) = 18 configurations, all with Tesseract 5.3.4, `fra`, OCR at 300 dpi.
3. **Criterion**, applied to the validation results only:
   - the configuration with the lowest CER over all validation pages (all levels added, ADR 0004) is kept;
   - it must not raise the CER of `clean` scans by more than 0.1 percentage point compared with `none` and `psm 3`; otherwise the next one is taken;
   - if several configurations are within 0.05 point of the best, the one with fewer steps is kept, then `psm 3` over `psm 6`.
4. **Test**: the chosen configuration is measured once on the test corpus (seed 42, 200 documents per type, the corpus of the baseline). The relative gain against the baseline is reported in `METRICS.md`. The validation results are reported as well, as the ablation per step.
5. The chosen configuration becomes the documented default for scanned pages; `extract_text` keeps `preprocessor=None` (no preprocessing) unless one is given, so that callers choose explicitly.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Choose on the test corpus (seed 42) | Simpler, one corpus; the published gain would include the selection, so it would be too optimistic |
| Split the seed-42 corpus into validation and test documents | Also valid; a separate seed keeps the baseline already published comparable with the final result, on exactly the same documents |
| Deskew from the minimum area rectangle of the dark pixels | Fast, but stamps and fold shadows enlarge the rectangle and bias the angle |
| Hough transform on text lines | Works, but needs edge thresholds to tune; the projection profile recovered the applied rotation within 0.1° on 36 medium and heavy scans |
| Non-local means denoising | Better on Gaussian noise but about 1 s per page at 300 dpi; can be added as another step if the median filter is not enough |
| Sauvola binarization | Close to the Gaussian adaptive threshold; not in core OpenCV (needs `opencv-contrib` or scikit-image) |
| Tesseract's own binarization only | It is what the baseline uses; the comparison `none` against `otsu`/`adaptive` measures whether an explicit binarization helps |
| Decorator engine (`PreprocessingEngine(engine, preprocessor)`) | Keeps `extract_text` unchanged, but hides the preprocessing in the engine version string; an explicit `preprocessor` argument is recorded separately in `DocumentText.preprocessing` |

## Consequences

- Each step is tested alone; the ablation shows the effect of each one per scan level.
- The published gain is measured on documents that played no part in the choice.
- Validation and test documents come from the same generator: a gain on synthetic scans may not carry over to real scans (#6).
- Preprocessing adds time per page (deskew about 0.1 s at 300 dpi; median and threshold are faster).

## Result

Validation run on 2026-12-04 (corpus seed 7, 30 documents per type, 360 scanned pages per configuration, Tesseract 5.3.4 `fra`). CER per level; the mean over the 4 levels equals the CER over all pages, since each level holds the same documents.

| Configuration | `clean` | `light` | `medium` | `heavy` | All pages |
|---|---|---|---|---|---|
| **`psm 3`, `deskew+median+otsu`** | 0.27 % | 0.26 % | 4.27 % | 13.17 % | **4.49 %** |
| `psm 3`, `median` | 0.31 % | 0.22 % | 4.15 % | 13.89 % | 4.64 % |
| `psm 3`, `deskew` | 0.26 % | 0.24 % | 3.95 % | 15.98 % | 5.11 % |
| `psm 3`, `deskew+otsu` | 0.24 % | 0.27 % | 4.02 % | 16.14 % | 5.17 % |
| `psm 3`, `none` (baseline) | 0.26 % | 0.24 % | 3.99 % | 16.34 % | 5.21 % |
| `psm 3`, `otsu` | 0.24 % | 0.26 % | 4.05 % | 16.52 % | 5.27 % |
| `psm 6`, `deskew+median+adaptive` (best `psm 6`) | 0.23 % | 0.24 % | 4.19 % | 27.13 % | 7.95 % |
| `psm 3`, `adaptive` | 0.36 % | 0.30 % | 7.85 % | 46.90 % | 13.85 % |
| `psm 6`, `none` | 0.21 % | 0.24 % | 1.62 % | 98.63 % | 25.17 % |

The full tables (18 configurations, CER and WER) are in [METRICS.md](../../METRICS.md).

**Chosen: `psm 3` with `deskew+median+otsu`.** It has the lowest CER over all pages; its `clean` CER (0.27 %) is within 0.1 point of the baseline (0.26 %); the next configuration is 0.15 point behind, more than the 0.05 point tie margin.

Observations:

- **`psm 6` fails on `heavy` scans** (CER 98.6 % without preprocessing) while it is the best mode on `medium` scans (1.6 % against 4.0 %). A test on a single heavy scan before this protocol had suggested the opposite (5 % against 16 %); choosing on that impression would have been wrong.
- **The adaptive threshold with its default settings makes OCR worse** on every level (`heavy` +187 % with `psm 3`). Its settings were not tuned on the validation data; this is reported as measured.
- **The median filter is the step that helps most** on `heavy` scans (−15 % alone); deskew alone changes little (−2 %), since rotations stay within ±3°.
- **Otsu binarization halves the OCR time** (about 2.8 s per page against 5.1 s), as Tesseract no longer binarizes the page itself.

### Test

Measured once on the test corpus (seed 42, 200 documents per type, 2,400 scanned pages): the CER over all pages goes from 4.49 % (`none`, identical to the baseline) to 4.30 % (−4.1 %): −11 % on `clean`, +1 % on `light`, +5 % on `medium`, −6 % on `heavy`. The OCR time goes from 4.6 to 2.8 s per page (−39 %). The gain is smaller than on the validation corpus (−13.7 %): part of the validation gain came from choosing the best of 18 configurations on 90 documents. Details in [METRICS.md](../../METRICS.md).
