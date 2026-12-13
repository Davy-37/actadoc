"""Evaluation and model selection following ADR 0008."""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from actadoc.classification._classifier import Classifier
from actadoc.classification._metrics import (
    ConfusionMatrix,
    accuracy,
    bootstrap_macro_f1,
    confusion_matrix,
    macro_f1,
)
from actadoc.classification._samples import Sample


@dataclass(frozen=True)
class Evaluation:
    """Quality of a classifier on the samples of one input kind.

    Parameters
    ----------
    samples : int
        Number of samples.
    accuracy : float
        Share of correct predictions.
    macro_f1 : float
        Macro F1.
    interval : tuple of float or None
        95 % bootstrap interval of the macro F1, resampling documents;
        ``None`` if it was not computed.
    matrix : numpy.ndarray
        Confusion matrix, rows in the order of the classifier labels.
    """

    samples: int
    accuracy: float
    macro_f1: float
    interval: tuple[float, float] | None
    matrix: ConfusionMatrix


def evaluate(
    model: Classifier, samples: Sequence[Sample], resamples: int = 0, seed: int = 0
) -> Evaluation:
    """Measure a trained classifier on labelled samples.

    Parameters
    ----------
    model : Classifier
        Trained classifier.
    samples : sequence of Sample
        Samples of one input kind, not empty.
    resamples : int, default=0
        Bootstrap draws for the macro F1 interval; 0 skips the interval.
    seed : int, default=0
        Seed of the bootstrap.

    Returns
    -------
    Evaluation
        Accuracy, macro F1, optional interval and confusion matrix.

    Raises
    ------
    ValueError
        If ``samples`` is empty.
    """
    if not samples:
        raise ValueError("no sample to evaluate")
    y_true = [s.label for s in samples]
    y_pred = model.predict([s.text for s in samples])
    matrix = confusion_matrix(y_true, y_pred, model.labels)
    interval = None
    if resamples:
        groups = [(s.split, s.doc_id) for s in samples]
        interval = bootstrap_macro_f1(
            y_true, y_pred, groups, model.labels, resamples=resamples, seed=seed
        )
    return Evaluation(len(samples), accuracy(matrix), macro_f1(matrix), interval, matrix)


@dataclass(frozen=True)
class Candidate:
    """A trained candidate and its validation scores.

    Parameters
    ----------
    model : Classifier
        Trained classifier.
    scores : dict
        Macro F1 per validation input kind.
    """

    model: Classifier
    scores: dict[str, float]

    @property
    def mean_score(self) -> float:
        """Mean macro F1 over the validation input kinds."""
        return sum(self.scores.values()) / len(self.scores)


def select(
    candidates: Sequence[Classifier],
    train: Sequence[Sample],
    validation: Mapping[str, Sequence[Sample]],
) -> tuple[Candidate, list[Candidate]]:
    """Train every candidate and keep the best mean validation macro F1.

    Ties keep the earlier candidate, so candidates are listed from the
    simplest to the most complex.

    Parameters
    ----------
    candidates : sequence of Classifier
        Untrained classifiers with different settings.
    train : sequence of Sample
        Training samples.
    validation : mapping
        Validation samples by input kind, each non-empty.

    Returns
    -------
    tuple
        The best candidate, and every candidate in the given order.

    Raises
    ------
    ValueError
        If there is no candidate or no validation input.
    """
    if not candidates or not validation:
        raise ValueError("at least one candidate and one validation input are needed")
    results = []
    for model in candidates:
        model.fit(train)
        scores = {kind: evaluate(model, samples).macro_f1 for kind, samples in validation.items()}
        results.append(Candidate(model, scores))
    best = results[0]
    for result in results[1:]:
        if result.mean_score > best.mean_score:
            best = result
    return best, results


def seconds_per_sample(model: Classifier, texts: Sequence[str], batch_size: int = 64) -> float:
    """Mean inference time per text, predicting in batches.

    Parameters
    ----------
    model : Classifier
        Trained classifier.
    texts : sequence of str
        Texts to classify, not empty.
    batch_size : int, default=64
        Texts per call to :meth:`Classifier.predict_proba`.

    Returns
    -------
    float
        Wall-clock seconds divided by the number of texts.

    Raises
    ------
    ValueError
        If ``texts`` is empty or ``batch_size`` is smaller than 1.
    """
    if not texts or batch_size < 1:
        raise ValueError("texts must not be empty and batch_size must be >= 1")
    start = time.perf_counter()
    for i in range(0, len(texts), batch_size):
        model.predict_proba(texts[i : i + batch_size])
    return (time.perf_counter() - start) / len(texts)
