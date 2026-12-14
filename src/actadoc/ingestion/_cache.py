"""Cache of the OCR text of a scanned corpus, with a manifest of how it was produced."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from actadoc.ingestion._preprocessor import Preprocessor

MANIFEST = "manifest.json"
"""Name of the manifest file of a cache folder."""

TEXTS = "texts.jsonl"
"""Name of the text file of a cache folder: one JSON object per document."""


class OcrCacheError(ValueError):
    """A cache folder is missing, incomplete, or does not match the request."""


class OcrCacheManifest(BaseModel):
    """How the texts of a cache were produced.

    Two manifests are equal only if every field is equal; a cache is read
    only if its manifest equals the one requested.

    Parameters
    ----------
    corpus_version : str
        Version of the synthetic corpus generators.
    corpus_seed : int
        Corpus seed of the documents.
    per_type : int
        Documents of each type.
    level : str
        Scan level of the pages, e.g. ``"heavy"``.
    scan_dpi : int
        Resolution of the simulated scan.
    ocr_dpi : int
        Resolution of the page images given to the OCR engine.
    ocr_engine : str
        Name and version of the OCR engine, e.g.
        ``"tesseract 5.3.4 (lang=fra, psm=3)"``.
    preprocessor : Preprocessor
        Preprocessing applied before OCR, with its settings (a label such as
        ``"median"`` does not include them).
    documents : int
        Number of documents in the cache.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    corpus_version: str
    corpus_seed: int
    per_type: int = Field(ge=1)
    level: str
    scan_dpi: int = Field(ge=1)
    ocr_dpi: int = Field(ge=1)
    ocr_engine: str
    preprocessor: Preprocessor
    documents: int = Field(ge=1)


def ocr_cache_folder(root: Path, manifest: OcrCacheManifest) -> Path:
    """Return the standard folder of a cache under a root folder.

    The path holds the corpus version, seed, size, scan level, OCR engine
    and preprocessing label. Preprocessing settings are not in the path:
    :func:`read_ocr_cache` checks them in the manifest.

    Parameters
    ----------
    root : pathlib.Path
        Root of the caches, e.g. ``data/ocr``.
    manifest : OcrCacheManifest
        How the texts are produced; ``documents`` is not used.

    Returns
    -------
    pathlib.Path
        ``root/corpus-<version>/seed-<seed>-n-<per_type>/<level>/<engine>-<preprocessing>``.

    Examples
    --------
    >>> from actadoc.ingestion import Preprocessor
    >>> manifest = OcrCacheManifest(
    ...     corpus_version="2.0", corpus_seed=42, per_type=200, level="heavy",
    ...     scan_dpi=200, ocr_dpi=300, ocr_engine="tesseract 5.3.4 (lang=fra, psm=3)",
    ...     preprocessor=Preprocessor.from_label("median"), documents=600,
    ... )
    >>> ocr_cache_folder(Path("data/ocr"), manifest).as_posix()
    'data/ocr/corpus-2.0/seed-42-n-200/heavy/tesseract-5.3.4-lang-fra-psm-3-median'
    """
    engine = re.sub(r"[^A-Za-z0-9.]+", "-", manifest.ocr_engine).strip("-")
    return (
        root
        / f"corpus-{manifest.corpus_version}"
        / f"seed-{manifest.corpus_seed}-n-{manifest.per_type}"
        / manifest.level
        / f"{engine}-{manifest.preprocessor.label}"
    )


def write_ocr_cache(folder: Path, manifest: OcrCacheManifest, texts: Mapping[str, str]) -> Path:
    """Write the OCR texts of a corpus and their manifest.

    The texts are written first and the manifest last, each through a
    temporary file renamed at the end: a folder without a manifest is an
    interrupted write and cannot be read.

    Parameters
    ----------
    folder : pathlib.Path
        Cache folder, created if needed. An existing cache in it is replaced.
    manifest : OcrCacheManifest
        How the texts were produced.
    texts : mapping of str to str
        OCR text of each document, by document identifier.

    Returns
    -------
    pathlib.Path
        Path of the manifest.

    Raises
    ------
    OcrCacheError
        If the number of texts differs from ``manifest.documents``.
    """
    if len(texts) != manifest.documents:
        raise OcrCacheError(f"{len(texts)} texts for a manifest of {manifest.documents} documents")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / MANIFEST).unlink(missing_ok=True)
    lines = (json.dumps({"doc_id": d, "text": t}, ensure_ascii=False) for d, t in texts.items())
    _write_atomic(folder / TEXTS, "".join(line + "\n" for line in lines))
    _write_atomic(folder / MANIFEST, manifest.model_dump_json(indent=2) + "\n")
    return folder / MANIFEST


def read_ocr_cache(folder: Path, expected: OcrCacheManifest) -> dict[str, str]:
    """Read the OCR texts of a cache, if it was produced as requested.

    Parameters
    ----------
    folder : pathlib.Path
        Cache folder written by :func:`write_ocr_cache`.
    expected : OcrCacheManifest
        How the texts must have been produced.

    Returns
    -------
    dict of str to str
        OCR text of each document, by document identifier, in the order
        they were written.

    Raises
    ------
    OcrCacheError
        If the folder has no manifest (missing or interrupted cache), if the
        manifest cannot be read, if it differs from ``expected`` (the
        message names the differing fields), or if the number of texts
        differs from the manifest.
    """
    path = folder / MANIFEST
    if not path.is_file():
        raise OcrCacheError(f"no OCR cache in {folder} (missing {MANIFEST})")
    try:
        found = OcrCacheManifest.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as error:
        raise OcrCacheError(f"unreadable manifest {path}: {error}") from error
    if found != expected:
        differing = [
            name
            for name in OcrCacheManifest.model_fields
            if getattr(found, name) != getattr(expected, name)
        ]
        details = "; ".join(
            f"{name}: cache {getattr(found, name)!r}, requested {getattr(expected, name)!r}"
            for name in differing
        )
        raise OcrCacheError(f"OCR cache {folder} does not match the request ({details})")
    texts = {}
    with (folder / TEXTS).open(encoding="utf-8") as lines:
        for line in lines:
            record = json.loads(line)
            texts[record["doc_id"]] = record["text"]
    if len(texts) != found.documents:
        raise OcrCacheError(
            f"OCR cache {folder} holds {len(texts)} texts, its manifest {found.documents}"
        )
    return texts


def _write_atomic(path: Path, content: str) -> None:
    """Write a file through a temporary file renamed at the end."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)
