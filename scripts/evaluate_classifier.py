"""Train, select and test a document classifier with the protocol of ADR 0008.

Usage::

    python scripts/evaluate_classifier.py --model tfidf

The candidates of the model family are trained on the training corpus and
compared on the validation corpus; the best one is measured once on the test
corpus. The output is the Markdown reported in ``METRICS.md``.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from datetime import date
from importlib.metadata import version

from actadoc.classification import (
    SPLITS,
    Candidate,
    Classifier,
    Evaluation,
    Split,
    TfidfClassifier,
    evaluate,
    evaluation_samples,
    seconds_per_sample,
    select,
    training_samples,
)
from actadoc.generation import CORPUS_VERSION

MODELS: dict[str, Callable[[], list[Classifier]]] = {
    "tfidf": lambda: [
        TfidfClassifier(c=c, ngram_max=ngram_max) for ngram_max in (1, 2) for c in (0.3, 1, 3, 10)
    ],
}
"""Candidates of each model family, from the simplest to the most complex."""

_SHORT = {"lease": "lease", "sale_agreement": "sale", "energy_certificate": "DPE"}


def _describe(model: Classifier) -> str:
    """Describe a classifier for the report."""
    describe = getattr(model, "describe", None)
    return describe() if callable(describe) else type(model).__name__


def _validation_table(results: Sequence[Candidate], best: Candidate) -> str:
    """Format the macro F1 of every candidate per validation input kind."""
    kinds = list(results[0].scores)
    lines = [
        "| Candidate | " + " | ".join(f"`{k}`" for k in kinds) + " | Mean |",
        "|---|" + "---|" * (len(kinds) + 1),
    ]
    for result in results:
        name = f"`{_describe(result.model)}`" + (" (retained)" if result is best else "")
        cells = [f"{result.scores[k]:.1%}" for k in kinds] + [f"{result.mean_score:.1%}"]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _test_table(results: dict[str, Evaluation]) -> str:
    """Format accuracy and macro F1 with its interval, per test input kind."""
    lines = [
        "| Input | Samples | Accuracy | Macro F1 | Macro F1, 95% interval |",
        "|---|---|---|---|---|",
    ]
    for kind, result in results.items():
        interval = "n/a" if result.interval is None else "{:.1%} – {:.1%}".format(*result.interval)
        lines.append(
            f"| `{kind}` | {result.samples} | {result.accuracy:.1%} | {result.macro_f1:.1%} "
            f"| {interval} |"
        )
    return "\n".join(lines)


def _confusion_table(kind: str, result: Evaluation, labels: Sequence[str]) -> str:
    """Format the confusion matrix of one input kind, true types as rows."""
    short = [_SHORT.get(label, label) for label in labels]
    lines = [
        f"| `{kind}`: true \\ predicted | " + " | ".join(short) + " |",
        "|---|" + "---|" * len(short),
    ]
    for name, row in zip(short, result.matrix, strict=True):
        lines.append(f"| {name} | " + " | ".join(str(int(v)) for v in row) + " |")
    return "\n".join(lines)


def report(
    model_name: str,
    splits: dict[str, Split],
    resamples: int,
    command: str,
) -> str:
    """Run the protocol for one model family and format the results.

    Parameters
    ----------
    model_name : str
        Key of :data:`MODELS`.
    splits : dict
        ``"train"``, ``"validation"`` and ``"test"`` splits.
    resamples : int
        Bootstrap draws for the test intervals.
    command : str
        Command line, recorded in the report.

    Returns
    -------
    str
        Markdown: protocol, validation table, test table, confusion
        matrices and inference cost.
    """
    train = training_samples(splits["train"])
    validation = evaluation_samples(splits["validation"])
    best, results = select(MODELS[model_name](), train, validation)

    test = evaluation_samples(splits["test"])
    tested = {
        kind: evaluate(best.model, samples, resamples=resamples) for kind, samples in test.items()
    }
    timings = {
        kind: seconds_per_sample(best.model, [s.text for s in test[kind]])
        for kind in ("full", "excerpt-20")
    }

    sizes = ", ".join(
        f"{name} seed {split.corpus_seed} ({split.per_type} per type)"
        for name, split in splits.items()
    )
    parts = [
        f"Measured on {date.today().isoformat()}: corpus version {CORPUS_VERSION}; {sizes}; "
        f"{len(train)} training samples; model family `{model_name}`, scikit-learn "
        f"{version('scikit-learn')}; bootstrap of documents, {resamples} draws, seed 0. "
        f"Command: `{command}`.",
        "Validation (macro F1), used to choose the settings:\n\n"
        + _validation_table(results, best),
        f"Test, retained model `{_describe(best.model)}`:\n\n" + _test_table(tested),
        "\n\n".join(
            _confusion_table(kind, result, [label.value for label in best.model.labels])
            for kind, result in tested.items()
        ),
        "Inference on CPU, batches of 64: "
        + ", ".join(f"`{kind}` {seconds * 1000:.2f} ms/sample" for kind, seconds in timings.items())
        + f"; model size {best.model.size_bytes() / 1024:.0f} KB (pickle).",
    ]
    return "\n\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Run the protocol and print the report."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model", choices=sorted(MODELS), default="tfidf")
    for name, split in SPLITS.items():
        parser.add_argument(
            f"--{name}-per-type",
            type=int,
            default=split.per_type,
            help=f"documents per type in the {name} corpus",
        )
    parser.add_argument("--resamples", type=int, default=1000, help="bootstrap draws")
    args = parser.parse_args(argv)

    splits = {
        name: Split(name, split.corpus_seed, getattr(args, f"{name}_per_type"))
        for name, split in SPLITS.items()
    }
    command = " ".join(
        ["python scripts/evaluate_classifier.py", *(sys.argv[1:] if argv is None else argv)]
    )
    print(report(args.model, splits, args.resamples, command), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
