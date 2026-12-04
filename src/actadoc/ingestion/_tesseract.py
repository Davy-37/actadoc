"""Tesseract OCR engine, through pytesseract (adapter)."""

from __future__ import annotations

from actadoc.ingestion._ocr import Image, OcrEngine, OcrUnavailableError, register_engine

_INSTALL_HINT = (
    "install Tesseract and its French data: `apt install tesseract-ocr tesseract-ocr-fra` "
    "(Debian/Ubuntu) or `brew install tesseract tesseract-lang` (macOS)"
)


@register_engine("tesseract")
class TesseractEngine(OcrEngine):
    """OCR with the Tesseract binary, called through pytesseract.

    The binary and the language data are checked when the engine is
    created, so that a missing installation fails before any page is read.

    Parameters
    ----------
    lang : str, default="fra"
        Tesseract language code; ``"fra+eng"`` combines languages.
    psm : int, default=3
        Page segmentation mode, ``0`` to ``13``. ``3`` (Tesseract's default)
        analyses the page layout; ``6`` reads the page as one block of text.

    Raises
    ------
    ValueError
        If ``psm`` is out of range.
    OcrUnavailableError
        If the Tesseract binary or a requested language is not installed.

    Examples
    --------
    >>> from actadoc.ingestion import get_engine
    >>> engine = get_engine("tesseract", lang="fra")  # doctest: +SKIP
    >>> engine.version  # doctest: +SKIP
    '5.3.4 (lang=fra, psm=3)'
    """

    def __init__(self, lang: str = "fra", psm: int = 3) -> None:
        import pytesseract

        if not 0 <= psm <= 13:
            raise ValueError(f"psm must be between 0 and 13, got {psm}")
        try:
            self._tesseract_version = str(pytesseract.get_tesseract_version())
            installed = set(pytesseract.get_languages())
        except pytesseract.TesseractNotFoundError as error:
            raise OcrUnavailableError(f"Tesseract was not found; {_INSTALL_HINT}") from error
        missing = sorted(set(lang.split("+")) - installed)
        if missing:
            raise OcrUnavailableError(
                f"Tesseract language data missing: {', '.join(missing)} "
                f"(installed: {', '.join(sorted(installed)) or 'none'}); {_INSTALL_HINT}"
            )
        self.lang = lang
        self.psm = psm

    @property
    def version(self) -> str:
        """Tesseract version, language and segmentation mode."""
        return f"{self._tesseract_version} (lang={self.lang}, psm={self.psm})"

    def _recognize(self, image: Image) -> str:
        """Run Tesseract on one grayscale page.

        Parameters
        ----------
        image : numpy.ndarray
            Non-empty 2-D ``uint8`` array.

        Returns
        -------
        str
            Recognized text.

        Raises
        ------
        OcrUnavailableError
            If Tesseract fails on the page.
        """
        import pytesseract
        from PIL import Image as PILImage

        try:
            text: str = pytesseract.image_to_string(
                PILImage.fromarray(image), lang=self.lang, config=f"--psm {self.psm}"
            )
        except pytesseract.TesseractError as error:
            raise OcrUnavailableError(f"Tesseract failed: {error}") from error
        return text
