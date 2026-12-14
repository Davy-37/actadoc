"""Tests of the OCR text cache."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from actadoc.ingestion import (
    MedianDenoise,
    OcrCacheError,
    OcrCacheManifest,
    Preprocessor,
    ocr_cache_folder,
    read_ocr_cache,
    write_ocr_cache,
)
from actadoc.ingestion._cache import MANIFEST, TEXTS

TEXTS_BY_ID = {"lease-00000": "Bail d'habitation\nLe bailleur", "dpe-00000": "Classe énergie : F"}


def _manifest(**changes: object) -> OcrCacheManifest:
    """Build the manifest of the two test texts, with some fields changed."""
    fields: dict[str, object] = {
        "corpus_version": "2.0",
        "corpus_seed": 42,
        "per_type": 1,
        "level": "heavy",
        "scan_dpi": 200,
        "ocr_dpi": 300,
        "ocr_engine": "tesseract 5.3.4 (lang=fra, psm=3)",
        "preprocessor": Preprocessor.from_label("median"),
        "documents": 2,
    }
    return OcrCacheManifest.model_validate({**fields, **changes})


def test_write_then_read_returns_the_texts_in_order(tmp_path: Path) -> None:
    manifest = _manifest()
    path = write_ocr_cache(tmp_path / "cache", manifest, TEXTS_BY_ID)
    assert path == tmp_path / "cache" / MANIFEST
    texts = read_ocr_cache(tmp_path / "cache", manifest)
    assert texts == TEXTS_BY_ID
    assert list(texts) == list(TEXTS_BY_ID)


def test_texts_are_stored_as_utf8_json_lines(tmp_path: Path) -> None:
    write_ocr_cache(tmp_path, _manifest(), TEXTS_BY_ID)
    lines = (tmp_path / TEXTS).read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[1]) == {"doc_id": "dpe-00000", "text": "Classe énergie : F"}
    assert "é" in lines[1]
    assert not list(tmp_path.glob("*.tmp"))


def test_an_existing_cache_is_replaced(tmp_path: Path) -> None:
    write_ocr_cache(tmp_path, _manifest(), TEXTS_BY_ID)
    other = {"lease-00000": "autre", "dpe-00000": "texte"}
    write_ocr_cache(tmp_path, _manifest(level="medium"), other)
    assert read_ocr_cache(tmp_path, _manifest(level="medium")) == other
    with pytest.raises(OcrCacheError, match="level"):
        read_ocr_cache(tmp_path, _manifest())


def test_write_refuses_a_count_different_from_the_manifest(tmp_path: Path) -> None:
    with pytest.raises(OcrCacheError, match="1 texts for a manifest of 2 documents"):
        write_ocr_cache(tmp_path, _manifest(), {"lease-00000": "texte"})
    assert not (tmp_path / MANIFEST).exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("corpus_version", "1.0"),
        ("corpus_seed", 7),
        ("level", "medium"),
        ("scan_dpi", 150),
        ("ocr_dpi", 400),
        ("ocr_engine", "tesseract 5.3.4 (lang=fra, psm=6)"),
        ("preprocessor", Preprocessor()),
    ],
)
def test_read_refuses_a_different_manifest_and_names_the_field(
    tmp_path: Path, field: str, value: object
) -> None:
    write_ocr_cache(tmp_path, _manifest(), TEXTS_BY_ID)
    with pytest.raises(OcrCacheError, match=f"does not match the request \\({field}: cache"):
        read_ocr_cache(tmp_path, _manifest(**{field: value}))


def test_read_refuses_a_preprocessor_with_other_settings_and_the_same_label(
    tmp_path: Path,
) -> None:
    write_ocr_cache(tmp_path, _manifest(), TEXTS_BY_ID)
    other = Preprocessor(steps=(MedianDenoise(kernel=5),))
    assert other.label == "median"
    with pytest.raises(OcrCacheError, match="preprocessor"):
        read_ocr_cache(tmp_path, _manifest(preprocessor=other))


def test_read_names_every_differing_field(tmp_path: Path) -> None:
    write_ocr_cache(tmp_path, _manifest(), TEXTS_BY_ID)
    with pytest.raises(OcrCacheError, match="corpus_seed: .*; level: "):
        read_ocr_cache(tmp_path, _manifest(corpus_seed=1, level="clean"))


def test_read_refuses_a_folder_without_manifest(tmp_path: Path) -> None:
    (tmp_path / TEXTS).write_text("", encoding="utf-8")
    with pytest.raises(OcrCacheError, match="no OCR cache"):
        read_ocr_cache(tmp_path, _manifest())


def test_read_refuses_an_unreadable_manifest(tmp_path: Path) -> None:
    (tmp_path / MANIFEST).write_text('{"corpus_version": "2.0"}', encoding="utf-8")
    with pytest.raises(OcrCacheError, match="unreadable manifest"):
        read_ocr_cache(tmp_path, _manifest())


def test_read_refuses_a_truncated_text_file(tmp_path: Path) -> None:
    write_ocr_cache(tmp_path, _manifest(), TEXTS_BY_ID)
    first = (tmp_path / TEXTS).read_text(encoding="utf-8").splitlines()[0]
    (tmp_path / TEXTS).write_text(first + "\n", encoding="utf-8")
    with pytest.raises(OcrCacheError, match="holds 1 texts, its manifest 2"):
        read_ocr_cache(tmp_path, _manifest())


@pytest.mark.parametrize(
    ("field", "value"), [("per_type", 0), ("scan_dpi", 0), ("ocr_dpi", 0), ("documents", 0)]
)
def test_manifest_rejects_values_below_one(field: str, value: int) -> None:
    with pytest.raises(ValueError, match=field):
        _manifest(**{field: value})


def test_cache_folder_depends_on_the_request_and_not_on_the_document_count() -> None:
    root = Path("data/ocr")
    folder = ocr_cache_folder(root, _manifest())
    assert folder == root / "corpus-2.0" / "seed-42-n-1" / "heavy" / (
        "tesseract-5.3.4-lang-fra-psm-3-median"
    )
    assert ocr_cache_folder(root, _manifest(documents=5)) == folder
    assert ocr_cache_folder(root, _manifest(level="medium")) != folder
    assert ocr_cache_folder(root, _manifest(preprocessor=Preprocessor())).name.endswith("-none")
