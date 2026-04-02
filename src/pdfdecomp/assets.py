"""Visual asset materialization — page images and component crops."""

from __future__ import annotations

import logging
from typing import Any

from PIL import Image

from pdfdecomp.config import PdfdecompConfig
from pdfdecomp.coordinates import BBox, clamp_bbox, from_docling_bbox, pad_bbox, to_pixels
from pdfdecomp.taxonomy import classify, is_visual

logger = logging.getLogger(__name__)


def materialize_assets(doc: Any, config: PdfdecompConfig) -> dict[str, str]:
    """Extract page images and visual component crops.

    Returns a dict mapping asset keys to relative paths (relative to output_dir).
    Keys are either "page-NNNN" for page images or "cmp-NNNNNN" for component crops.
    """
    asset_paths: dict[str, str] = {}
    pages_dir = config.output_dir / "assets" / "pages"
    visuals_dir = config.output_dir / "assets" / "visuals"
    tables_dir = config.output_dir / "assets" / "tables"

    # Collect page images for later cropping
    page_images: dict[int, Image.Image] = {}
    page_sizes: dict[int, tuple[float, float]] = {}

    for page_no in sorted(doc.pages.keys()):
        page = doc.pages[page_no]
        page_sizes[page_no] = (page.size.width, page.size.height)

        if config.export_page_images and hasattr(page, "image") and page.image is not None:
            try:
                pil_img = page.image.pil_image
                if pil_img is not None:
                    pages_dir.mkdir(parents=True, exist_ok=True)
                    rel_path = f"assets/pages/page-{page_no + 1:04d}.png"
                    pil_img.save(config.output_dir / rel_path)
                    asset_paths[f"page-{page_no + 1:04d}"] = rel_path
                    page_images[page_no] = pil_img
            except Exception as e:
                logger.warning("Failed to save page image for page %d: %s", page_no, e)

    # Iterate visual components and extract crops.
    # ID assignment rule: seq increments only for items with prov.
    # This must match the counting in manifest.py and chunking.py.
    seq = 0
    for item, _level in doc.iterate_items():
        if not hasattr(item, "prov") or not item.prov:
            continue

        prov = item.prov[0]
        page_no = prov.page_no
        comp_id = f"cmp-{seq + 1:06d}"
        seq += 1

        label_str = ""
        if hasattr(item, "label"):
            label_val = item.label
            label_str = label_val.value if hasattr(label_val, "value") else str(label_val)

        comp_type = classify(label_str)

        if not is_visual(comp_type):
            continue

        if page_no not in page_sizes:
            continue

        page_w, page_h = page_sizes[page_no]

        # Try Docling's generated image first
        crop_img = None
        try:
            crop_img = item.get_image(doc)
        except Exception:
            pass

        if crop_img is None and page_no in page_images:
            # Fall back to manual page crop
            try:
                bbox = from_docling_bbox(prov.bbox, page_h)
                bbox = clamp_bbox(bbox, page_w, page_h)
                if bbox.area < 1.0:
                    continue

                bbox_padded = pad_bbox(bbox, page_w, page_h)
                page_img = page_images[page_no]
                bbox_px = to_pixels(
                    bbox_padded, page_w, page_h,
                    page_img.width, page_img.height,
                )
                crop_img = page_img.crop((
                    int(bbox_px.x0), int(bbox_px.y0),
                    int(bbox_px.x1), int(bbox_px.y1),
                ))
            except Exception as e:
                logger.warning("Failed to crop %s from page %d: %s", comp_id, page_no, e)

        if crop_img is not None:
            try:
                if comp_type.value == "table":
                    out_dir = tables_dir
                    rel_path = f"assets/tables/{comp_id}.png"
                else:
                    out_dir = visuals_dir
                    rel_path = f"assets/visuals/{comp_id}.png"

                out_dir.mkdir(parents=True, exist_ok=True)
                crop_img.save(config.output_dir / rel_path)
                asset_paths[comp_id] = rel_path
            except Exception as e:
                logger.warning("Failed to save asset for %s: %s", comp_id, e)

        # Table-specific exports
        if comp_type.value == "table" and hasattr(item, "export_to_dataframe"):
            try:
                tables_dir.mkdir(parents=True, exist_ok=True)
                csv_path = f"assets/tables/{comp_id}.csv"
                df = item.export_to_dataframe(doc)
                df.to_csv(config.output_dir / csv_path, index=False)
            except Exception:
                pass

    return asset_paths
