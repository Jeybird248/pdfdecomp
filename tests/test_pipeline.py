"""Integration tests for the full pipeline — require Docling."""

import pytest
from pathlib import Path

from conftest import requires_docling, FIXTURES_DIR


@requires_docling
def test_pipeline_convert_digital_pdf(tmp_path):
    """End-to-end test with a born-digital PDF fixture."""
    fixture = FIXTURES_DIR / "digital_simple.pdf"
    if not fixture.exists():
        pytest.skip("Fixture PDF not found: digital_simple.pdf")

    from pdfdecomp.config import PdfdecompConfig
    from pdfdecomp.pipeline import run

    config = PdfdecompConfig(
        input_path=fixture,
        output_dir=tmp_path / "output",
    )
    result = run(config)

    # Verify outputs exist
    out = config.output_dir
    assert (out / "manifest.json").exists()
    assert (out / "document.md").exists()
    assert (out / "document.txt").exists()
    assert (out / "document.docling.json").exists()

    # Verify manifest is valid JSON
    import json
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["schema_version"] == "0.1.0"
    assert manifest["input"]["page_count"] > 0
    assert len(manifest["components"]) > 0
    assert len(manifest["pages"]) > 0

    # Verify result dataclass
    assert result.page_count > 0
    assert result.component_count > 0


@requires_docling
def test_pipeline_inspect(tmp_path):
    """Test that inspect doesn't crash."""
    fixture = FIXTURES_DIR / "digital_simple.pdf"
    if not fixture.exists():
        pytest.skip("Fixture PDF not found")

    from typer.testing import CliRunner
    from pdfdecomp.cli import app

    runner = CliRunner()
    result = runner.invoke(app, ["inspect", str(fixture)])
    assert result.exit_code == 0
    assert "SHA256" in result.output
