"""Document classification (lease, sale agreement, energy certificate) with calibrated confidence.

Training and evaluation samples follow the protocol of ADR 0008: build them
with :func:`training_samples` and :func:`evaluation_samples`.
"""

from actadoc.classification._samples import (
    EVALUATION_EXCERPTS,
    EVALUATION_EXCERPTS_PER_DOCUMENT,
    FULL,
    SPLITS,
    TRAIN_EXCERPTS,
    TRAIN_EXCERPTS_PER_DOCUMENT,
    Sample,
    Split,
    evaluation_samples,
    excerpt_samples,
    full_samples,
    split_documents,
    training_samples,
)

__all__ = [
    "EVALUATION_EXCERPTS",
    "EVALUATION_EXCERPTS_PER_DOCUMENT",
    "FULL",
    "SPLITS",
    "TRAIN_EXCERPTS",
    "TRAIN_EXCERPTS_PER_DOCUMENT",
    "Sample",
    "Split",
    "evaluation_samples",
    "excerpt_samples",
    "full_samples",
    "split_documents",
    "training_samples",
]
