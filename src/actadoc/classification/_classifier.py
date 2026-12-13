"""Common interface of document classifiers and the TF-IDF baseline."""

from __future__ import annotations

import pickle
from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

import numpy as np
from numpy.typing import NDArray

from actadoc.classification._samples import Sample
from actadoc.generation import DocumentType

Probabilities = NDArray[np.float64]
"""Array of shape ``(n_texts, n_labels)``; each row sums to 1."""


class NotFittedError(RuntimeError):
    """Raised when a classifier is used before :meth:`Classifier.fit`."""


class Classifier(ABC):
    """A model that assigns a document type and a probability to each type.

    Subclasses implement :meth:`_fit` and :meth:`_predict_proba`; this class
    checks the inputs and derives :meth:`predict` from the probabilities, so
    that every model is evaluated the same way.

    Attributes
    ----------
    labels : tuple of DocumentType
        Classes, in the order of the probability columns; set by :meth:`fit`.
    """

    labels: tuple[DocumentType, ...] = ()

    def fit(self, samples: Sequence[Sample]) -> Classifier:
        """Train on labelled samples.

        Parameters
        ----------
        samples : sequence of Sample
            Training samples.

        Returns
        -------
        Classifier
            This classifier, trained.

        Raises
        ------
        ValueError
            If the samples cover fewer than 2 document types.
        """
        labels = tuple(t for t in DocumentType if any(s.label is t for s in samples))
        if len(labels) < 2:
            raise ValueError("training samples must cover at least 2 document types")
        self.labels = labels
        self._fit([s.text for s in samples], [labels.index(s.label) for s in samples])
        return self

    def predict_proba(self, texts: Sequence[str]) -> Probabilities:
        """Probability of each label for each text.

        Parameters
        ----------
        texts : sequence of str
            Texts to classify.

        Returns
        -------
        numpy.ndarray
            Shape ``(len(texts), len(labels))``, columns in the order of
            :attr:`labels`.

        Raises
        ------
        NotFittedError
            If the classifier has not been trained.
        """
        if not self.labels:
            raise NotFittedError(f"{type(self).__name__} must be fitted first")
        if not texts:
            return np.zeros((0, len(self.labels)))
        return self._predict_proba(list(texts))

    def predict(self, texts: Sequence[str]) -> list[DocumentType]:
        """Most probable document type of each text.

        Parameters
        ----------
        texts : sequence of str
            Texts to classify.

        Returns
        -------
        list of DocumentType
            One type per text.
        """
        return [self.labels[i] for i in self.predict_proba(texts).argmax(axis=1)]

    def size_bytes(self) -> int:
        """Size of the trained model once serialized with pickle."""
        return len(pickle.dumps(self))

    @abstractmethod
    def _fit(self, texts: list[str], targets: list[int]) -> None:
        """Train on texts and label indices into :attr:`labels`."""

    @abstractmethod
    def _predict_proba(self, texts: list[str]) -> Probabilities:
        """Return probabilities for a non-empty list of texts."""


class TfidfClassifier(Classifier):
    """TF-IDF word features and a multinomial logistic regression.

    Parameters
    ----------
    c : float, default=1.0
        Inverse of the L2 regularization strength, ``> 0``.
    ngram_max : int, default=1
        Longest word n-gram used as a feature (1: single words, 2: also
        pairs of consecutive words).
    sublinear_tf : bool, default=True
        Use ``1 + log(tf)`` instead of raw term counts.
    seed : int, default=0
        Seed of the solver.

    Raises
    ------
    ValueError
        If ``c`` is not positive or ``ngram_max`` is smaller than 1.

    Examples
    --------
    >>> TfidfClassifier(c=10, ngram_max=2).describe()
    'tfidf(c=10, ngram_max=2, sublinear_tf=True)'
    """

    def __init__(
        self, c: float = 1.0, ngram_max: int = 1, sublinear_tf: bool = True, seed: int = 0
    ) -> None:
        if c <= 0:
            raise ValueError(f"c must be positive, got {c}")
        if ngram_max < 1:
            raise ValueError(f"ngram_max must be >= 1, got {ngram_max}")
        self.c = c
        self.ngram_max = ngram_max
        self.sublinear_tf = sublinear_tf
        self.seed = seed
        self._model: Any = None

    def describe(self) -> str:
        """Short description of the settings, for reports."""
        return f"tfidf(c={self.c:g}, ngram_max={self.ngram_max}, sublinear_tf={self.sublinear_tf})"

    def _fit(self, texts: list[str], targets: list[int]) -> None:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline

        self._model = make_pipeline(
            TfidfVectorizer(ngram_range=(1, self.ngram_max), sublinear_tf=self.sublinear_tf),
            LogisticRegression(C=self.c, max_iter=2000, random_state=self.seed),
        )
        self._model.fit(texts, targets)

    def _predict_proba(self, texts: list[str]) -> Probabilities:
        return np.asarray(self._model.predict_proba(texts), dtype=np.float64)
