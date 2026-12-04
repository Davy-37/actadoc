"""Variation of wording and layout."""

import random

import pytest

from actadoc.generation import HeadingStyle, TextVariation


@pytest.mark.parametrize(
    ("style", "expected"),
    [
        (HeadingStyle.ROMAN, ["I. LES PARTIES", "II. GARANTIES"]),
        (HeadingStyle.ARABIC, ["1. LES PARTIES", "2. GARANTIES"]),
        (HeadingStyle.ARTICLE, ["ARTICLE 1 - LES PARTIES", "ARTICLE 2 - GARANTIES"]),
        (HeadingStyle.PLAIN, ["LES PARTIES", "GARANTIES"]),
    ],
)
def test_headings_are_numbered_in_the_document_style(style, expected):
    variation = TextVariation(random.Random(0), style=style)
    assert [variation.heading("Les parties"), variation.heading("garanties")] == expected


def test_roman_numbering_is_limited():
    variation = TextVariation(random.Random(0), style=HeadingStyle.ROMAN)
    for _ in range(12):
        variation.heading("section")
    with pytest.raises(ValueError, match="at most 12"):
        variation.heading("section")


def test_every_style_is_drawn_over_many_documents():
    styles = {TextVariation.for_document(seed).style for seed in range(200)}
    assert styles == set(HeadingStyle)


def test_same_seed_gives_the_same_choices():
    def choices(seed):
        variation = TextVariation.for_document(seed)
        return (
            variation.style,
            variation.pick("abcdef"),
            variation.maybe(0.5),
            tuple(variation.shuffled(range(5))),
        )

    assert choices(7) == choices(7)
    assert len({choices(seed) for seed in range(50)}) > 1


def test_variation_stream_is_separate_from_the_value_stream():
    values = random.Random(7)
    expected = [values.random() for _ in range(3)]
    TextVariation.for_document(7).pick(range(10))  # drawing wording consumes another stream
    values = random.Random(7)
    assert [values.random() for _ in range(3)] == expected
    assert TextVariation.for_document(7).rng.random() != random.Random(7).random()


def test_pick_returns_every_option_over_many_draws():
    variation = TextVariation(random.Random(0))
    assert {variation.pick(["a", "b", "c"]) for _ in range(100)} == {"a", "b", "c"}


@pytest.mark.parametrize(("probability", "expected"), [(0.0, {False}), (1.0, {True})])
def test_maybe_at_the_bounds(probability, expected):
    variation = TextVariation(random.Random(0))
    assert {variation.maybe(probability) for _ in range(50)} == expected


def test_maybe_is_close_to_its_probability():
    variation = TextVariation(random.Random(0))
    share = sum(variation.maybe(0.3) for _ in range(2000)) / 2000
    assert share == pytest.approx(0.3, abs=0.05)


def test_shuffled_keeps_the_items_and_the_input():
    items = (1, 2, 3, 4)
    result = TextVariation(random.Random(0)).shuffled(items)
    assert sorted(result) == [1, 2, 3, 4] and items == (1, 2, 3, 4)


def test_invalid_arguments_are_rejected():
    variation = TextVariation(random.Random(0))
    with pytest.raises(ValueError, match="empty"):
        variation.pick([])
    for probability in (-0.1, 1.5):
        with pytest.raises(ValueError, match="probability"):
            variation.maybe(probability)


def test_document_styles_can_be_restricted():
    allowed = (HeadingStyle.ARABIC, HeadingStyle.PLAIN)
    styles = {TextVariation.for_document(seed, allowed).style for seed in range(200)}
    assert styles == set(allowed)


def test_restricting_to_all_styles_draws_as_the_default():
    for seed in range(20):
        default = TextVariation.for_document(seed)
        explicit = TextVariation.for_document(seed, tuple(HeadingStyle))
        assert default.style == explicit.style
        assert default.rng.random() == explicit.rng.random()


def test_empty_styles_are_rejected():
    with pytest.raises(ValueError, match="styles"):
        TextVariation.for_document(0, ())
