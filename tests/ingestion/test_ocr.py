"""OCR engine interface and registry, checked with a fake engine."""

import numpy as np
import pytest

from actadoc.ingestion import _ocr
from actadoc.ingestion._ocr import OcrEngine, available_engines, get_engine, register_engine


class FakeEngine(OcrEngine):
    """Return the shape of the page, so that tests can check what it received."""

    def __init__(self, prefix=""):
        self.prefix = prefix

    @property
    def version(self):
        return "fake 1.0"

    def _recognize(self, image):
        return f"{self.prefix}{image.shape[0]}x{image.shape[1]}"


@pytest.fixture
def registry(monkeypatch):
    """Isolate the global registry, so that test engines do not leak."""
    monkeypatch.setattr(_ocr, "_REGISTRY", dict(_ocr._REGISTRY))
    register_engine("fake")(FakeEngine)
    return _ocr._REGISTRY


def page(height=4, width=3):
    return np.full((height, width), 255, dtype=np.uint8)


def test_engine_is_created_by_name_with_options(registry):
    engine = get_engine("fake", prefix="page ")
    assert isinstance(engine, FakeEngine)
    assert engine.name == "fake"
    assert engine.recognize(page()) == "page 4x3"
    assert engine.version == "fake 1.0"


def test_available_engines_are_sorted(registry):
    register_engine("another")(type("Another", (FakeEngine,), {}))
    names = available_engines()
    assert names == sorted(names)
    assert {"fake", "another"} <= set(names)


def test_unknown_engine_lists_the_available_ones(registry):
    with pytest.raises(ValueError, match="no OCR engine 'nope'; available: .*fake"):
        get_engine("nope")


def test_name_cannot_be_registered_twice(registry):
    with pytest.raises(ValueError, match="already registered"):
        register_engine("fake")(FakeEngine)


def test_registry_isolation_does_not_leak():
    assert "fake" not in available_engines()


@pytest.mark.parametrize(
    "image",
    [
        np.zeros((4, 3), dtype=np.float64),  # wrong type
        np.zeros((4, 3, 3), dtype=np.uint8),  # colour image
        np.zeros(4, dtype=np.uint8),  # one dimension
        [[0, 255]],  # not an array
    ],
)
def test_invalid_images_are_rejected(registry, image):
    with pytest.raises(ValueError, match="2-D numpy array of uint8"):
        get_engine("fake").recognize(image)


def test_empty_image_is_rejected(registry):
    with pytest.raises(ValueError, match="empty"):
        get_engine("fake").recognize(np.zeros((0, 3), dtype=np.uint8))


def test_engine_without_implementation_cannot_be_created():
    with pytest.raises(TypeError):
        OcrEngine()
