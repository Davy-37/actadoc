"""Classification metrics."""

import numpy as np
import pytest

from actadoc.classification import (
    accuracy,
    bootstrap_macro_f1,
    confusion_matrix,
    macro_f1,
    per_class_f1,
)

LABELS = ["a", "b", "c"]


def test_confusion_matrix_rows_are_true_classes():
    matrix = confusion_matrix(["a", "a", "b", "c"], ["a", "b", "b", "a"], LABELS)
    assert matrix.tolist() == [[1, 1, 0], [0, 1, 0], [1, 0, 0]]
    assert matrix.dtype == np.int64


@pytest.mark.parametrize(
    ("y_true", "y_pred", "match"),
    [(["a"], ["a", "b"], "1 expected"), (["a"], ["z"], "not in labels")],
)
def test_confusion_matrix_rejects_bad_inputs(y_true, y_pred, match):
    with pytest.raises(ValueError, match=match):
        confusion_matrix(y_true, y_pred, LABELS)


def test_accuracy_and_f1_of_a_known_matrix():
    matrix = confusion_matrix(["a", "a", "b", "c"], ["a", "b", "b", "a"], LABELS)
    assert accuracy(matrix) == 0.5
    # a: tp 1, fp 1, fn 1 -> 0.5 ; b: tp 1, fp 1, fn 0 -> 2/3 ; c: tp 0 -> 0
    assert per_class_f1(matrix).tolist() == pytest.approx([0.5, 2 / 3, 0.0])
    assert macro_f1(matrix) == pytest.approx((0.5 + 2 / 3) / 3)


def test_perfect_and_empty_predictions():
    perfect = confusion_matrix(LABELS, LABELS, LABELS)
    assert (accuracy(perfect), macro_f1(perfect)) == (1.0, 1.0)
    empty = confusion_matrix([], [], LABELS)
    assert (accuracy(empty), macro_f1(empty)) == (0.0, 0.0)


def test_bootstrap_interval_contains_the_estimate_and_is_reproducible():
    rng = np.random.default_rng(1)
    y_true = list(rng.choice(LABELS, 300))
    y_pred = [t if rng.random() < 0.8 else rng.choice(LABELS) for t in y_true]
    groups = [i // 3 for i in range(300)]
    low, high = bootstrap_macro_f1(y_true, y_pred, groups, LABELS, resamples=200)
    estimate = macro_f1(confusion_matrix(y_true, y_pred, LABELS))
    assert low < estimate < high
    assert bootstrap_macro_f1(y_true, y_pred, groups, LABELS, resamples=200) == (low, high)


def test_grouped_samples_give_a_wider_interval_than_independent_ones():
    # each document's excerpts share the same outcome: they carry less information
    rng = np.random.default_rng(2)
    doc_true = list(rng.choice(LABELS, 60))
    doc_pred = [t if rng.random() < 0.7 else rng.choice(LABELS) for t in doc_true]
    y_true = [t for t in doc_true for _ in range(10)]
    y_pred = [p for p in doc_pred for _ in range(10)]
    by_doc = bootstrap_macro_f1(y_true, y_pred, [i // 10 for i in range(600)], LABELS)
    by_sample = bootstrap_macro_f1(y_true, y_pred, list(range(600)), LABELS)
    assert by_doc[1] - by_doc[0] > 2 * (by_sample[1] - by_sample[0])


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"y_true": [], "y_pred": [], "groups": []}, "no sample"),
        ({"groups": [1]}, "groups"),
        ({"resamples": 0}, "resamples"),
        ({"level": 1.0}, "level"),
    ],
)
def test_bootstrap_rejects_bad_settings(kwargs, match):
    arguments = {"y_true": ["a", "b"], "y_pred": ["a", "b"], "groups": [1, 2], "labels": LABELS}
    with pytest.raises(ValueError, match=match):
        bootstrap_macro_f1(**{**arguments, **kwargs})
