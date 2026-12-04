"""Command-line OCR evaluation."""

import os
import shutil

import pytest

from actadoc.generation import CORPUS_VERSION, DocumentType, ScanLevel
from actadoc.ingestion import ErrorCounts, OcrEngine, _ocr, register_engine
from scripts.evaluate_ocr import PageResult, main, report


class EmptyEngine(OcrEngine):
    """Read nothing: every reference character is a deletion."""

    @property
    def version(self):
        return "0"

    def _recognize(self, image):
        return ""


@pytest.fixture
def empty_engine(monkeypatch):
    monkeypatch.setattr(_ocr, "_REGISTRY", dict(_ocr._REGISTRY))
    register_engine("empty")(EmptyEngine)


def counts(errors, length):
    return ErrorCounts(substitutions=errors, deletions=0, insertions=0, reference_length=length)


def test_report_adds_errors_before_dividing():
    results = [
        PageResult(
            DocumentType.LEASE, ScanLevel.CLEAN, "none", counts(1, 100), counts(1, 10), 1, 2.0
        ),
        PageResult(
            DocumentType.LEASE, ScanLevel.CLEAN, "none", counts(3, 100), counts(0, 10), 1, 4.0
        ),
        PageResult(
            DocumentType.ENERGY_CERTIFICATE,
            ScanLevel.CLEAN,
            "none",
            counts(0, 200),
            counts(0, 20),
            1,
            3.0,
        ),
    ]
    out = report(results, "Protocol.")
    assert out.startswith("Protocol.\n")
    assert "| Level | `lease` | `energy_certificate` | All types |" in out
    assert "| `clean` | 2.00% | 0.00% | 1.00% |" in out  # CER: 4/200, 0/200, 4/400
    assert "| `clean` | 5.00% | 0.00% | 2.50% |" in out  # WER: 1/20, 0/20, 1/40
    assert "`clean` 3.0 s/page" in out


def test_command_line_runs_with_any_registered_engine(empty_engine, capsys, monkeypatch):
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    argv = ["--n", "1", "--seed", "1", "--levels", "clean", "--engine", "empty", "--jobs", "1"]
    argv += ["--scan-dpi", "50", "--ocr-dpi", "50", "--preprocess", "none"]
    assert main(argv) == 0
    out = capsys.readouterr().out
    assert "1 documents per type, corpus seed 1, scan at 50 dpi, OCR at 50 dpi" in out
    assert f"corpus version {CORPUS_VERSION}, 1 documents per type" in out
    assert "engine `empty 0`" in out
    assert "| `clean` | 100.00% | 100.00% | 100.00% | 100.00% |" in out  # nothing read
    for table in out.split("\n\n"):
        rows = [line for line in table.splitlines() if line.startswith("|")]
        assert len({row.count("|") for row in rows}) <= 1


@pytest.mark.skipif(
    shutil.which("tesseract") is None and not os.environ.get("ACTADOC_REQUIRE_TESSERACT"),
    reason="Tesseract is not installed",
)
def test_tesseract_in_worker_processes(capsys):
    argv = ["--n", "1", "--levels", "clean", "--jobs", "2", "--scan-dpi", "150"]
    assert main(argv) == 0
    out = capsys.readouterr().out
    assert "engine `tesseract " in out
    assert "| `clean` |" in out


def result(level, variant, char_errors, seconds=1.0):
    return PageResult(
        DocumentType.LEASE, level, variant, counts(char_errors, 100), counts(0, 10), 1, seconds
    )


def test_report_compares_variants_with_the_first_one():
    results = [
        result(ScanLevel.CLEAN, "none", 0),
        result(ScanLevel.CLEAN, "otsu", 1, seconds=3.0),
        result(ScanLevel.HEAVY, "none", 20),
        result(ScanLevel.HEAVY, "otsu", 15, seconds=3.0),
    ]
    out = report(results, "Protocol.")
    assert "| Level | `none` | `otsu` |" in out
    assert "| `heavy` | 20.00% | 15.00% |" in out
    assert "Relative change of the CER compared with `none`" in out
    assert "| `heavy` | -25% |" in out
    assert "| `clean` | n/a |" in out  # no error without preprocessing: no relative change
    assert "`none` 1.0 s/page, `otsu` 3.0 s/page" in out


def test_command_line_compares_preprocessing_variants(empty_engine, capsys):
    argv = ["--n", "1", "--levels", "light", "--engine", "empty", "--jobs", "1"]
    argv += ["--scan-dpi", "50", "--ocr-dpi", "50", "--preprocess", "none", "deskew+otsu"]
    assert main(argv) == 0
    out = capsys.readouterr().out
    assert "| Level | `none` | `deskew+otsu` |" in out
    assert "| `light` | +0% |" in out  # the empty engine reads nothing either way


def test_unknown_preprocessing_is_rejected(empty_engine):
    with pytest.raises(ValueError, match="unknown preprocessing step"):
        main(["--n", "1", "--engine", "empty", "--jobs", "1", "--preprocess", "sharpen"])
