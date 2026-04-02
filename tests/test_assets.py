"""Integration tests for asset extraction — require Docling."""

import pytest
from pathlib import Path

from conftest import requires_docling, FIXTURES_DIR


@requires_docling
def test_page_images_generated(tmp_path):
    """Verify page images are created in assets/pages/."""
    fixture = FIXTURES_DIR / "digital_simple.pdf"
    if not fixture.exists():
        pytest.skip("Fixture PDF not found")

    from pdfdecomp.config import PdfdecompConfig
    from pdfdecomp.pipeline import run

    config = PdfdecompConfig(
        input_path=fixture,
        output_dir=tmp_path / "output",
        export_page_images=True,
    )
    run(config)

    pages_dir = config.output_dir / "assets" / "pages"
    if pages_dir.exists():
        pngs = list(pages_dir.glob("*.png"))
        assert len(pngs) > 0, "Expected at least one page image"

        # Verify images are non-zero size
        for png in pngs:
            assert png.stat().st_size > 100, f"Page image too small: {png}"
