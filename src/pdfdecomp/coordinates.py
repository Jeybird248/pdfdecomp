"""Coordinate transforms — single source of truth for all bbox math.

Docling returns bounding boxes in CoordOrigin.BOTTOMLEFT (PDF native).
Our canonical manifest uses page_points_top_left (origin at top-left, units in PDF points).

No coordinate transformation logic should exist outside this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class BBox:
    """Bounding box in page_points_top_left convention.

    Origin at top-left of page, units in PDF points (1/72 inch).
    x0, y0 = top-left corner; x1, y1 = bottom-right corner.
    Invariant: x0 < x1, y0 < y1.
    """
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def area(self) -> float:
        return self.width * self.height

    def as_tuple(self) -> tuple[float, float, float, float]:
        return (self.x0, self.y0, self.x1, self.y1)

    def as_list(self) -> list[float]:
        return [self.x0, self.y0, self.x1, self.y1]


def from_docling_bbox(bbox: Any, page_height: float) -> BBox:
    """Convert a Docling BoundingBox (BOTTOMLEFT) to our canonical BBox (top-left).

    Docling's BoundingBox has fields: l, t, r, b with coord_origin.
    In BOTTOMLEFT mode: t > b (t is farther from origin = higher y value).
    In TOPLEFT mode: b > t.

    We use Docling's built-in to_top_left_origin() when available,
    falling back to manual math.
    """
    from docling_core.types.doc.base import CoordOrigin

    if bbox.coord_origin == CoordOrigin.TOPLEFT:
        return BBox(x0=bbox.l, y0=bbox.t, x1=bbox.r, y1=bbox.b)

    # BOTTOMLEFT → TOPLEFT
    # In BL: t is the high-y edge, b is the low-y edge
    # In TL: y_top = page_height - t_bl, y_bottom = page_height - b_bl
    try:
        tl = bbox.to_top_left_origin(page_height=page_height)
        return BBox(x0=tl.l, y0=tl.t, x1=tl.r, y1=tl.b)
    except (AttributeError, TypeError):
        # Manual fallback
        y0 = page_height - bbox.t  # top in TL coords (small y)
        y1 = page_height - bbox.b  # bottom in TL coords (large y)
        return BBox(x0=bbox.l, y0=y0, x1=bbox.r, y1=y1)


def to_pixels(bbox: BBox, page_width_pt: float, page_height_pt: float,
              image_width_px: int, image_height_px: int) -> BBox:
    """Scale a BBox from page points to pixel coordinates at the rendered image size."""
    sx = image_width_px / page_width_pt
    sy = image_height_px / page_height_pt
    return BBox(
        x0=bbox.x0 * sx,
        y0=bbox.y0 * sy,
        x1=bbox.x1 * sx,
        y1=bbox.y1 * sy,
    )


def pad_bbox(bbox: BBox, page_width_pt: float, page_height_pt: float,
             padding_pt: float = 4.0) -> BBox:
    """Add padding to a BBox, clamping to page boundaries."""
    return BBox(
        x0=max(0.0, bbox.x0 - padding_pt),
        y0=max(0.0, bbox.y0 - padding_pt),
        x1=min(page_width_pt, bbox.x1 + padding_pt),
        y1=min(page_height_pt, bbox.y1 + padding_pt),
    )


def clamp_bbox(bbox: BBox, page_width_pt: float, page_height_pt: float) -> BBox:
    """Clamp a BBox to be within page boundaries."""
    return BBox(
        x0=max(0.0, min(bbox.x0, page_width_pt)),
        y0=max(0.0, min(bbox.y0, page_height_pt)),
        x1=max(0.0, min(bbox.x1, page_width_pt)),
        y1=max(0.0, min(bbox.y1, page_height_pt)),
    )


def validate_bbox(bbox: BBox, page_width_pt: float, page_height_pt: float) -> list[str]:
    """Check geometric validity. Returns list of error strings (empty = valid)."""
    errors = []
    if bbox.x0 < -0.5:
        errors.append(f"Negative x0: {bbox.x0:.2f}")
    if bbox.y0 < -0.5:
        errors.append(f"Negative y0: {bbox.y0:.2f}")
    if bbox.x1 > page_width_pt + 0.5:
        errors.append(f"x1 exceeds page width: {bbox.x1:.2f} > {page_width_pt:.2f}")
    if bbox.y1 > page_height_pt + 0.5:
        errors.append(f"y1 exceeds page height: {bbox.y1:.2f} > {page_height_pt:.2f}")
    if bbox.width <= 0:
        errors.append(f"Zero or negative width: {bbox.width:.2f}")
    if bbox.height <= 0:
        errors.append(f"Zero or negative height: {bbox.height:.2f}")
    if bbox.area < 1.0:
        errors.append(f"Suspiciously small area: {bbox.area:.2f} sq pt")
    return errors
