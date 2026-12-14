"""Command-line evaluation of a classifier."""

import pytest

from actadoc.classification import SPLITS, Split, TfidfClassifier, split_documents
from actadoc.generation import CORPUS_VERSION
from actadoc.ingestion import (
    OcrCacheManifest,
    OcrEngine,
    Preprocessor,
    _ocr,
    ocr_cache_folder,
    register_engine,
    write_ocr_cache,
)
from scripts.evaluate_classifier import MODELS, _describe, main

SIZES = [
    "--train-per-type", "6", "--validation-per-type", "3", "--test-per-type", "3",
    "--resamples", "20",
]  # fmt: skip
SMALL = [*SIZES, "--ocr-levels"]


class ConstantEngine(OcrEngine):
    """Stands for the engine that produced the test caches."""

    @property
    def version(self):
        return "1"

    def _recognize(self, image):
        return ""


@pytest.fixture
def constant_engine(monkeypatch):
    monkeypatch.setattr(_ocr, "_REGISTRY", dict(_ocr._REGISTRY))
    register_engine("constant")(ConstantEngine)


def write_caches(root, levels, splits=("validation", "test")):
    """Write OCR caches holding the first 30 words of each native text."""
    for name in splits:
        split = Split(name, SPLITS[name].corpus_seed, per_type=3)
        documents = split_documents(split)
        texts = {d.ground_truth.doc_id: " ".join(d.text.split()[:30]) for d in documents}
        for level in levels:
            manifest = OcrCacheManifest(
                corpus_version=CORPUS_VERSION,
                corpus_seed=split.corpus_seed,
                per_type=3,
                level=level,
                scan_dpi=200,
                ocr_dpi=300,
                ocr_engine="constant 1",
                preprocessor=Preprocessor(),
                documents=len(documents),
            )
            write_ocr_cache(ocr_cache_folder(root, manifest), manifest, texts)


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


def test_ocr_inputs_are_read_from_the_caches(constant_engine, tmp_path, capsys):
    write_caches(tmp_path, ["medium", "heavy"])
    argv = [*SIZES, "--ocr-root", str(tmp_path), "--ocr-engine", "constant"]
    assert main(argv) == 0
    out = capsys.readouterr().out
    assert "OCR inputs: `constant 1`, preprocessing `none`, scan at 200 dpi" in out
    assert "| Candidate | `full` | `excerpt-5` | `excerpt-20` | `ocr-medium` | `ocr-heavy` |" in out
    for kind in ("`ocr-medium`", "`ocr-heavy`"):
        assert f"| {kind} | 9 | " in out
        assert f"| {kind}: true \\ predicted |" in out


def test_a_missing_cache_stops_with_a_hint(constant_engine, tmp_path, capsys):
    write_caches(tmp_path, ["medium"], splits=("validation",))
    argv = [*SIZES, "--ocr-root", str(tmp_path), "--ocr-engine", "constant"]
    argv += ["--ocr-levels", "medium"]
    assert main(argv) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "no OCR cache in" in captured.err and "seed-42-n-3" in captured.err
    assert "scripts/cache_ocr.py" in captured.err


def test_a_cache_with_other_settings_is_refused(constant_engine, tmp_path, capsys):
    write_caches(tmp_path, ["heavy"])
    argv = [*SIZES, "--ocr-root", str(tmp_path), "--ocr-engine", "constant"]
    argv += ["--ocr-levels", "heavy", "--scan-dpi", "150"]
    assert main(argv) == 2
    assert "does not match the request (scan_dpi: cache 200, requested 150)" in (
        capsys.readouterr().err
    )
