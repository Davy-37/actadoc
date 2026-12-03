"""Routing rule: text layer or OCR."""

import pytest
from pydantic import ValidationError

from actadoc.ingestion._routing import (
    MIN_NATIVE_CHARS,
    RoutedPage,
    TextSource,
    count_visible_chars,
    route_page,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("", 0), (" \t\r\n ", 0), ("Loyer : 850 €", 10), ("a\nb", 2)],
)
def test_count_visible_chars_ignores_whitespace(text, expected):
    assert count_visible_chars(text) == expected


def test_empty_text_layer_goes_to_ocr():
    assert route_page("") is TextSource.OCR


def test_full_text_layer_is_native():
    assert (
        route_page("Le présent contrat est conclu entre les soussignés. " * 5) is TextSource.NATIVE
    )


@pytest.mark.parametrize(
    ("visible", "expected"),
    [(MIN_NATIVE_CHARS - 1, TextSource.OCR), (MIN_NATIVE_CHARS, TextSource.NATIVE)],
)
def test_threshold_is_inclusive(visible, expected):
    text = " ".join("x" * visible)  # spaces between characters are not counted
    assert route_page(text) is expected


def test_custom_threshold():
    assert route_page("Page 1", min_chars=5) is TextSource.NATIVE
    assert route_page("Page 1", min_chars=6) is TextSource.OCR


@pytest.mark.parametrize("min_chars", [0, -3])
def test_threshold_below_one_is_rejected(min_chars):
    with pytest.raises(ValueError, match="min_chars"):
        route_page("text", min_chars=min_chars)


def test_routed_page_is_immutable():
    page = RoutedPage(number=1, source=TextSource.OCR, text_layer="")
    with pytest.raises(ValidationError):
        page.number = 2


@pytest.mark.parametrize("number", [0, -1])
def test_page_numbers_start_at_one(number):
    with pytest.raises(ValidationError):
        RoutedPage(number=number, source=TextSource.OCR, text_layer="")


def test_routed_page_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        RoutedPage(number=1, source="native", text_layer="x", confidence=1.0)
