"""Image preprocessing of scanned pages before OCR: pure functions on grayscale pages."""

from __future__ import annotations

import cv2
import numpy as np

from actadoc.ingestion._ocr import Image

WHITE = 255

_SEARCH_WIDTH = 800  # pixels: the skew is searched on a reduced copy of the page


def _check(image: Image) -> None:
    """Raise ``ValueError`` unless ``image`` is a non-empty 2-D ``uint8`` array."""
    if not isinstance(image, np.ndarray) or image.ndim != 2 or image.dtype != np.uint8:
        raise ValueError("image must be a 2-D numpy array of uint8 (grayscale page)")
    if image.size == 0:
        raise ValueError("image is empty")


def _rotate(image: Image, angle: float, fill: int = WHITE) -> Image:
    """Rotate counter-clockwise by ``angle`` degrees around the centre, corners set to ``fill``."""
    height, width = image.shape
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    rotated = cv2.warpAffine(
        image, matrix, (width, height), flags=cv2.INTER_LINEAR, borderValue=fill
    )
    return np.asarray(rotated, dtype=np.uint8)


def _profile_sharpness(ink: Image, angle: float) -> float:
    """Score how well text lines align with rows after rotating by ``angle``.

    Aligned lines give rows that are either full of ink or empty, so the
    differences between neighbouring row sums are large.
    """
    rows = _rotate(ink, angle, fill=0).sum(axis=1, dtype=np.float64)  # 0: no ink in corners
    return float(np.sum(np.diff(rows) ** 2))


def estimate_skew(image: Image, max_angle: float = 5.0) -> float:
    """Estimate the rotation of a scanned page, by projection profile.

    The page is reduced, its ink separated with Otsu's threshold, then
    rotated by candidate angles: the angle that gives the sharpest
    horizontal profile (text lines aligned with rows) is kept. The search
    runs every 0.5 degree, then every 0.05 degree around the best one.

    Parameters
    ----------
    image : numpy.ndarray
        Grayscale page, 2-D ``uint8``, dark text on a light background.
    max_angle : float, default=5.0
        Largest rotation searched, in degrees, either direction; ``> 0``.

    Returns
    -------
    float
        Estimated rotation of the page in degrees, counter-clockwise, as
        passed to a rotation that produced it; ``0.0`` for a blank page.

    Raises
    ------
    ValueError
        If ``image`` is not a non-empty 2-D ``uint8`` array, or
        ``max_angle`` is not positive.
    """
    _check(image)
    if max_angle <= 0:
        raise ValueError(f"max_angle must be positive, got {max_angle}")
    height, width = image.shape
    scale = min(1.0, _SEARCH_WIDTH / width)
    small = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))))
    _, mask = cv2.threshold(small, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ink = np.asarray(mask, dtype=np.uint8)  # 1 for ink, 0 for paper
    if not ink.any():
        return 0.0

    def best(candidates: np.ndarray) -> float:
        scores = [_profile_sharpness(ink, float(a)) for a in candidates]
        return float(candidates[int(np.argmax(scores))])

    coarse = best(np.arange(-max_angle, max_angle + 1e-9, 0.5))
    fine = best(np.arange(coarse - 0.5, coarse + 0.5 + 1e-9, 0.05))
    correction = float(np.clip(fine, -max_angle, max_angle))
    return round(-correction, 2) + 0.0  # + 0.0 turns -0.0 into 0.0


def deskew(image: Image, max_angle: float = 5.0) -> Image:
    """Straighten a scanned page.

    Parameters
    ----------
    image : numpy.ndarray
        Grayscale page, 2-D ``uint8``.
    max_angle : float, default=5.0
        Largest rotation searched, see :func:`estimate_skew`.

    Returns
    -------
    numpy.ndarray
        Page rotated by the opposite of the estimated skew, same shape,
        corners filled with white. Returned unchanged (a copy) if no skew
        is found.

    Raises
    ------
    ValueError
        If ``image`` is not a non-empty 2-D ``uint8`` array, or
        ``max_angle`` is not positive.
    """
    angle = estimate_skew(image, max_angle)
    if angle == 0.0:
        return image.copy()
    return _rotate(image, -angle)
