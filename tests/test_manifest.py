"""Tests for manifest schema models."""

from pdfdecomp.manifest import (
    ChunkingHint,
    ManifestComponent,
    ManifestDiagnostics,
    ManifestPage,
    ManifestSource,
)


def test_manifest_source():
    src = ManifestSource(
        filename="test.pdf",
        sha256="abc123",
        file_size_bytes=1024,
        page_count=5,
    )
    d = src.model_dump()
    assert d["filename"] == "test.pdf"
    assert d["page_count"] == 5


def test_manifest_page():
    page = ManifestPage(page_index=0, width_pt=612, height_pt=792)
    assert page.page_image is None
    d = page.model_dump()
    assert d["width_pt"] == 612


def test_manifest_component_text():
    comp = ManifestComponent(
        id="cmp-000001",
        type="paragraph",
        page_index=0,
        bbox=[72, 80, 540, 110],
        reading_order=0,
        text="Hello world",
    )
    d = comp.model_dump()
    assert d["text"] == "Hello world"
    assert d["asset_path"] is None
    assert d["coord_space"] == "page_points_top_left"


def test_manifest_component_visual():
    comp = ManifestComponent(
        id="cmp-000010",
        type="picture",
        page_index=1,
        bbox=[84, 210, 505, 497],
        reading_order=5,
        asset_path="assets/visuals/vis-000010.png",
        children=["cmp-000011"],
    )
    d = comp.model_dump()
    assert d["asset_path"] == "assets/visuals/vis-000010.png"
    assert "cmp-000011" in d["children"]


def test_chunking_hint():
    hint = ChunkingHint(
        chunk_id="chunk-0001",
        component_ids=["cmp-000001", "cmp-000002"],
        heading_trail=["Introduction"],
        text_preview="This is the introduction...",
        token_count=42,
    )
    d = hint.model_dump()
    assert len(d["component_ids"]) == 2
    assert d["token_count"] == 42


def test_manifest_diagnostics():
    diag = ManifestDiagnostics(
        stage_timings={"ingest": 0.1, "docling_convert": 2.5},
        recovery_attempted=False,
        recovery_reason=None,
        warnings=[],
    )
    d = diag.model_dump()
    assert d["recovery_attempted"] is False
    assert "ingest" in d["stage_timings"]
