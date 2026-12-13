# Document classification

Status: **in progress** (#4). Implemented: evaluation protocol and labelled samples (#55). Planned: TF-IDF baseline (#56), OCR text inputs (#57), calibration and abstention (#58), CamemBERT (#59).

## Purpose

Assign one of 3 types to a document (lease, sale agreement, energy performance certificate) with a confidence score. The type decides which entities the extraction block looks for, and a low confidence sends the document to a person instead of processing it automatically.

## Protocol

The protocol is fixed in [ADR 0008](adr/0008-classification-protocol.md), written before any model was trained. Summary:

| Split | Corpus seed | Documents per type | Used for |
|---|---|---|---|
| train | 1 | 300 | fitting the models |
| validation | 7 | 100 | hyperparameters, calibration, abstention threshold, choice between models |
| test | 42 | 200 | one final measure per model (same documents as the OCR test corpus) |

All corpora are generated with corpus version 2.0.

Why the test does not stop at full documents: a TF-IDF classifier already recognizes 100 % of full synthetic documents (see [METRICS.md](../METRICS.md), corpus difficulty). The informative inputs are short excerpts and OCR text of degraded scans.

| Input kind | Content | Samples in the test split |
|---|---|---|
| `full` | Whole document text | 600 |
| `excerpt-5`, `excerpt-20` | 5 excerpts per document of 5 or 20 consecutive words | 3 000 each |
| `ocr-medium`, `ocr-heavy` | OCR text of the scanned document (planned, #57) | 600 each |

Training inputs are the 900 full training documents and 5 excerpts per document of 5 to 50 words (4 500), 5 400 samples in all.

## Usage

```python
from actadoc.classification import SPLITS, evaluation_samples, training_samples

train = training_samples()                          # 5 400 samples
test = evaluation_samples(SPLITS["test"])           # {"full": [...], "excerpt-5": [...], "excerpt-20": [...]}
sample = test["excerpt-20"][0]
sample.text, sample.label, sample.split, sample.doc_id, sample.kind
```

Building the training samples takes about 6 s (document generation); the test samples about 1 s.

## Design

| Module | Role |
|---|---|
| `_samples.py` | `Split` and `SPLITS` (the three corpora), `Sample` (text, label, split, document identifier, input kind), builders of full and excerpt samples |

- **A sample keeps its split and document identifier.** Identifiers such as `lease-00000` exist in every split; the pair identifies the document, which the bootstrap interval of ADR 0008 needs to resample documents rather than excerpts.
- **Excerpts are seeded by split and input kind**, not by model: every classifier is evaluated on the same samples.
- Excerpts reuse `actadoc.generation.excerpts`, the function behind the corpus difficulty measure, so both measures cut text the same way.
