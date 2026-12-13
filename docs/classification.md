# Document classification

Status: **in progress** (#4). Implemented: evaluation protocol and labelled samples (#55), TF-IDF baseline, metrics and evaluation script (#56). Planned: OCR text inputs (#57), calibration and abstention (#58), CamemBERT (#59).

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

## Models

### TF-IDF baseline

`TfidfClassifier`: TF-IDF features of words (and word pairs if `ngram_max=2`), with `1 + log(tf)` term weighting, then a multinomial logistic regression (scikit-learn). Its settings are chosen on validation data among 8 candidates: `c` in 0.3, 1, 3, 10 and `ngram_max` in 1, 2. Results are in [METRICS.md](../METRICS.md).

## Evaluation

```bash
pip install -e ".[classification,generation]"
python scripts/evaluate_classifier.py --model tfidf
```

The script follows ADR 0008: it trains every candidate on the training corpus, keeps the best mean macro F1 over the validation input kinds (ties keep the earlier, simpler candidate), then measures the retained model once on the test corpus. It prints the validation table, the test table (accuracy, macro F1 and its 95 % bootstrap interval), one confusion matrix per input kind and the inference cost. `--train-per-type`, `--validation-per-type` and `--test-per-type` shrink the corpora for a quick run.

```python
from actadoc.classification import SPLITS, TfidfClassifier, evaluate, evaluation_samples, training_samples

model = TfidfClassifier(c=1, ngram_max=2).fit(training_samples())
result = evaluate(model, evaluation_samples(SPLITS["validation"])["excerpt-5"], resamples=1000)
result.accuracy, result.macro_f1, result.interval, result.matrix
model.predict(["Le loyer mensuel est fixé à 850,00 €"])   # [DocumentType.LEASE]
```

**Bootstrap interval.** The 5 excerpts of one document are not independent: they share the document's vocabulary. `bootstrap_macro_f1` therefore draws whole documents with replacement (`groups` = split and document identifier) and recomputes the macro F1 from the drawn documents' samples. Resampling excerpts one by one gives an interval more than twice as narrow in the tests, which would make small differences between models look significant.

## Design

| Module | Role |
|---|---|
| `_samples.py` | `Split` and `SPLITS` (the three corpora), `Sample` (text, label, split, document identifier, input kind), builders of full and excerpt samples |
| `_classifier.py` | `Classifier` interface (Template Method: `fit`, `predict_proba`, `predict` are shared, subclasses implement `_fit` and `_predict_proba`) and `TfidfClassifier` |
| `_metrics.py` | Confusion matrix, accuracy, per-class and macro F1, bootstrap interval of the macro F1 (numpy only) |
| `_evaluation.py` | `evaluate` (metrics of one input kind), `select` (choice on validation data), `seconds_per_sample` |

- **A sample keeps its split and document identifier.** Identifiers such as `lease-00000` exist in every split; the pair identifies the document, which the bootstrap interval of ADR 0008 needs to resample documents rather than excerpts.
- **Excerpts are seeded by split and input kind**, not by model: every classifier is evaluated on the same samples.
- Excerpts reuse `actadoc.generation.excerpts`, the function behind the corpus difficulty measure, so both measures cut text the same way.
- **One interface for every model.** The evaluation script, the calibration (#58) and the API only use `Classifier`; CamemBERT (#59) is added as another subclass without changing them. `predict` is derived from `predict_proba`, so the predicted type is always the most probable one.
- **Metrics without scikit-learn.** They are a few lines of numpy, tested on hand-computed matrices, and the same code scores every model.
- **scikit-learn is imported inside `TfidfClassifier._fit`**, so `actadoc.classification` can be imported without it (to build samples, for instance).
