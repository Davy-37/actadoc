"""Evaluation and model selection."""

import numpy as np
import pytest

from actadoc.classification import (
    SPLITS,
    Classifier,
    Split,
    TfidfClassifier,
    evaluate,
    evaluation_samples,
    seconds_per_sample,
    select,
    training_samples,
)


@pytest.fixture(scope="module")
def train():
    return training_samples(Split("train", SPLITS["train"].corpus_seed, per_type=15))


@pytest.fixture(scope="module")
def validation():
    return evaluation_samples(Split("validation", SPLITS["validation"].corpus_seed, per_type=8))


@pytest.fixture(scope="module")
def model(train):
    return TfidfClassifier().fit(train)


def test_evaluation_of_full_documents(model, validation):
    result = evaluate(model, validation["full"], resamples=100)
    assert result.samples == 24
    assert result.accuracy == result.macro_f1 == 1.0
    assert result.matrix.sum() == 24 and result.matrix.trace() == 24
    assert result.interval == (1.0, 1.0)


def test_interval_brackets_the_macro_f1_on_short_excerpts(model, validation):
    result = evaluate(model, validation["excerpt-5"], resamples=200)
    assert result.samples == 120
    low, high = result.interval
    assert low <= result.macro_f1 <= high and low < high
    assert evaluate(model, validation["excerpt-5"]).interval is None


def test_empty_samples_are_rejected(model):
    with pytest.raises(ValueError, match="no sample"):
        evaluate(model, [])


class _Constant(Classifier):
    """Predicts the first type for every text: a candidate that is surely worse."""

    def _fit(self, texts, targets):
        pass

    def _predict_proba(self, texts):
        probabilities = np.zeros((len(texts), len(self.labels)))
        probabilities[:, 0] = 1
        return probabilities


def test_selection_keeps_the_best_mean_validation_score(train, validation):
    candidates = [_Constant(), TfidfClassifier(c=0.01), TfidfClassifier(c=10)]
    best, results = select(candidates, train, validation)
    assert [r.model for r in results] == candidates
    assert set(results[0].scores) == set(validation)
    assert results[0].scores["full"] == pytest.approx(1 / 6)  # F1 0.5 on one class of 3
    assert best.mean_score == max(r.mean_score for r in results)
    assert best.model is not candidates[0]


def test_ties_keep_the_first_candidate(train, validation):
    first, second = TfidfClassifier(), TfidfClassifier()
    best, _ = select([first, second], train, validation)
    assert best.model is first


def test_selection_needs_candidates_and_inputs(train, validation):
    with pytest.raises(ValueError, match="candidate"):
        select([], train, validation)
    with pytest.raises(ValueError, match="candidate"):
        select([TfidfClassifier()], train, {})


def test_inference_time_is_positive(model, validation):
    texts = [s.text for s in validation["excerpt-20"]]
    assert 0 < seconds_per_sample(model, texts, batch_size=16) < 1
    for texts, batch in (([], 64), (["bail"], 0)):
        with pytest.raises(ValueError, match="batch_size"):
            seconds_per_sample(model, texts, batch)
