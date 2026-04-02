"""Canonical manifest schema and builder.

Traverses the Docling document model and produces a dict matching the project's
manifest.json schema. Uses Pydantic for validation but serializes to plain dict
for orjson output.
"""

from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel

from pdfdecomp.config import PdfdecompConfig
from pdfdecomp.coordinates import BBox, clamp_bbox, from_docling_bbox, validate_bbox
from pdfdecomp.pipeline import SourceInfo
from pdfdecomp.taxonomy import ComponentType, classify, is_visual

logger = logging.getLogger(__name__)


# ── Pydantic schema models ──


class ManifestSource(BaseModel):
    filename: str
    sha256: str
    file_size_bytes: int
    page_count: int


class ManifestPage(BaseModel):
    page_index: int
    width_pt: float
    height_pt: float
    page_image: str | None = None


class ManifestComponent(BaseModel):
    id: str
    type: str
    page_index: int
    bbox: list[float]  # [x0, y0, x1, y1] in page_points_top_left
    coord_space: str = "page_points_top_left"
    reading_order: int
    text: str | None = None
    asset_path: str | None = None
    parent_id: str | None = None
    children: list[str] = []
    provenance: dict[str, str] = {}


class ChunkingHint(BaseModel):
    chunk_id: str
    component_ids: list[str]
    heading_trail: list[str]
    text_preview: str
    token_count: int


class ManifestDiagnostics(BaseModel):
    stage_timings: dict[str, float]
    recovery_attempted: bool
    recovery_reason: str | None = None
    warnings: list[str]


class Manifest(BaseModel):
    schema_version: str = "0.1.0"
    input: ManifestSource
    run: dict[str, Any]
    pages: list[ManifestPage]
    components: list[ManifestComponent]
    chunking_hints: list[ChunkingHint]
    diagnostics: ManifestDiagnostics


# ── Builder ──


def build_manifest(
    doc: Any,
    config: PdfdecompConfig,
    source_info: SourceInfo,
    asset_paths: dict[str, str],
    chunks: list[dict],
    diagnostics_info: dict,
) -> dict:
    """Traverse the Docling document and build the canonical manifest dict."""
    # Build page list
    pages = []
    page_sizes: dict[int, tuple[float, float]] = {}  # page_index -> (w, h)

    for page_no in sorted(doc.pages.keys()):
        page = doc.pages[page_no]
        w = page.size.width
        h = page.size.height
        page_sizes[page_no] = (w, h)
        page_image_key = f"page-{page_no + 1:04d}"
        pages.append(ManifestPage(
            page_index=page_no,
            width_pt=w,
            height_pt=h,
            page_image=asset_paths.get(page_image_key),
        ))

    # Traverse items in reading order
    components: list[ManifestComponent] = []
    seq = 0
    caption_parent_map: dict[str, str] = {}  # caption_id -> parent_id

    for item, _level in doc.iterate_items():
        # Only items with provenance get component IDs.
        # Items without prov are skipped and do NOT consume a sequence number.
        if not hasattr(item, "prov") or not item.prov:
            continue

        prov = item.prov[0]
        page_no = prov.page_no

        # Always consume a sequence number for items with prov,
        # even if they have degenerate bboxes or are on unknown pages.
        # This keeps IDs synchronized across manifest.py, assets.py, and chunking.py.
        comp_id = f"cmp-{seq + 1:06d}"
        seq += 1

        if page_no not in page_sizes:
            continue

        page_w, page_h = page_sizes[page_no]

        # Get label
        label_str = ""
        if hasattr(item, "label"):
            label_val = item.label
            label_str = label_val.value if hasattr(label_val, "value") else str(label_val)

        comp_type = classify(label_str)

        # Coordinate transform
        bbox = from_docling_bbox(prov.bbox, page_h)
        bbox_errors = validate_bbox(bbox, page_w, page_h)
        if bbox_errors:
            bbox = clamp_bbox(bbox, page_w, page_h)
            if bbox.area < 1.0:
                logger.debug("Skipping degenerate bbox for %s: %s", comp_id, bbox_errors)
                continue

        # Build component
        text = None
        if hasattr(item, "text"):
            text = item.text

        asset_path = None
        if is_visual(comp_type):
            asset_path = asset_paths.get(comp_id)

        native_type = type(item).__name__

        component = ManifestComponent(
            id=comp_id,
            type=comp_type.value,
            page_index=page_no,
            bbox=bbox.as_list(),
            reading_order=seq - 1,
            text=text,
            asset_path=asset_path,
            provenance={"engine": "docling", "native_type": native_type},
        )
        components.append(component)

        # Track caption → parent relationships
        if comp_type == ComponentType.CAPTION and len(components) > 1:
            for prev in reversed(components[:-1]):
                if prev.type in ("picture", "table"):
                    component.parent_id = prev.id
                    prev.children.append(comp_id)
                    break

    # Assemble manifest
    manifest = Manifest(
        input=ManifestSource(
            filename=source_info.filename,
            sha256=source_info.sha256,
            file_size_bytes=source_info.file_size_bytes,
            page_count=source_info.page_count,
        ),
        run={
            "mode": config.mode.value,
            "ocr_lang": config.ocr_lang,
            "images_scale": config.images_scale,
            "tables": config.tables,
        },
        pages=pages,
        components=components,
        chunking_hints=[ChunkingHint(**c) for c in chunks],
        diagnostics=ManifestDiagnostics(**diagnostics_info),
    )

    return manifest.model_dump(mode="json")
