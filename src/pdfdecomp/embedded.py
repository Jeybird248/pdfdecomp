"""Optional raw embedded-image extraction via pypdf."""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_embedded(pdf_path: Path, out_dir: Path) -> list[Path]:
    """Extract embedded raster images from the PDF using pypdf.

    These are the actual image objects stored inside the PDF (JPEG, PNG, etc.),
    NOT visual region crops. They may not correspond 1:1 with visual components
    (vector figures have no embedded image).
    """
    from pypdf import PdfReader

    out_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []

    reader = PdfReader(str(pdf_path))
    for page_idx, page in enumerate(reader.pages):
        try:
            images = page.images
        except Exception:
            continue

        for img_idx, image_file_object in enumerate(images):
            try:
                name = f"page-{page_idx + 1:04d}-img-{img_idx + 1:02d}"
                # Use the image's original format extension if available
                ext = Path(image_file_object.name).suffix or ".png"
                out_path = out_dir / f"{name}{ext}"
                image_file_object.image.save(str(out_path))
                saved.append(out_path)
            except Exception as e:
                logger.warning(
                    "Failed to extract embedded image %d from page %d: %s",
                    img_idx, page_idx, e,
                )

    logger.info("Extracted %d embedded images to %s", len(saved), out_dir)
    return saved
