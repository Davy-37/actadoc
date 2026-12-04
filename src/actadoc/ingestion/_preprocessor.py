"""Preprocessing pipeline: typed steps applied in order to a scanned page."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from actadoc.ingestion._ocr import Image
from actadoc.ingestion._preprocess import (
    _check,
    adaptive_binarize,
    deskew,
    median_denoise,
    otsu_binarize,
)


def _odd_at_least_three(value: int) -> int:
    """Check that a kernel or block size is an odd number ``>= 3``."""
    if value < 3 or value % 2 == 0:
        raise ValueError(f"must be an odd number >= 3, got {value}")
    return value


class _Step(BaseModel):
    """Common configuration of preprocessing steps (frozen, no extra field)."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Deskew(_Step):
    """Straighten the page, see :func:`deskew`.

    Parameters
    ----------
    max_angle : float, default=5.0
        Largest rotation searched, in degrees, ``0 < max_angle <= 45``.
    """

    name: Literal["deskew"] = "deskew"
    max_angle: float = Field(default=5.0, gt=0, le=45)

    def apply(self, image: Image) -> Image:
        """Apply this step to a page."""
        return deskew(image, self.max_angle)


class MedianDenoise(_Step):
    """Median filter, see :func:`median_denoise`.

    Parameters
    ----------
    kernel : int, default=3
        Odd kernel size, ``>= 3``.
    """

    name: Literal["median"] = "median"
    kernel: int = 3

    _check_kernel = field_validator("kernel")(_odd_at_least_three)

    def apply(self, image: Image) -> Image:
        """Apply this step to a page."""
        return median_denoise(image, self.kernel)


class OtsuBinarize(_Step):
    """Single-threshold binarization, see :func:`otsu_binarize`."""

    name: Literal["otsu"] = "otsu"

    def apply(self, image: Image) -> Image:
        """Apply this step to a page."""
        return otsu_binarize(image)


class AdaptiveBinarize(_Step):
    """Local-threshold binarization, see :func:`adaptive_binarize`.

    Parameters
    ----------
    block_size : int, default=51
        Odd neighbourhood size in pixels, ``>= 3``.
    offset : float, default=15.0
        Gray levels subtracted from the local mean.
    """

    name: Literal["adaptive"] = "adaptive"
    block_size: int = 51
    offset: float = 15.0

    _check_block_size = field_validator("block_size")(_odd_at_least_three)

    def apply(self, image: Image) -> Image:
        """Apply this step to a page."""
        return adaptive_binarize(image, self.block_size, self.offset)


Step = Annotated[
    Deskew | MedianDenoise | OtsuBinarize | AdaptiveBinarize, Field(discriminator="name")
]
"""One preprocessing step, identified by its ``name``."""

STEPS: dict[str, type[_Step]] = {
    "deskew": Deskew,
    "median": MedianDenoise,
    "otsu": OtsuBinarize,
    "adaptive": AdaptiveBinarize,
}
"""Step classes by name, as used in labels such as ``"deskew+median+adaptive"``."""

_BINARIZATIONS = {"otsu", "adaptive"}


class Preprocessor(BaseModel):
    """Steps applied in order to a scanned page before OCR.

    Parameters
    ----------
    steps : tuple of Step, default=()
        Steps in order; an empty tuple leaves the page unchanged.

    Raises
    ------
    pydantic.ValidationError
        If a step appears twice, if there is more than one binarization, or
        if a binarization is not the last step (a later step would bring
        back gray levels).

    Examples
    --------
    >>> preprocessor = Preprocessor.from_label("deskew+median+adaptive")
    >>> preprocessor.label
    'deskew+median+adaptive'
    >>> Preprocessor().label
    'none'
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    steps: tuple[Step, ...] = ()

    @model_validator(mode="after")
    def _check_order(self) -> Preprocessor:
        """Check duplicates and the position of the binarization."""
        names = [step.name for step in self.steps]
        if len(set(names)) != len(names):
            raise ValueError(f"a step appears twice: {'+'.join(names)}")
        binarizations = [i for i, name in enumerate(names) if name in _BINARIZATIONS]
        if len(binarizations) > 1:
            raise ValueError("only one binarization step is allowed")
        if binarizations and binarizations[0] != len(names) - 1:
            raise ValueError("the binarization must be the last step")
        return self

    @classmethod
    def from_label(cls, label: str) -> Preprocessor:
        """Build a preprocessor from step names joined by ``+``, with default settings.

        Parameters
        ----------
        label : str
            ``"none"`` for no step, or names from :data:`STEPS` joined by
            ``+``, e.g. ``"deskew+otsu"``.

        Returns
        -------
        Preprocessor
            Steps with their default settings.

        Raises
        ------
        ValueError
            If a name is unknown or the order is invalid.
        """
        if label.strip() == "none":
            return cls()
        names = [name.strip() for name in label.split("+")]
        unknown = [name for name in names if name not in STEPS]
        if unknown:
            raise ValueError(
                f"unknown preprocessing step {', '.join(unknown)}; "
                f"available: {', '.join(STEPS)} (or 'none')"
            )
        return cls.model_validate({"steps": [{"name": name} for name in names]})

    @property
    def label(self) -> str:
        """Step names joined by ``+``, or ``"none"``; settings are not included."""
        return "+".join(step.name for step in self.steps) or "none"

    def __call__(self, image: Image) -> Image:
        """Apply every step to a page.

        Parameters
        ----------
        image : numpy.ndarray
            Grayscale page, 2-D ``uint8``.

        Returns
        -------
        numpy.ndarray
            Preprocessed page, same shape. A copy of ``image`` if there is
            no step.

        Raises
        ------
        ValueError
            If ``image`` is not a non-empty 2-D ``uint8`` array.
        """
        _check(image)
        result = image.copy()
        for step in self.steps:
            result = step.apply(result)
        return result
