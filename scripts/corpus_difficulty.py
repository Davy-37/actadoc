"""Measure how hard the synthetic corpus is to classify, for ``METRICS.md``.

Usage::

    python scripts/corpus_difficulty.py --n 200 --train-seed 1 --test-seed 42

A TF-IDF and logistic regression classifier is trained on full documents of
one corpus seed and tested on documents of another seed: full texts, then
excerpts of a few consecutive words. The vocabulary each type shares with the
others is measured on the test corpus.

A corpus written by ``scripts/generate_corpus.py`` can be read instead, for
example one produced by an older version of the generators::

    python scripts/corpus_difficulty.py --train-dir old/train --test-dir old/test
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import date
from importlib.metadata import version
from pathlib import Path

from actadoc.generation import (
    CORPUS_VERSION,
    DocumentType,
    classification_accuracy,
    generate_documents,
    vocabulary_overlap,
)

Sample = tuple[str, str]


def generated(n: int, seed: int) -> tuple[list[Sample], str]:
    """Generate ``n`` documents of each type and return them as ``(type, text)``."""
    samples = [
        (doc_type.value, doc.text)
        for doc_type in DocumentType
        for doc in generate_documents(doc_type, n=n, seed=seed)
    ]
    return samples, CORPUS_VERSION


def read_corpus(directory: Path) -> tuple[list[Sample], str]:
    """Read a corpus written by ``write_corpus``, in ``directory`` and its sub-folders.

    Parameters
    ----------
    directory : pathlib.Path
        Folder holding ``<doc_id>.txt`` and ``<doc_id>.json`` files.

    Returns
    -------
    list of (str, str)
        Documents as ``(type, text)``, sorted by path.
    str
        Corpus version. Ground-truth files without ``corpus_version``
        (schema 1.0) come from corpus 1.0.

    Raises
    ------
    ValueError
        If the folder holds no document, or documents of several versions.
    """
    samples, versions = [], set()
    for truth_path in sorted(Path(directory).rglob("*.json")):
        if truth_path.name.endswith(".scan.json"):
            continue
        truth = json.loads(truth_path.read_text(encoding="utf-8"))
        text = truth_path.with_suffix(".txt").read_text(encoding="utf-8")
        samples.append((truth["doc_type"], text))
        versions.add(truth.get("corpus_version", "1.0"))
    if not samples:
        raise ValueError(f"no document in {directory}")
    if len(versions) > 1:
        raise ValueError(f"documents of several corpus versions in {directory}: {sorted(versions)}")
    return samples, versions.pop()


def report(
    train: Sequence[Sample],
    test: Sequence[Sample],
    corpus_version: str,
    source: str,
    lengths: Sequence[int],
    count: int,
) -> str:
    """Format the difficulty indicators as Markdown.

    Parameters
    ----------
    train, test : sequence of (str, str)
        Training and held-out documents as ``(type, text)``.
    corpus_version : str
        Version of the corpus, recorded in the report.
    source : str
        How the documents were obtained, recorded in the report.
    lengths : sequence of int
        Excerpt lengths, in words.
    count : int
        Excerpts per held-out document.

    Returns
    -------
    str
        Protocol line, vocabulary table and accuracy table.
    """
    overlap = vocabulary_overlap(test)
    parts = [
        f"Measured on {date.today().isoformat()}: corpus version {corpus_version}, "
        f"{source}; {len(train)} training and {len(test)} held-out documents; "
        f"TF-IDF and logistic regression, scikit-learn {version('scikit-learn')}; "
        f"{count} excerpts per held-out document, excerpt seed 0."
    ]
    rows = [
        f"| `{doc_type}` | {share.words} | {share.shared} ({share.shared_share:.0%}) "
        f"| {share.exclusive} |"
        for doc_type, share in overlap.items()
    ]
    parts.append(
        "\n".join(
            [
                "| Type | Distinct words | Also used by another type | Only in this type |",
                "|---|---|---|---|",
                *rows,
            ]
        )
    )
    accuracy_rows = [f"| Full document | {classification_accuracy(train, test):.1%} |"]
    accuracy_rows += [
        f"| {length} consecutive words | "
        f"{classification_accuracy(train, test, length=length, count=count, seed=0):.1%} |"
        for length in lengths
    ]
    parts.append("\n".join(["| Test input | Accuracy |", "|---|---|", *accuracy_rows]))
    return "\n\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    """Measure the corpus difficulty and print it as Markdown."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--n", type=int, default=200, help="generated documents per type")
    parser.add_argument("--train-seed", type=int, default=1, help="corpus seed of training")
    parser.add_argument("--test-seed", type=int, default=42, help="corpus seed of the test")
    parser.add_argument("--train-dir", type=Path, help="read training documents from disk")
    parser.add_argument("--test-dir", type=Path, help="read held-out documents from disk")
    parser.add_argument(
        "--lengths", type=int, nargs="+", default=[5, 20, 50], help="excerpt lengths in words"
    )
    parser.add_argument("--excerpts", type=int, default=5, help="excerpts per held-out document")
    args = parser.parse_args(argv)

    if (args.train_dir is None) != (args.test_dir is None):
        parser.error("--train-dir and --test-dir go together")
    if args.train_dir is not None:
        train, train_version = read_corpus(args.train_dir)
        test, test_version = read_corpus(args.test_dir)
        if train_version != test_version:
            parser.error(f"training corpus {train_version}, test corpus {test_version}")
        source = f"read from `{args.train_dir}` and `{args.test_dir}`"
    else:
        train, test_version = generated(args.n, args.train_seed)
        test, _ = generated(args.n, args.test_seed)
        source = (
            f"{args.n} documents per type, training seed {args.train_seed}, "
            f"test seed {args.test_seed}"
        )
    lengths = " ".join(str(length) for length in args.lengths)
    print(report(train, test, test_version, source, args.lengths, args.excerpts))
    print(
        "\nCommand: `python scripts/corpus_difficulty.py "
        + (
            f"--train-dir {args.train_dir} --test-dir {args.test_dir}"
            if args.train_dir is not None
            else f"--n {args.n} --train-seed {args.train_seed} --test-seed {args.test_seed}"
        )
        + f" --lengths {lengths} --excerpts {args.excerpts}`."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
