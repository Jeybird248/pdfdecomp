"""Isolates all Docling imports behind a clean interface.

Every other module should call functions here instead of importing docling directly.
This makes it easy to adapt if the Docling API changes.
"""

from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path
from typing import Any

from pdfdecomp.config import OcrMode, PdfdecompConfig
from pdfdecomp.exceptions import ConversionError

logger = logging.getLogger(__name__)

# Default artifacts path — explicit pass-through for Docling issue #2555 workaround
_ARTIFACTS_PATH = os.environ.get("DOCLING_ARTIFACTS_PATH")


def build_converter(config: PdfdecompConfig) -> Any:
    """Construct a Docling DocumentConverter with the given config."""
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    ocr_options = _build_ocr_options(config)

    pipeline_kwargs: dict[str, Any] = {
        "do_ocr": True,
        "do_table_structure": config.tables,
        "ocr_options": ocr_options,
        "images_scale": config.images_scale,
        "generate_page_images": config.export_page_images,
        "generate_picture_images": True,  # always on for visual asset extraction
    }

    if config.mode == OcrMode.FORCE_OCR:
        pipeline_kwargs["force_full_page_ocr"] = True

    # Docling issue #2555: always pass artifacts_path explicitly
    if _ARTIFACTS_PATH:
        pipeline_kwargs["artifacts_path"] = _ARTIFACTS_PATH

    pipeline_options = PdfPipelineOptions(**pipeline_kwargs)

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        }
    )


def _build_ocr_options(config: PdfdecompConfig) -> Any:
    """Select the best available OCR engine."""
    if shutil.which("tesseract"):
        logger.info("Using TesseractCliOcrOptions (tesseract found on PATH)")
        from docling.datamodel.pipeline_options import TesseractCliOcrOptions
        return TesseractCliOcrOptions(lang=config.ocr_lang)

    # Fallback to EasyOCR (bundled with docling, no system dep)
    try:
        from docling.datamodel.pipeline_options import EasyOcrOptions
        logger.info("Using EasyOcrOptions (tesseract not found)")
        return EasyOcrOptions(lang=config.ocr_lang)
    except ImportError:
        pass

    # Last resort: default options
    logger.warning("No specific OCR backend found; using Docling defaults")
    from docling.datamodel.pipeline_options import OcrOptions
    return OcrOptions()


def convert_pdf(converter: Any, path: Path, config: PdfdecompConfig) -> Any:
    """Run the Docling converter on a single PDF."""
    try:
        result = converter.convert(path)
    except Exception as e:
        raise ConversionError(f"Docling conversion failed: {e}") from e

    # Check status
    status = getattr(result, "status", None)
    if status is not None:
        status_name = getattr(status, "name", str(status))
        if status_name == "FAILURE":
            raise ConversionError(f"Docling reported FAILURE for {path.name}")
        if status_name == "PARTIAL_SUCCESS":
            logger.warning("Docling reported PARTIAL_SUCCESS for %s", path.name)

    return result


def export_markdown(doc: Any) -> str:
    """Export Docling document as Markdown."""
    return doc.export_to_markdown()


def export_text(doc: Any) -> str:
    """Export Docling document as plain text."""
    return doc.export_to_text()


def export_docling_json(doc: Any) -> dict:
    """Export Docling document as its native JSON representation."""
    return doc.export_to_dict()
