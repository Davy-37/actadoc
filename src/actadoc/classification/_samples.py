"""Labelled samples for training and evaluating classifiers (protocol of ADR 0008)."""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from actadoc.generation import DocumentType, GeneratedDocument, excerpts, generate_documents

FULL = "full"
"""Input kind of a whole document text."""


@dataclass(frozen=True)
class Split:
    """A corpus used for one role of the protocol.

    Parameters
    ----------
    name : str
        ``"train"``, ``"validation"`` or ``"test"``; also seeds the excerpts.
    corpus_seed : int
        Corpus seed of the documents.
    per_type : int
        Documents of each type.
    """

    name: str
    corpus_seed: int
    per_type: int


SPLITS = {
    "train": Split("train", corpus_seed=1, per_type=300),
    "validation": Split("validation", corpus_seed=7, per_type=100),
    "test": Split("test", corpus_seed=42, per_type=200),
}
"""The three corpora of ADR 0008, all of corpus version 2.0."""

TRAIN_EXCERPTS = (5, 50)
"""Range of excerpt lengths added to the training inputs, in words."""

TRAIN_EXCERPTS_PER_DOCUMENT = 5

EVALUATION_EXCERPTS = (5, 20)
"""Excerpt lengths of the validation and test inputs, in words."""

EVALUATION_EXCERPTS_PER_DOCUMENT = 5

OCR_LEVELS = ("medium", "heavy")
"""Scan levels of the OCR inputs of ADR 0008."""


@dataclass(frozen=True)
class Sample:
    """A text to classify and its expected type.

    Parameters
    ----------
    text : str
        Text given to the classifier.
    label : DocumentType
        Type of the document the text comes from.
    split : str
        Name of the split of the document.
    doc_id : str
        Identifier of the document within its split.
    kind : str
        Input kind: ``"full"``, ``"excerpt-<n>"``, ``"excerpt-<a>-<b>"``
        for excerpt lengths drawn between ``a`` and ``b`` words, or
        ``"ocr-<level>"`` for the OCR text of a scan.
    """

    text: str
    label: DocumentType
    split: str
    doc_id: str
    kind: str


def split_documents(split: Split) -> list[GeneratedDocument]:
    """Generate the documents of a split, every type in the order of :class:`DocumentType`.

    Parameters
    ----------
    split : Split
        Split to generate.

    Returns
    -------
    list of GeneratedDocument
        ``split.per_type`` documents of each type.
    """
    return [
        doc
        for doc_type in DocumentType
        for doc in generate_documents(doc_type, n=split.per_type, seed=split.corpus_seed)
    ]


def full_samples(documents: Sequence[GeneratedDocument], split: str) -> list[Sample]:
    """Turn documents into samples of their whole text.

    Parameters
    ----------
    documents : sequence of GeneratedDocument
        Documents of one split.
    split : str
        Name of that split.

    Returns
    -------
    list of Sample
        One ``"full"`` sample per document, in the same order.
    """
    return [
        Sample(doc.text, doc.ground_truth.doc_type, split, doc.ground_truth.doc_id, FULL)
        for doc in documents
    ]


def excerpt_samples(
    documents: Sequence[GeneratedDocument],
    split: str,
    length: int | tuple[int, int],
    per_document: int,
) -> list[Sample]:
    """Cut samples of consecutive words out of documents.

    The excerpts depend only on the documents, ``split``, ``length`` and
    ``per_document``: every classifier is evaluated on the same samples.

    Parameters
    ----------
    documents : sequence of GeneratedDocument
        Documents of one split.
    split : str
        Name of that split; seeds the start positions with ``length``.
    length : int or tuple of int
        Words per excerpt, or ``(shortest, longest)`` to draw a length per
        excerpt uniformly in that range.
    per_document : int
        Excerpts per document, ``>= 1``.

    Returns
    -------
    list of Sample
        ``per_document`` samples per document, of kind ``"excerpt-<n>"`` or
        ``"excerpt-<a>-<b>"``.

    Raises
    ------
    ValueError
        If a length is smaller than 1, the range is reversed, or
        ``per_document`` is smaller than 1.
    """
    shortest, longest = (length, length) if isinstance(length, int) else length
    if shortest < 1 or longest < shortest:
        raise ValueError(f"invalid excerpt length {length!r}")
    if per_document < 1:
        raise ValueError(f"per_document must be >= 1, got {per_document}")
    kind = f"excerpt-{shortest}" if shortest == longest else f"excerpt-{shortest}-{longest}"
    rng = random.Random(f"{split}:{kind}")
    samples = []
    for doc in documents:
        for _ in range(per_document):
            (text,) = excerpts(doc.text, rng.randint(shortest, longest), 1, rng)
            samples.append(
                Sample(text, doc.ground_truth.doc_type, split, doc.ground_truth.doc_id, kind)
            )
    return samples


