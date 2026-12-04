"""Measure OCR error (CER, WER) on scanned synthetic documents, per type and scan level.

Usage::

    python scripts/evaluate_ocr.py --n 50 --seed 42 --jobs 8
    python scripts/evaluate_ocr.py --n 30 --seed 7 --preprocess none deskew deskew+adaptive

Each document is generated, rendered to PDF, scanned at every level with its
own seed (as ``scripts/generate_corpus.py --scan`` does), then read with
:func:`actadoc.ingestion.extract_text`, once per preprocessing variant.
Errors are added over all pages of a type, level and variant, then divided
once (ADR 0004). Files are written to a temporary folder; nothing is written
to ``data/``.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import sys
import tempfile
import time
from collections import defaultdict
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple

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
    ErrorCounts,
    OcrEngine,
    Preprocessor,
    char_errors,
    extract_text,
    get_engine,
    word_errors,
)


class PageResult(NamedTuple):
    """Errors of one document at one scan level, with one preprocessing variant."""

    doc_type: DocumentType
    level: ScanLevel
    variant: str
    chars: ErrorCounts
    words: ErrorCounts
    pages: int
    seconds: float


_engine: OcrEngine | None = None


def _start_worker(engine_name: str, options: dict[str, Any]) -> None:
    """Create the OCR engine once per worker process."""
    global _engine
    _engine = get_engine(engine_name, **options)


def evaluate_document(
    doc: GeneratedDocument,
    levels: list[ScanLevel],
    folder: Path,
    scan_dpi: int,
    ocr_dpi: int,
    preprocessors: list[Preprocessor],
    engine: OcrEngine | None = None,
) -> list[PageResult]:
    """Scan one document at each level, read it back with each variant, count the errors.

    Parameters
    ----------
    doc : GeneratedDocument
        Document with its reference text.
    levels : list of ScanLevel
        Scan levels to evaluate.
    folder : pathlib.Path
        Folder for the rendered and scanned PDFs.
    scan_dpi : int
        Resolution of the simulated scan.
    ocr_dpi : int
        Resolution of the page images given to the OCR engine.
    preprocessors : list of Preprocessor
        Variants to compare; each scanned page is read once per variant.
    engine : OcrEngine or None, default=None
        Engine to use; ``None`` uses the engine of the worker process.

    Returns
    -------
    list of PageResult
        One result per level and variant.
    """
    engine = engine or _engine
    if engine is None:
        raise RuntimeError("no OCR engine: pass one or start the worker with _start_worker")
    truth = doc.ground_truth
    pdf = render_pdf(doc, folder / f"{truth.doc_id}.pdf")
    results = []
    for level in levels:
        scanned = folder / f"{truth.doc_id}.{level.value}.scan.pdf"
        record = scan_pdf(pdf, scanned, truth.doc_id, level, truth.seed, scan_dpi)
        for preprocessor in preprocessors:
            start = time.perf_counter()
            text = extract_text(scanned, engine, dpi=ocr_dpi, preprocessor=preprocessor).text
            seconds = time.perf_counter() - start
            results.append(
                PageResult(
                    truth.doc_type,
                    level,
                    preprocessor.label,
                    char_errors(doc.text, text),
                    word_errors(doc.text, text),
                    len(record.pages),
                    seconds,
                )
            )
    return results


_ZERO = ErrorCounts(substitutions=0, deletions=0, insertions=0, reference_length=0)


def _table(header: list[str], rows: list[list[str]]) -> str:
    """Format a Markdown table."""
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(row) + " |" for row in rows])


def report(results: Iterable[PageResult], protocol: str) -> str:
    """Format the error rates as Markdown tables.

    Parameters
    ----------
    results : iterable of PageResult
        Results of every document, level and variant.
    protocol : str
        Sentence describing how the numbers were obtained.

    Returns
    -------
    str
        Protocol, then tables. With one preprocessing variant: CER and WER
        per level and document type. With several: CER and WER per level and
        variant (all types), and the relative change of the CER compared with
        the first variant. Then the OCR time per page.
    """
    results = list(results)
    types = [t for t in DocumentType if any(r.doc_type is t for r in results)]
    levels = [lv for lv in ScanLevel if any(r.level is lv for r in results)]
    variants = list(dict.fromkeys(r.variant for r in results))
    chars: dict[tuple[Any, ...], ErrorCounts] = defaultdict(lambda: _ZERO)
    words: dict[tuple[Any, ...], ErrorCounts] = defaultdict(lambda: _ZERO)
    pages: dict[Any, int] = defaultdict(int)
    seconds: dict[Any, float] = defaultdict(float)
    for r in results:
        for column in (r.doc_type, "all"):
            chars[(column, r.level, r.variant)] += r.chars
            words[(column, r.level, r.variant)] += r.words
        key = r.level if len(variants) == 1 else r.variant
        pages[key] += r.pages
        seconds[key] += r.seconds

    if len(variants) == 1:
        [variant] = variants
        columns: list[Any] = [*types, "all"]
        header = ["Level", *(f"`{t.value}`" for t in types), "All types"]

        def cell(counts: dict[tuple[Any, ...], ErrorCounts], column: Any, lv: ScanLevel) -> str:
            return f"{counts[(column, lv, variant)].rate:.2%}"

        timed = [(f"`{lv.value}`", lv) for lv in levels]
    else:
        columns = variants
        header = ["Level", *(f"`{v}`" for v in variants)]

        def cell(counts: dict[tuple[Any, ...], ErrorCounts], column: Any, lv: ScanLevel) -> str:
            return f"{counts[('all', lv, column)].rate:.2%}"

        timed = [(f"`{v}`", v) for v in variants]

    def table(counts: dict[tuple[Any, ...], ErrorCounts]) -> str:
        rows = [[f"`{lv.value}`", *(cell(counts, c, lv) for c in columns)] for lv in levels]
        return _table(header, rows)

    parts = [
        protocol,
        f"CER (character error rate):\n\n{table(chars)}",
        f"WER (word error rate):\n\n{table(words)}",
    ]
    if len(variants) > 1:
        reference = variants[0]
        rows = []
        for lv in levels:
            base = chars[("all", lv, reference)].rate
            rows.append(
                [
                    f"`{lv.value}`",
                    *(
                        f"{(chars[('all', lv, v)].rate - base) / base:+.0%}" if base else "n/a"
                        for v in variants[1:]
                    ),
                ]
            )
        parts.append(
            f"Relative change of the CER compared with `{reference}` (negative: fewer errors):"
            f"\n\n{_table(['Level', *(f'`{v}`' for v in variants[1:])], rows)}"
        )
    timing = ", ".join(f"{name} {seconds[k] / pages[k]:.1f} s/page" for name, k in timed)
    parts.append(f"OCR time: {timing}.")
    return "\n\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Run the evaluation and print the report.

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
    parser.add_argument("--n", type=int, default=50, help="documents per type")
    parser.add_argument("--seed", type=int, default=42, help="corpus seed")
    parser.add_argument(
        "--levels", nargs="+", default=[lv.value for lv in ScanLevel], choices=list(ScanLevel)
    )
    parser.add_argument("--scan-dpi", type=int, default=200, help="resolution of the scan")
    parser.add_argument("--ocr-dpi", type=int, default=300, help="resolution given to OCR")
    parser.add_argument("--engine", default="tesseract")
    parser.add_argument("--lang", default="fra", help="Tesseract language")
    parser.add_argument("--psm", type=int, default=3, help="Tesseract page segmentation mode")
    parser.add_argument(
        "--preprocess",
        nargs="+",
        default=["none"],
        help="preprocessing variants to compare, e.g. none deskew deskew+adaptive",
    )
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes")
    args = parser.parse_args(argv)

    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    options = {"lang": args.lang, "psm": args.psm} if args.engine == "tesseract" else {}
    engine = get_engine(args.engine, **options)  # fails early if the engine is missing
    levels = [ScanLevel(lv) for lv in args.levels]
    preprocessors = [Preprocessor.from_label(label) for label in args.preprocess]
    corpus = [doc for t in DocumentType for doc in generate_documents(t, n=args.n, seed=args.seed)]

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        args_of = (levels, folder, args.scan_dpi, args.ocr_dpi, preprocessors)
        if args.jobs == 1:
            nested = [evaluate_document(doc, *args_of, engine=engine) for doc in corpus]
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
                nested = list(
                    pool.map(evaluate_document, corpus, *([a] * len(corpus) for a in args_of))
                )
    results = [r for doc_results in nested for r in doc_results]

    command = " ".join(
        ["python scripts/evaluate_ocr.py", *(sys.argv[1:] if argv is None else argv)]
    )
    protocol = (
        f"Measured on {date.today().isoformat()}: corpus version {CORPUS_VERSION}, "
        f"{args.n} documents per type, corpus seed "
        f"{args.seed}, scan at {args.scan_dpi} dpi, OCR at {args.ocr_dpi} dpi, engine "
        f"`{engine.name} {engine.version}`, default normalization (NFC, whitespace). "
        f"Command: `{command}`."
    )
    print(report(results, protocol), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
