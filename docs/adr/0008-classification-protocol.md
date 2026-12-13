# ADR 0008 — Evaluation protocol of the document classifiers

- Status: Accepted (written before any classifier is trained or measured)
- Date: 2026-12-13
- Issue: #55 (sub-issue of #4)

## Context

The classification block assigns one of 3 types (lease, sale agreement, energy certificate) to a document, with a confidence score used to abstain. Two models will be compared: a TF-IDF and logistic regression baseline (#56) and a fine-tuned CamemBERT (#59).

The corpus difficulty measures of corpus 2.0 (`METRICS.md`) show that a TF-IDF classifier already recognizes 100 % of full synthetic documents, 86.6 % of 20-word excerpts and 59.1 % of 5-word excerpts. On full documents both models would score 100 % and the comparison would say nothing. The protocol must therefore test on harder inputs, and it must say in advance what is chosen on which data, so that the published figures are not tuned on the test set.

## Decision

### Corpora

All corpora are generated with corpus version 2.0. Document seeds are derived from the document type, the corpus seed and the index (`document_seed`), so the three corpora contain different documents.

| Split | Corpus seed | Documents per type | Used for |
|---|---|---|---|
| train | 1 | 300 | fitting the models |
| validation | 7 | 100 | hyperparameters, calibration (#58), abstention threshold (#58), choice between models |
| test | 42 | 200 | one final measure per model; same documents as the OCR test corpus |

### Inputs

A *sample* is a text, its document type, the identifier of its document and its input kind.

- **Training inputs**: every full training document, plus 5 excerpts per document of a length drawn uniformly between 5 and 50 consecutive words (seeded). The models are asked to classify excerpts and degraded text, so they see short texts during training.
- **Validation and test inputs**, each reported separately:
  - `full`: the whole document text;
  - `excerpt-5` and `excerpt-20`: 5 excerpts per document of 5 and 20 consecutive words;
  - `ocr-medium` and `ocr-heavy`: the OCR text of the document scanned at that level, from the cache of #57 (Tesseract settings of the OCR baseline, no preprocessing). These inputs are added when #57 is done.
- Excerpts are drawn with a random generator seeded by the split and the input kind, so every model sees the same samples.

### Metrics

Reported on the test set for each input kind:

- accuracy and **macro F1** (the main metric, see `docs/problem-and-metrics.md`), with a 95 % bootstrap interval of the macro F1 (1 000 resamples of documents, seed 0) so that differences between models can be read against the noise;
- the confusion matrix;
- once calibration exists (#58): ECE with 15 equal-width bins on the top-class probability, before and after calibration, and the error rate at the threshold that keeps 90 % of the validation samples;
- inference cost: mean time per sample on the CPU (and on the GPU for CamemBERT), batch of 64, and model size on disk.

### What is chosen on validation data

- Hyperparameters of each model: the configuration with the best macro F1 averaged over the validation input kinds that exist at that time.
- Calibration and abstention threshold (#58).
- The retained model (#59): the better mean macro F1 on validation; if the two models are within the width of the bootstrap interval, the cheaper one.

The test set is read once per model, after these choices.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Measure on full documents only | Both models would reach 100 %; the comparison would not tell whether CamemBERT is worth its cost |
| One corpus split into train, validation and test documents | Also valid; separate corpus seeds keep the test documents identical to the OCR test corpus, which gives the OCR inputs for free |
| Random words instead of consecutive words in excerpts | A page or a paragraph is a run of consecutive words; random words make an easier and less realistic task (they mix vocabulary from the whole document) |
| Train on full documents only | The model would never see short or degraded inputs; it would measure how well a classifier transfers rather than how well it can do |
| Train on OCR text too | Possible later; it needs OCR of the training corpus (about 1 h of CPU per level) and would make the `ocr-*` test inputs less of a test of robustness |
| Cross-validation on one corpus | Generating new documents costs nothing; independent corpora are simpler and avoid leaks between folds |

## Consequences

- The published figures for full documents will be at or near 100 %; the informative figures are those of excerpts and OCR text.
- All splits come from the same generator: high scores here do not show that the models work on real documents. The real corpus (#6) is the final check.
- The excerpt lengths (5, 20) and the 90 % coverage are fixed here and not tuned.
