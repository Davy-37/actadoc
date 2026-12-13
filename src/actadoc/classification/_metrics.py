"""Classification metrics: confusion matrix, accuracy, macro F1 and its bootstrap interval."""

from __future__ import annotations

from collections.abc import Hashable, Sequence

import numpy as np
from numpy.typing import NDArray

ConfusionMatrix = NDArray[np.int64]
"""Counts with true classes as rows and predicted classes as columns."""


def confusion_matrix(
    y_true: Sequence[Hashable], y_pred: Sequence[Hashable], labels: Sequence[Hashable]
) -> ConfusionMatrix:
    """Count predictions per true class and predicted class.

    Parameters
    ----------
    y_true, y_pred : sequence
        Expected and predicted classes, same length.
    labels : sequence
        Classes, in the order of the rows and columns.

    Returns
    -------
    numpy.ndarray
        Integer matrix of shape ``(len(labels), len(labels))``.

    Raises
    ------
    ValueError
        If the lengths differ or a class is not in ``labels``.

    Examples
    --------
    >>> confusion_matrix(["a", "a", "b"], ["a", "b", "b"], ["a", "b"]).tolist()
    [[1, 1], [0, 1]]
    """
    if len(y_true) != len(y_pred):
        raise ValueError(f"{len(y_true)} expected classes but {len(y_pred)} predictions")
    index = {label: i for i, label in enumerate(labels)}
    unknown = {c for c in (*y_true, *y_pred) if c not in index}
    if unknown:
        raise ValueError(f"classes not in labels: {sorted(map(str, unknown))}")
    matrix = np.zeros((len(labels), len(labels)), dtype=np.int64)
    np.add.at(matrix, ([index[c] for c in y_true], [index[c] for c in y_pred]), 1)
    return matrix


def accuracy(matrix: ConfusionMatrix) -> float:
    """Share of correct predictions, 0 for an empty matrix.

    Parameters
    ----------
    matrix : numpy.ndarray
        Confusion matrix.

    Returns
    -------
    float
        Diagonal total divided by the grand total.
    """
    total = matrix.sum()
    return float(np.trace(matrix) / total) if total else 0.0


def per_class_f1(matrix: ConfusionMatrix) -> NDArray[np.float64]:
    """F1 of each class, ``2 TP / (2 TP + FP + FN)``.

    A class with no expected and no predicted sample gets 0.

    Parameters
    ----------
    matrix : numpy.ndarray
        Confusion matrix, true classes as rows.

    Returns
    -------
    numpy.ndarray
        One F1 per class, in the order of the matrix.
    """
    tp = np.diag(matrix).astype(np.float64)
    denominator = matrix.sum(axis=0) + matrix.sum(axis=1)
    return np.divide(2 * tp, denominator, out=np.zeros_like(tp), where=denominator > 0)


def macro_f1(matrix: ConfusionMatrix) -> float:
    """Mean of the per-class F1, every class counting the same.

    Parameters
    ----------
    matrix : numpy.ndarray
        Confusion matrix.

    Returns
    -------
    float
        Macro F1.

    Examples
    --------
    >>> round(macro_f1(confusion_matrix(["a", "a", "b"], ["a", "b", "b"], ["a", "b"])), 3)
    0.667
    """
    return float(per_class_f1(matrix).mean())


def bootstrap_macro_f1(
    y_true: Sequence[Hashable],
    y_pred: Sequence[Hashable],
    groups: Sequence[Hashable],
    labels: Sequence[Hashable],
    resamples: int = 1000,
    level: float = 0.95,
    seed: int = 0,
) -> tuple[float, float]:
    """Percentile bootstrap interval of the macro F1, resampling groups.

    Samples of the same group (the excerpts of one document) are drawn
    together: they are not independent, and resampling them one by one would
    give an interval that is too narrow.

    Parameters
    ----------
    y_true, y_pred : sequence
        Expected and predicted classes.
    groups : sequence
        Group of each sample, e.g. ``(split, doc_id)``.
    labels : sequence
        Classes.
    resamples : int, default=1000
        Number of bootstrap draws, ``>= 1``.
    level : float, default=0.95
        Coverage of the interval, strictly between 0 and 1.
    seed : int, default=0
        Seed of the draws.

    Returns
    -------
    tuple of float
        Lower and upper bounds.

    Raises
    ------
    ValueError
        If there is no sample, ``groups`` has another length, ``resamples``
        is smaller than 1 or ``level`` is outside ``(0, 1)``.
    """
    if not y_true:
        raise ValueError("no sample to resample")
    if len(groups) != len(y_true):
        raise ValueError(f"{len(y_true)} samples but {len(groups)} groups")
    if resamples < 1:
        raise ValueError(f"resamples must be >= 1, got {resamples}")
    if not 0 < level < 1:
        raise ValueError(f"level must be between 0 and 1, got {level}")

    group_index: dict[Hashable, int] = {}
    codes = np.array([group_index.setdefault(g, len(group_index)) for g in groups])
    k = len(labels)
    # One flattened confusion matrix per group; a draw sums the drawn groups.
    confusion_matrix(y_true, y_pred, labels)  # checks lengths and classes
    cells = _confusion_cells(y_true, y_pred, labels)
    per_group = np.zeros((len(group_index), k * k), dtype=np.int64)
    np.add.at(per_group, (codes, cells), 1)

    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(group_index), size=(resamples, len(group_index)))
    scores = [macro_f1(per_group[draw].sum(axis=0).reshape(k, k)) for draw in draws]
    alpha = (1 - level) / 2
    low, high = np.quantile(scores, [alpha, 1 - alpha])
    return float(low), float(high)


def _confusion_cells(
    y_true: Sequence[Hashable], y_pred: Sequence[Hashable], labels: Sequence[Hashable]
) -> NDArray[np.int64]:
    """Flat index ``true * len(labels) + predicted`` of each sample's cell."""
    index = {label: i for i, label in enumerate(labels)}
    return np.array(
        [index[t] * len(labels) + index[p] for t, p in zip(y_true, y_pred, strict=True)]
    )
