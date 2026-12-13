"""Command-line evaluation of a classifier."""

import pytest

from actadoc.classification import TfidfClassifier
from actadoc.generation import CORPUS_VERSION
from scripts.evaluate_classifier import MODELS, _describe, main

SMALL = [
    "--train-per-type", "6", "--validation-per-type", "3", "--test-per-type", "3",
    "--resamples", "20",
]  # fmt: skip


def test_tfidf_candidates_go_from_simple_to_complex():
    candidates = MODELS["tfidf"]()
    assert [(c.ngram_max, c.c) for c in candidates][:2] == [(1, 0.3), (1, 1)]
    assert len(candidates) == 8


def test_report_has_every_section(capsys):
    assert main(SMALL) == 0
    out = capsys.readouterr().out
    assert f"corpus version {CORPUS_VERSION}; train seed 1 (6 per type)" in out
    assert "test seed 42 (3 per type)" in out
    assert out.count("(retained)") == 1
    for kind in ("`full`", "`excerpt-5`", "`excerpt-20`"):
        assert f"| {kind} | " in out
    assert "| lease | sale | DPE |" in out
    assert "ms/sample" in out and "KB (pickle)" in out
    assert "--train-per-type 6" in out
    for table in out.split("\n\n"):
        rows = [line for line in table.splitlines() if line.startswith("|")]
        assert len({row.count("|") for row in rows}) <= 1


def test_classifier_without_description_uses_its_class_name():
    class Plain:
        pass

    assert _describe(Plain()) == "Plain"
    assert _describe(TfidfClassifier()).startswith("tfidf(")


def test_unknown_model_is_rejected():
    with pytest.raises(SystemExit):
        main(["--model", "unknown"])
