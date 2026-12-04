"""OCR engine interface and registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any, ClassVar

import numpy as np
import numpy.typing as npt

Image = npt.NDArray[np.uint8]
"""Grayscale page image: 2-D array of ``uint8``, 0 is black and 255 white."""


class OcrUnavailableError(RuntimeError):
    """Raised when an OCR engine cannot run, e.g. a missing binary or language."""


class OcrEngine(ABC):
    """Base class of every OCR engine.

    :meth:`recognize` checks the image and calls :meth:`_recognize`, the only
    method a new engine implements, with :attr:`version`. Engines are created
    by name with :func:`get_engine` after registration with
    :func:`register_engine`.

    Attributes
    ----------
    name : str
        Name under which the engine is registered, set by
        :func:`register_engine`.
    """

    name: ClassVar[str]

    def recognize(self, image: Image) -> str:
        r"""Return the text of one page image.

        Parameters
        ----------
        image : numpy.ndarray
            Grayscale page, 2-D array of ``uint8``.

        Returns
        -------
        str
            Recognized text, lines separated by ``\n``.

        Raises
        ------
        ValueError
            If ``image`` is not a non-empty 2-D ``uint8`` array.
        OcrUnavailableError
            If the engine cannot run.
        """
        if not isinstance(image, np.ndarray) or image.ndim != 2 or image.dtype != np.uint8:
            raise ValueError("image must be a 2-D numpy array of uint8 (grayscale page)")
        if image.size == 0:
            raise ValueError("image is empty")
        return self._recognize(image)

    @property
    @abstractmethod
    def version(self) -> str:
        """Version of the engine and its models, reported with every measurement."""

    @abstractmethod
    def _recognize(self, image: Image) -> str:
        """Recognize the text of a checked grayscale page.

        Parameters
        ----------
        image : numpy.ndarray
            Non-empty 2-D ``uint8`` array.

        Returns
        -------
        str
            Recognized text.
        """


_REGISTRY: dict[str, type[OcrEngine]] = {}


def register_engine(name: str) -> Callable[[type[OcrEngine]], type[OcrEngine]]:
    """Register an OCR engine class under a name (class decorator).

    Parameters
    ----------
    name : str
        Name used by :func:`get_engine`, e.g. ``"tesseract"``.

    Returns
    -------
    callable
        Decorator that registers the class and returns it unchanged.

    Raises
    ------
    ValueError
        If an engine is already registered under ``name``.
    """

    def decorator(cls: type[OcrEngine]) -> type[OcrEngine]:
        if name in _REGISTRY:
            raise ValueError(f"an OCR engine is already registered as {name!r}")
        cls.name = name
        _REGISTRY[name] = cls
        return cls

    return decorator


def available_engines() -> list[str]:
    """Return the names of the registered OCR engines, sorted.

    Returns
    -------
    list of str
        Registered names.
    """
    return sorted(_REGISTRY)


def get_engine(name: str, **options: Any) -> OcrEngine:
    """Create an OCR engine by name.

    Parameters
    ----------
    name : str
        Registered name, see :func:`available_engines`.
    **options
        Passed to the engine constructor, e.g. ``lang="fra"``.

    Returns
    -------
    OcrEngine
        New engine instance.

    Raises
    ------
    ValueError
        If no engine is registered under ``name``.
    """
    try:
        cls = _REGISTRY[name]
    except KeyError:
        available = ", ".join(available_engines()) or "none"
        raise ValueError(f"no OCR engine {name!r}; available: {available}") from None
    return cls(**options)
