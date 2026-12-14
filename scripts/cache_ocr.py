"""Write the OCR text of scanned synthetic documents to a cache, one folder per scan level.

Usage::

    python scripts/cache_ocr.py --n 200 --seed 42 --levels medium heavy --jobs 10
    python scripts/cache_ocr.py --n 100 --seed 7 --levels heavy --preprocess none

Each document is generated, rendered to PDF, scanned at every level with its
own seed (as ``scripts/evaluate_ocr.py`` does), then read with
:func:`actadoc.ingestion.extract_text`. The texts of one level are written
with :func:`actadoc.ingestion.write_ocr_cache` under
``<out>/corpus-<version>/seed-<seed>-n-<n>/<level>/<engine>-<preprocessing>``.
A level whose cache already matches the request is skipped, unless
``--force`` is given. The defaults are the OCR settings of ADR 0009
(``psm 3``, ``median``). The cache holds generated text only and stays out of
Git (``data/`` is ignored).
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from actadoc.generation import (
    CORPUS_VERSION,
    DocumentType,
    GeneratedDocument,
    ScanLevel,
    generate_documents,
    render_pdf,
    scan_pdf,
)
from actadoc.ingestion import (
    OcrCacheError,
    OcrCacheManifest,
    OcrEngine,
    Preprocessor,
    extract_text,
    get_engine,
    ocr_cache_folder,
    read_ocr_cache,
    write_ocr_cache,
)

_engine: OcrEngine | None = None


def _start_worker(engine_name: str, options: dict[str, Any]) -> None:
    """Create the OCR engine once per worker process."""
    global _engine
    _engine = get_engine(engine_name, **options)


def read_document(
    doc: GeneratedDocument,
    levels: list[ScanLevel],
    folder: Path,
    scan_dpi: int,
    ocr_dpi: int,
    preprocessor: Preprocessor,
    engine: OcrEngine | None = None,
) -> dict[ScanLevel, str]:
    """Scan one document at each level and read it back with OCR.

    Parameters
    ----------
    doc : GeneratedDocument
        Document to scan.
    levels : list of ScanLevel
        Scan levels.
    folder : pathlib.Path
        Folder for the rendered and scanned PDFs.
    scan_dpi : int
        Resolution of the simulated scan.
    ocr_dpi : int
        Resolution of the page images given to the OCR engine.
    preprocessor : Preprocessor
        Preprocessing applied before OCR.
    engine : OcrEngine or None, default=None
        Engine to use; ``None`` uses the engine of the worker process.

    Returns
    -------
    dict of ScanLevel to str
        OCR text of the document at each level.

    Raises
    ------
    RuntimeError
        If no engine is given and the worker has none.
    """
    engine = engine or _engine
    if engine is None:
        raise RuntimeError("no OCR engine: pass one or start the worker with _start_worker")
    truth = doc.ground_truth
    pdf = render_pdf(doc, folder / f"{truth.doc_id}.pdf")
    texts = {}
    for level in levels:
        scanned = folder / f"{truth.doc_id}.{level.value}.scan.pdf"
        scan_pdf(pdf, scanned, truth.doc_id, level, truth.seed, scan_dpi)
        texts[level] = extract_text(scanned, engine, dpi=ocr_dpi, preprocessor=preprocessor).text
    return texts


def main(argv: list[str] | None = None) -> int:
    """Run OCR on the corpus and write one cache per level.

    Parameters
    ----------
    argv : list of str or None, default=None
        Command-line arguments; ``None`` reads ``sys.argv``.

    Returns
    -------
    int
        Process exit code, ``0`` on success.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n", type=int, default=200, help="documents per type")
    parser.add_argument("--seed", type=int, default=42, help="corpus seed")
    parser.add_argument("--levels", nargs="+", default=["medium", "heavy"], choices=list(ScanLevel))
    parser.add_argument("--scan-dpi", type=int, default=200, help="resolution of the scan")
    parser.add_argument("--ocr-dpi", type=int, default=300, help="resolution given to OCR")
    parser.add_argument("--engine", default="tesseract")
    parser.add_argument("--lang", default="fra", help="Tesseract language")
    parser.add_argument("--psm", type=int, default=3, help="Tesseract page segmentation mode")
    parser.add_argument("--preprocess", default="median", help="preprocessing label")
    parser.add_argument("--out", type=Path, default=Path("data/ocr"), help="root of the caches")
    parser.add_argument("--force", action="store_true", help="rewrite matching caches")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes")
    args = parser.parse_args(argv)

    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    options = {"lang": args.lang, "psm": args.psm} if args.engine == "tesseract" else {}
    engine = get_engine(args.engine, **options)  # fails early if the engine is missing
    preprocessor = Preprocessor.from_label(args.preprocess)
    corpus = [doc for t in DocumentType for doc in generate_documents(t, n=args.n, seed=args.seed)]

    manifests = {
        ScanLevel(level): OcrCacheManifest(
            corpus_version=CORPUS_VERSION,
            corpus_seed=args.seed,
            per_type=args.n,
            level=level,
            scan_dpi=args.scan_dpi,
            ocr_dpi=args.ocr_dpi,
            ocr_engine=f"{engine.name} {engine.version}",
            preprocessor=preprocessor,
            documents=len(corpus),
        )
        for level in dict.fromkeys(args.levels)
    }
    levels = []
    for level, manifest in manifests.items():
        folder = ocr_cache_folder(args.out, manifest)
        try:
            if args.force:
                raise OcrCacheError("rewrite requested")
            read_ocr_cache(folder, manifest)
        except OcrCacheError:
            levels.append(level)
        else:
            print(f"{level.value}: up to date in {folder}")
    if not levels:
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        args_of = (levels, Path(tmp), args.scan_dpi, args.ocr_dpi, preprocessor)
        if args.jobs == 1:
            texts = [read_document(doc, *args_of, engine=engine) for doc in corpus]
        else:
            # one Tesseract thread per process: the processes already use every core
            os.environ["OMP_THREAD_LIMIT"] = "1"
            # spawn: same behaviour on Linux and macOS, no fork of a multi-threaded process
            with ProcessPoolExecutor(
                args.jobs,
                mp_context=multiprocessing.get_context("spawn"),
                initializer=_start_worker,
                initargs=(args.engine, options),
            ) as pool:
                texts = list(pool.map(read_document, corpus, *([a] * len(corpus) for a in args_of)))

    for level in levels:
        manifest = manifests[level]
        folder = ocr_cache_folder(args.out, manifest)
        by_id = {doc.ground_truth.doc_id: t[level] for doc, t in zip(corpus, texts, strict=True)}
        write_ocr_cache(folder, manifest, by_id)
        print(f"{level.value}: {len(by_id)} documents written to {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
