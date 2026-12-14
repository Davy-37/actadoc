"""Document classification (lease, sale agreement, energy certificate) with calibrated confidence.

Training and evaluation samples follow the protocol of ADR 0008: build them
with :func:`training_samples` and :func:`evaluation_samples` (OCR inputs
from texts given by the caller, see :func:`ocr_samples`).
Classifiers share the :class:`Classifier` interface; :class:`TfidfClassifier`
is the baseline. Metrics are in :func:`confusion_matrix`, :func:`accuracy`,
:func:`macro_f1` and :func:`bootstrap_macro_f1`.
"""

from actadoc.classification._classifier import (
    Classifier,
    NotFittedError,
    Probabilities,
    TfidfClassifier,
)
from actadoc.classification._evaluation import (
    Candidate,
    Evaluation,
    evaluate,
    seconds_per_sample,
    select,
)
from actadoc.classification._metrics import (
    ConfusionMatrix,
    accuracy,
    bootstrap_macro_f1,
    confusion_matrix,
    macro_f1,
    per_class_f1,
)
from actadoc.classification._samples import (
    EVALUATION_EXCERPTS,
    EVALUATION_EXCERPTS_PER_DOCUMENT,
    FULL,
    OCR_LEVELS,
    SPLITS,
    TRAIN_EXCERPTS,
    TRAIN_EXCERPTS_PER_DOCUMENT,
    Sample,
    Split,
    evaluation_samples,
    excerpt_samples,
    full_samples,
    ocr_samples,
    split_documents,
    training_samples,
)

__all__ = [
    "Candidate",
    "Classifier",
    "ConfusionMatrix",
    "EVALUATION_EXCERPTS",
    "EVALUATION_EXCERPTS_PER_DOCUMENT",
    "Evaluation",
    "FULL",
    "NotFittedError",
    "OCR_LEVELS",
    "Probabilities",
    "SPLITS",
    "Sample",
    "Split",
    "TRAIN_EXCERPTS",
    "TRAIN_EXCERPTS_PER_DOCUMENT",
    "TfidfClassifier",
    "accuracy",
    "bootstrap_macro_f1",
    "confusion_matrix",
    "evaluate",
    "evaluation_samples",
    "excerpt_samples",
    "full_samples",
    "macro_f1",
    "ocr_samples",
    "per_class_f1",
    "seconds_per_sample",
    "select",
    "split_documents",
    "training_samples",
]
