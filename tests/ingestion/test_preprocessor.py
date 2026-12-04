"""Preprocessing pipeline: typed steps applied in order."""

import numpy as np
import pytest
from pydantic import ValidationError

from actadoc.ingestion._preprocess import adaptive_binarize, deskew, median_denoise, otsu_binarize
from actadoc.ingestion._preprocessor import (
    STEPS,
    AdaptiveBinarize,
    Deskew,
    MedianDenoise,
    OtsuBinarize,
    Preprocessor,
)


def noisy_page(seed=0):
    rng = np.random.default_rng(seed)
    page = np.full((80, 120), 230, dtype=np.uint8)
    for top in range(10, 70, 15):
        page[top : top + 3, 10:110] = 30
    noise = rng.integers(-40, 40, page.shape)
    return np.clip(page.astype(int) + noise, 0, 255).astype(np.uint8)


def test_no_step_returns_a_copy():
    page = noisy_page()
    result = Preprocessor()(page)
    assert np.array_equal(result, page) and result is not page


@pytest.mark.parametrize(
    ("step", "function"),
    [
        (MedianDenoise(kernel=5), lambda p: median_denoise(p, 5)),
        (OtsuBinarize(), otsu_binarize),
        (AdaptiveBinarize(block_size=21, offset=5), lambda p: adaptive_binarize(p, 21, 5)),
        (Deskew(max_angle=2), lambda p: deskew(p, 2)),
    ],
    ids=lambda x: getattr(x, "name", ""),
)
def test_each_step_applies_its_function(step, function):
    page = noisy_page()
    assert np.array_equal(Preprocessor(steps=(step,))(page), function(page))


def test_steps_are_applied_in_order():
    page = noisy_page()
    expected = otsu_binarize(median_denoise(page, 3))
    assert np.array_equal(Preprocessor.from_label("median+otsu")(page), expected)


@pytest.mark.parametrize("label", ["none", "deskew", "deskew+median+adaptive", "median+otsu"])
def test_label_round_trip(label):
    assert Preprocessor.from_label(label).label == label


def test_steps_are_rebuilt_from_json():
    preprocessor = Preprocessor(steps=(Deskew(max_angle=3), AdaptiveBinarize(block_size=31)))
    assert Preprocessor.model_validate_json(preprocessor.model_dump_json()) == preprocessor


def test_every_step_name_is_known():
    assert set(STEPS) == {"deskew", "median", "otsu", "adaptive"}


def test_unknown_step_lists_the_available_ones():
    with pytest.raises(ValueError, match="unknown preprocessing step sharpen; available: deskew"):
        Preprocessor.from_label("deskew+sharpen")


@pytest.mark.parametrize(
    ("label", "message"),
    [
        ("deskew+deskew", "appears twice"),
        ("otsu+adaptive", "only one binarization"),
        ("otsu+deskew", "must be the last step"),
    ],
)
def test_invalid_orders_are_rejected(label, message):
    with pytest.raises(ValidationError, match=message):
        Preprocessor.from_label(label)


@pytest.mark.parametrize(
    "build",
    [
        lambda: MedianDenoise(kernel=4),
        lambda: AdaptiveBinarize(block_size=1),
        lambda: Deskew(max_angle=0),
        lambda: Deskew(max_angle=60),
        lambda: OtsuBinarize(threshold=128),
    ],
)
def test_invalid_settings_are_rejected(build):
    with pytest.raises(ValidationError):
        build()


def test_invalid_image_is_rejected():
    with pytest.raises(ValueError, match="2-D numpy array"):
        Preprocessor()(np.zeros((3, 3, 3), dtype=np.uint8))