def ocr_samples(
    documents: Sequence[GeneratedDocument], split: str, level: str, texts: Mapping[str, str]
) -> list[Sample]:
    """Turn the OCR texts of scanned documents into samples.

    Parameters
    ----------
    documents : sequence of GeneratedDocument
        Documents of one split; give the labels and identifiers.
    split : str
        Name of that split.
    level : str
        Scan level of the texts, e.g. ``"heavy"``.
    texts : mapping of str to str
        OCR text of each document, by document identifier, e.g. read with
        :func:`actadoc.ingestion.read_ocr_cache`.

    Returns
    -------
    list of Sample
        One ``"ocr-<level>"`` sample per document, in the order of
        ``documents``.

    Raises
    ------
    ValueError
        If a document has no OCR text, or if ``texts`` holds a document
        that is not in ``documents``.
    """
    ids = [doc.ground_truth.doc_id for doc in documents]
    missing = [doc_id for doc_id in ids if doc_id not in texts]
    extra = sorted(set(texts) - set(ids))
    if missing or extra:
        raise ValueError(
            f"OCR texts ({level}) do not match the {split} documents: "
            f"missing {missing[:3]}, unexpected {extra[:3]}"
        )
    return [
        Sample(texts[doc_id], doc.ground_truth.doc_type, split, doc_id, f"ocr-{level}")
        for doc_id, doc in zip(ids, documents, strict=True)
    ]


def training_samples(split: Split = SPLITS["train"]) -> list[Sample]:
    """Build the training inputs of ADR 0008.

    Parameters
    ----------
    split : Split, default=SPLITS["train"]
        Training corpus.

    Returns
    -------
    list of Sample
        Every full document, then :data:`TRAIN_EXCERPTS_PER_DOCUMENT`
        excerpts per document of 5 to 50 words.
    """
    documents = split_documents(split)
    return full_samples(documents, split.name) + excerpt_samples(
        documents, split.name, TRAIN_EXCERPTS, TRAIN_EXCERPTS_PER_DOCUMENT
    )


def evaluation_samples(
    split: Split, ocr_texts: Mapping[str, Mapping[str, str]] | None = None
) -> dict[str, list[Sample]]:
    """Build the validation or test inputs of ADR 0008, by input kind.

    Parameters
    ----------
    split : Split
        Validation or test corpus.
    ocr_texts : mapping or None, default=None
        OCR texts of the split by scan level, then by document identifier
        (see :func:`ocr_samples`); ``None`` leaves out the OCR inputs.

    Returns
    -------
    dict
        ``"full"``, ``"excerpt-5"`` and ``"excerpt-20"`` samples, then one
        ``"ocr-<level>"`` entry per level of ``ocr_texts``.
    """
    documents = split_documents(split)
    result = {FULL: full_samples(documents, split.name)}
    for length in EVALUATION_EXCERPTS:
        result[f"excerpt-{length}"] = excerpt_samples(
            documents, split.name, length, EVALUATION_EXCERPTS_PER_DOCUMENT
        )
    for level, texts in (ocr_texts or {}).items():
        result[f"ocr-{level}"] = ocr_samples(documents, split.name, level, texts)
    return result
