"""Scanned/low-quality detection and OCR recovery strategies."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pdfdecomp.config import OcrMode, PdfdecompConfig
from pdfdecomp.exceptions import RecoveryError

logger = logging.getLogger(__name__)

CHARS_PER_PAGE_THRESHOLD = 50


@dataclass
class QualityAssessment:
    total_text_chars: int
    page_count: int
    chars_per_page: float
    needs_recovery: bool
    reason: str | None = None


def assess_quality(doc: Any) -> QualityAssessment:
    """Assess text extraction quality after initial Docling conversion."""
    total_chars = 0
    for item, _level in doc.iterate_items():
        if hasattr(item, "text") and item.text:
            total_chars += len(item.text)

    page_count = max(len(doc.pages), 1)
    cpp = total_chars / page_count

    needs_recovery = cpp < CHARS_PER_PAGE_THRESHOLD
    reason = None
    if needs_recovery:
        reason = f"Low text density: {cpp:.1f} chars/page (threshold: {CHARS_PER_PAGE_THRESHOLD})"

    return QualityAssessment(
        total_text_chars=total_chars,
        page_count=page_count,
        chars_per_page=cpp,
        needs_recovery=needs_recovery,
        reason=reason,
    )


def attempt_recovery(
    original_path: Path,
    config: PdfdecompConfig,
    initial_assessment: QualityAssessment,
) -> Any | None:
    """Try progressively more aggressive OCR strategies.

    Returns a new ConversionResult if recovery improved quality, else None.
    """
    from pdfdecomp.docling_adapter import build_converter, convert_pdf

    # Strategy 1: Force full-page OCR
    logger.info("Recovery strategy 1: force full-page OCR")
    forced_config = config.model_copy(update={"mode": OcrMode.FORCE_OCR})
    try:
        converter = build_converter(forced_config)
        conv_result = convert_pdf(converter, original_path, forced_config)
        new_assessment = assess_quality(conv_result.document)
        if not new_assessment.needs_recovery:
            logger.info(
                "Force-OCR recovery succeeded: %.1f → %.1f chars/page",
                initial_assessment.chars_per_page, new_assessment.chars_per_page,
            )
            return conv_result
        if new_assessment.chars_per_page > initial_assessment.chars_per_page * 1.5:
            logger.info(
                "Force-OCR improved but still below threshold: %.1f → %.1f chars/page",
                initial_assessment.chars_per_page, new_assessment.chars_per_page,
            )
            return conv_result
    except Exception as e:
        logger.warning("Force-OCR recovery failed: %s", e)

    # Strategy 2: OCRmyPDF preprocessing + re-run Docling
    if config.mode == OcrMode.OCRMYPDF or config.mode == OcrMode.AUTO:
        try:
            import ocrmypdf
        except ImportError:
            logger.info("ocrmypdf not installed; skipping fallback strategy")
            return None

        logger.info("Recovery strategy 2: OCRmyPDF preprocessing")
        ocr_pdf_path = original_path.parent / f"{original_path.stem}_ocrmypdf.pdf"
        try:
            exit_code = ocrmypdf.ocr(
                str(original_path),
                str(ocr_pdf_path),
                language="+".join(config.ocr_lang),
                force_ocr=True,
                deskew=True,
                rotate_pages=True,
            )
            if exit_code == ocrmypdf.ExitCode.ok:
                converter = build_converter(config)
                conv_result = convert_pdf(converter, ocr_pdf_path, config)
                new_assessment = assess_quality(conv_result.document)
                logger.info(
                    "OCRmyPDF recovery: %.1f → %.1f chars/page",
                    initial_assessment.chars_per_page, new_assessment.chars_per_page,
                )
                return conv_result
        except Exception as e:
            logger.warning("OCRmyPDF recovery failed: %s", e)
        finally:
            # Clean up intermediate file
            if ocr_pdf_path.exists():
                ocr_pdf_path.unlink(missing_ok=True)

    return None
