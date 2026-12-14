"""Command-line OCR text cache."""

import os
import shutil

import pytest

from actadoc.generation import CORPUS_VERSION, DocumentType, ScanLevel, generate_documents
from actadoc.ingestion import (
    OcrCacheManifest,
    OcrEngine,
    Preprocessor,
    _ocr,
    ocr_cache_folder,
    read_ocr_cache,
    register_engine,
)
from scripts.cache_ocr import main, read_document


class ConstantEngine(OcrEngine):
    """Read the same word on every page."""

    @property
    def version(self):
        return "1"

    def _recognize(self, image):
        return "texte"


@pytest.fixture
def constant_engine(monkeypatch):
    monkeypatch.setattr(_ocr, "_REGISTRY", dict(_ocr._REGISTRY))
    register_engine("constant")(ConstantEngine)


def manifest(level, preprocess="none"):
    return OcrCacheManifest(
        corpus_version=CORPUS_VERSION,
        corpus_seed=1,
        per_type=1,
        level=level,
        scan_dpi=50,
        ocr_dpi=50,
        ocr_engine="constant 1",
        preprocessor=Preprocessor.from_label(preprocess),
        documents=len(DocumentType),
    )


ARGV = ["--n", "1", "--seed", "1", "--engine", "constant", "--jobs", "1"]
ARGV += ["--scan-dpi", "50", "--ocr-dpi", "50", "--preprocess", "none"]


def test_writes_one_cache_per_level(constant_engine, tmp_path, capsys):
    assert main([*ARGV, "--levels", "clean", "heavy", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    for level in ("clean", "heavy"):
        folder = ocr_cache_folder(tmp_path, manifest(level))
        assert f"{level}: 3 documents written to {folder}" in out
        texts = read_ocr_cache(folder, manifest(level))
        assert set(texts.values()) == {"texte"}
        assert len(texts) == len(DocumentType)


def test_skips_a_matching_cache_unless_forced(constant_engine, tmp_path, capsys):
    argv = [*ARGV, "--levels", "light", "--out", str(tmp_path)]
    main(argv)
    capsys.readouterr()
    assert main(argv) == 0
    assert "light: up to date in" in capsys.readouterr().out
    assert main([*argv, "--force"]) == 0
    assert "light: 3 documents written" in capsys.readouterr().out


def test_another_preprocessing_gets_its_own_cache(constant_engine, tmp_path, capsys):
    main([*ARGV, "--levels", "light", "--out", str(tmp_path)])
    main([*ARGV, "--levels", "light", "--out", str(tmp_path), "--preprocess", "median"])
    assert "light: 3 documents written" in capsys.readouterr().out.split("\n", 1)[1]
    assert read_ocr_cache(
        ocr_cache_folder(tmp_path, manifest("light", "median")), manifest("light", "median")
    )


def test_read_document_needs_an_engine(tmp_path):
    [doc] = generate_documents(DocumentType.LEASE, n=1, seed=1)
    with pytest.raises(RuntimeError, match="no OCR engine"):
        read_document(doc, [ScanLevel.CLEAN], tmp_path, 50, 50, Preprocessor())


@pytest.mark.skipif(
    shutil.which("tesseract") is None and not os.environ.get("ACTADOC_REQUIRE_TESSERACT"),
    reason="Tesseract is not installed",
)
def test_tesseract_in_worker_processes(tmp_path, capsys):
    argv = ["--n", "1", "--levels", "clean", "--jobs", "2", "--scan-dpi", "150"]
    assert main([*argv, "--out", str(tmp_path)]) == 0
    assert "clean: 3 documents written" in capsys.readouterr().out
