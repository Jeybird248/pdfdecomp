"""Diagnostics, timing, and debug artifact generation."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from pdfdecomp.config import PdfdecompConfig
from pdfdecomp.pipeline import StageTimings
from pdfdecomp.recovery import QualityAssessment

logger = logging.getLogger(__name__)


def build_diagnostics(
    timings: StageTimings,
    assessment: QualityAssessment,
    warnings: list[str],
) -> dict:
    """Build the diagnostics section for the manifest."""
    return {
        "stage_timings": timings.stages,
        "recovery_attempted": assessment.needs_recovery,
        "recovery_reason": assessment.reason,
        "warnings": warnings,
    }


def write_diagnostics(diagnostics: dict, debug_dir: Path) -> None:
    """Write diagnostics to the debug directory."""
    import orjson
    (debug_dir / "metrics.json").write_bytes(
        orjson.dumps(diagnostics, option=orjson.OPT_INDENT_2)
    )


def write_debug_overlays(doc: Any, config: PdfdecompConfig, debug_dir: Path) -> None:
    """Draw bounding box overlays on page images for visual debugging."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        logger.warning("Pillow not available for debug overlays")
        return

    from pdfdecomp.coordinates import from_docling_bbox, to_pixels
    from pdfdecomp.taxonomy import classify

    # Color map by component type
    colors = {
        "section_header": "#FFD700",  # gold
        "paragraph": "#32CD32",       # lime green
        "list_item": "#32CD32",
        "caption": "#FF69B4",         # hot pink
        "footnote": "#808080",        # gray
        "picture": "#FF4444",         # red
        "table": "#4444FF",           # blue
        "unknown": "#AAAAAA",         # light gray
    }

    for page_no in sorted(doc.pages.keys()):
        page = doc.pages[page_no]
        if not hasattr(page, "image") or page.image is None:
            continue

        try:
            pil_img = page.image.pil_image
        except Exception:
            continue
        if pil_img is None:
            continue

        img = pil_img.copy()
        draw = ImageDraw.Draw(img)
        page_w, page_h = page.size.width, page.size.height

        for item, _level in doc.iterate_items():
            if not hasattr(item, "prov") or not item.prov:
                continue

            prov = item.prov[0]
            if prov.page_no != page_no:
                continue

            label_str = ""
            if hasattr(item, "label"):
                label_val = item.label
                label_str = label_val.value if hasattr(label_val, "value") else str(label_val)

            comp_type = classify(label_str)
            color = colors.get(comp_type.value, "#AAAAAA")

            bbox = from_docling_bbox(prov.bbox, page_h)
            bbox_px = to_pixels(bbox, page_w, page_h, img.width, img.height)

            draw.rectangle(
                [bbox_px.x0, bbox_px.y0, bbox_px.x1, bbox_px.y1],
                outline=color,
                width=2,
            )
            draw.text(
                (bbox_px.x0, max(0, bbox_px.y0 - 12)),
                f"{comp_type.value}",
                fill=color,
            )

        out_path = debug_dir / f"annotated-page-{page_no + 1:04d}.png"
        img.save(str(out_path))
        logger.debug("Wrote debug overlay: %s", out_path)
