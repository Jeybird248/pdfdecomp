"""Project-specific exception hierarchy."""


class PdfdecompError(Exception):
    """Base exception for all pdfdecomp errors."""


class ConversionError(PdfdecompError):
    """Raised when Docling conversion fails or produces unusable output."""


class RecoveryError(PdfdecompError):
    """Raised when all OCR recovery strategies are exhausted."""


class AssetError(PdfdecompError):
    """Raised when visual asset extraction fails."""


class ManifestError(PdfdecompError):
    """Raised when manifest construction or serialization fails."""
