"""Labelled samples of the classification protocol."""

from collections import Counter

import pytest

from actadoc.classification import (
    EVALUATION_EXCERPTS_PER_DOCUMENT,
    FULL,
    OCR_LEVELS,
    SPLITS,
    TRAIN_EXCERPTS_PER_DOCUMENT,
    Split,
    evaluation_samples,
    excerpt_samples,
    full_samples,
    ocr_samples,
    split_documents,
    training_samples,
)
from actadoc.generation import CORPUS_VERSION, DocumentType

SMALL = {name: Split(name, split.corpus_seed, per_type=4) for name, split in SPLITS.items()}


@pytest.fixture(scope="module")
def documents():
    return {name: split_documents(split) for name, split in SMALL.items()}


def test_protocol_splits_match_adr_0008():
    assert [(s.name, s.corpus_seed, s.per_type) for s in SPLITS.values()] == [
        ("train", 1, 300),
        ("validation", 7, 100),
        ("test", 42, 200),
    ]
    assert CORPUS_VERSION == "2.0"  # the protocol is defined on corpus 2.0


def test_splits_hold_every_type_and_distinct_documents(documents):
    for docs in documents.values():
        assert Counter(d.ground_truth.doc_type for d in docs) == {t: 4 for t in DocumentType}
    texts = [d.text for docs in documents.values() for d in docs]
    assert len(set(texts)) == len(texts)


def test_full_samples_keep_text_label_and_identity(documents):
    docs = documents["validation"]
    samples = full_samples(docs, "validation")
    assert [s.text for s in samples] == [d.text for d in docs]
    assert [s.label for s in samples] == [d.ground_truth.doc_type for d in docs]
    assert {(s.split, s.kind) for s in samples} == {("validation", FULL)}
    assert samples[0].doc_id == docs[0].ground_truth.doc_id


def test_fixed_length_excerpts_are_consecutive_words(documents):
    docs = documents["test"]
    samples = excerpt_samples(docs, "test", 5, per_document=3)
    assert len(samples) == 3 * len(docs)
    assert {s.kind for s in samples} == {"excerpt-5"}
    by_id = {d.ground_truth.doc_id: d for d in docs}
    for sample in samples:
        assert len(sample.text.split()) == 5
        assert sample.text in " ".join(by_id[sample.doc_id].text.split())
        assert sample.label is by_id[sample.doc_id].ground_truth.doc_type


def test_excerpt_lengths_can_be_drawn_in_a_range(documents):
    samples = excerpt_samples(documents["train"], "train", (5, 50), per_document=10)
    lengths = {len(s.text.split()) for s in samples}
    assert {s.kind for s in samples} == {"excerpt-5-50"}
    assert min(lengths) >= 5 and max(lengths) <= 50 and len(lengths) > 10


def test_excerpts_are_reproducible_and_depend_on_the_split(documents):
    docs = documents["test"]
    first = excerpt_samples(docs, "test", 20, per_document=2)
    assert excerpt_samples(docs, "test", 20, per_document=2) == first
    other = excerpt_samples(docs, "validation", 20, per_document=2)
    assert [s.text for s in other] != [s.text for s in first]


@pytest.mark.parametrize(
    ("length", "per_document", "match"),
    [(0, 1, "length"), ((10, 5), 1, "length"), (5, 0, "per_document")],
)
def test_invalid_excerpt_settings_are_rejected(documents, length, per_document, match):
    with pytest.raises(ValueError, match=match):
        excerpt_samples(documents["test"], "test", length, per_document)


def test_training_samples_are_full_documents_and_excerpts():
    samples = training_samples(SMALL["train"])
    counts = Counter(s.kind for s in samples)
    assert counts == {FULL: 12, "excerpt-5-50": 12 * TRAIN_EXCERPTS_PER_DOCUMENT}
    assert {s.split for s in samples} == {"train"}


def test_evaluation_samples_by_input_kind():
    samples = evaluation_samples(SMALL["test"])
    assert list(samples) == [FULL, "excerpt-5", "excerpt-20"]
    assert len(samples[FULL]) == 12
    for kind in ("excerpt-5", "excerpt-20"):
        assert len(samples[kind]) == 12 * EVALUATION_EXCERPTS_PER_DOCUMENT
        assert {s.kind for s in samples[kind]} == {kind}


def test_empty_split_gives_empty_inputs():
    samples = evaluation_samples(Split("test", 42, per_type=0))
    assert samples == {FULL: [], "excerpt-5": [], "excerpt-20": []}


def _ocr_texts(documents, prefix="ocr"):
    return {doc.ground_truth.doc_id: f"{prefix} {i}" for i, doc in enumerate(documents)}


def test_ocr_levels_match_adr_0008():
    assert OCR_LEVELS == ("medium", "heavy")


def test_ocr_samples_keep_label_identity_and_document_order(documents):
    docs = documents["test"]
    texts = dict(reversed(list(_ocr_texts(docs).items())))
    samples = ocr_samples(docs, "test", "heavy", texts)
    assert [s.doc_id for s in samples] == [d.ground_truth.doc_id for d in docs]
    assert [s.label for s in samples] == [d.ground_truth.doc_type for d in docs]
    assert samples[0].text == "ocr 0"
    assert {(s.kind, s.split) for s in samples} == {("ocr-heavy", "test")}


@pytest.mark.parametrize(
    ("change", "match"),
    [("drop", "missing \\['lease-"), ("add", "unexpected \\['other-1'\\]")],
)
def test_ocr_samples_reject_texts_of_other_documents(documents, change, match):
    docs = documents["test"]
    texts = _ocr_texts(docs)
    if change == "drop":
        texts.pop(docs[0].ground_truth.doc_id)
    else:
        texts["other-1"] = "texte"
    with pytest.raises(
        ValueError, match=f"OCR texts \\(medium\\) do not match the test documents: .*{match}"
    ):
        ocr_samples(docs, "test", "medium", texts)


def test_evaluation_samples_add_one_ocr_input_per_level(documents):
    docs = documents["validation"]
    ocr = {"medium": _ocr_texts(docs, "m"), "heavy": _ocr_texts(docs, "h")}
    samples = evaluation_samples(SMALL["validation"], ocr)
    assert list(samples) == [FULL, "excerpt-5", "excerpt-20", "ocr-medium", "ocr-heavy"]
    assert [s.text for s in samples["ocr-heavy"]][:2] == ["h 0", "h 1"]
    assert len(samples["ocr-medium"]) == 12
