"""Classifier interface and TF-IDF baseline."""

import pickle

import numpy as np
import pytest

from actadoc.classification import (
    SPLITS,
    Classifier,
    NotFittedError,
    Sample,
    Split,
    TfidfClassifier,
    evaluation_samples,
    training_samples,
)
from actadoc.generation import DocumentType


@pytest.fixture(scope="module")
def train():
    return training_samples(Split("train", SPLITS["train"].corpus_seed, per_type=20))


@pytest.fixture(scope="module")
def test_inputs():
    return evaluation_samples(Split("test", SPLITS["test"].corpus_seed, per_type=10))


@pytest.fixture(scope="module")
def model(train):
    return TfidfClassifier().fit(train)


def test_labels_follow_the_document_type_order(model):
    assert model.labels == tuple(DocumentType)


def test_probabilities_have_one_column_per_label_and_sum_to_one(model, test_inputs):
    texts = [s.text for s in test_inputs["excerpt-5"][:30]]
    probabilities = model.predict_proba(texts)
    assert probabilities.shape == (30, 3)
    assert np.allclose(probabilities.sum(axis=1), 1)
    assert model.predict(texts) == [model.labels[i] for i in probabilities.argmax(axis=1)]


def test_full_documents_are_recognized(model, test_inputs):
    full = test_inputs["full"]
    assert model.predict([s.text for s in full]) == [s.label for s in full]


def test_empty_input_gives_no_prediction(model):
    assert model.predict_proba([]).shape == (0, 3)
    assert model.predict([]) == []


def test_unfitted_classifier_is_rejected():
    with pytest.raises(NotFittedError, match="fitted"):
        TfidfClassifier().predict(["bail"])


def test_one_type_is_not_enough_to_train():
    samples = [Sample("loyer", DocumentType.LEASE, "train", "lease-00000", "full")]
    with pytest.raises(ValueError, match="2 document types"):
        TfidfClassifier().fit(samples)


def test_two_types_give_two_columns():
    samples = [
        Sample("loyer bailleur", DocumentType.LEASE, "train", "lease-00000", "full"),
        Sample("prix acquéreur", DocumentType.SALE_AGREEMENT, "train", "sale-00000", "full"),
    ]
    model = TfidfClassifier().fit(samples)
    assert model.labels == (DocumentType.LEASE, DocumentType.SALE_AGREEMENT)
    assert model.predict(["le loyer du bailleur"]) == [DocumentType.LEASE]


def test_training_is_reproducible(train, model, test_inputs):
    texts = [s.text for s in test_inputs["excerpt-20"]]
    again = TfidfClassifier().fit(train)
    assert np.array_equal(again.predict_proba(texts), model.predict_proba(texts))


def test_trained_model_round_trips_through_pickle(model, test_inputs):
    texts = [s.text for s in test_inputs["excerpt-5"][:10]]
    restored = pickle.loads(pickle.dumps(model))
    assert np.array_equal(restored.predict_proba(texts), model.predict_proba(texts))
    assert model.size_bytes() > TfidfClassifier().size_bytes()


@pytest.mark.parametrize(("kwargs", "match"), [({"c": 0}, "c must"), ({"ngram_max": 0}, "ngram")])
def test_invalid_settings_are_rejected(kwargs, match):
    with pytest.raises(ValueError, match=match):
        TfidfClassifier(**kwargs)


def test_bigrams_add_features(train):
    unigrams = TfidfClassifier(ngram_max=1).fit(train)
    bigrams = TfidfClassifier(ngram_max=2).fit(train)
    assert bigrams.size_bytes() > unigrams.size_bytes()


def test_interface_cannot_be_instantiated():
    with pytest.raises(TypeError):
        Classifier()
