"""Pipeline orchestrator — stages 0 through 7."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

from pdfdecomp.config import PdfdecompConfig
from pdfdecomp.exceptions import ConversionError

logger = logging.getLogger(__name__)


@dataclass
class SourceInfo:
    filename: str
    sha256: str
    file_size_bytes: int
    page_count: int
    page_dimensions: list[tuple[float, float]]  # (width_pt, height_pt) per page


@dataclass
class StageTimings:
    stages: dict[str, float] = field(default_factory=dict)

    def record(self, name: str, elapsed: float) -> None:
        self.stages[name] = elapsed


@dataclass
class PipelineResult:
    source_info: SourceInfo
    component_count: int
    page_count: int
    timings: StageTimings
    output_dir: Path
    warnings: list[str] = field(default_factory=list)


def _ingest(config: PdfdecompConfig) -> SourceInfo:
    """Stage 0: Ingest and fingerprint the input PDF."""
    from pypdf import PdfReader

    path = config.input_path
    if not path.exists():
        raise ConversionError(f"Input file not found: {path}")
    if not path.suffix.lower() == ".pdf":
        raise ConversionError(f"Not a PDF file: {path}")

    file_size = path.stat().st_size
    if file_size > config.max_file_size_mb * 1024 * 1024:
        raise ConversionError(
            f"File too large: {file_size / 1024 / 1024:.1f} MB "
            f"(limit: {config.max_file_size_mb} MB)"
        )

    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    reader = PdfReader(str(path))
    page_count = len(reader.pages)

    if config.effective_max_pages < page_count:
        page_count = config.effective_max_pages

    dims = []
    for page in reader.pages[:page_count]:
        box = page.mediabox
        dims.append((float(box.width), float(box.height)))

    return SourceInfo(
        filename=path.name,
        sha256=sha256,
        file_size_bytes=file_size,
        page_count=page_count,
        page_dimensions=dims,
    )


def run(config: PdfdecompConfig) -> PipelineResult:
    """Execute the full decomposition pipeline."""
    timings = StageTimings()
    warnings: list[str] = []

    config.output_dir.mkdir(parents=True, exist_ok=True)

    # ── Stage 0: Ingest & fingerprint ──
    t0 = time.monotonic()
    source_info = _ingest(config)
    timings.record("ingest", time.monotonic() - t0)
    logger.info("Ingested %s: %d pages, SHA256=%s", source_info.filename, source_info.page_count, source_info.sha256[:12])

    # ── Stage 1: Docling conversion ──
    t0 = time.monotonic()
    from pdfdecomp.docling_adapter import build_converter, convert_pdf
    converter = build_converter(config)
    conv_result = convert_pdf(converter, config.input_path, config)
    timings.record("docling_convert", time.monotonic() - t0)

    doc = conv_result.document

    # ── Stage 2: Export native outputs ──
    t0 = time.monotonic()
    from pdfdecomp.docling_adapter import export_docling_json, export_markdown, export_text
    (config.output_dir / "document.md").write_text(export_markdown(doc), encoding="utf-8")
    (config.output_dir / "document.txt").write_text(export_text(doc), encoding="utf-8")

    import orjson
    docling_json = export_docling_json(doc)
    (config.output_dir / "document.docling.json").write_bytes(
        orjson.dumps(docling_json, option=orjson.OPT_INDENT_2)
    )
    timings.record("export_native", time.monotonic() - t0)

    # ── Stage 3: Quality assessment + recovery ──
    t0 = time.monotonic()
    from pdfdecomp.recovery import assess_quality, attempt_recovery
    assessment = assess_quality(doc)
    if assessment.needs_recovery:
        logger.info("Quality assessment: %s — attempting recovery", assessment.reason)
        recovered = attempt_recovery(config.input_path, config, assessment)
        if recovered is not None:
            conv_result = recovered
            doc = conv_result.document
            # Re-export native outputs with improved data
            (config.output_dir / "document.md").write_text(export_markdown(doc), encoding="utf-8")
            (config.output_dir / "document.txt").write_text(export_text(doc), encoding="utf-8")
            docling_json = export_docling_json(doc)
            (config.output_dir / "document.docling.json").write_bytes(
                orjson.dumps(docling_json, option=orjson.OPT_INDENT_2)
            )
        else:
            warnings.append(f"Recovery attempted but no improvement: {assessment.reason}")
    timings.record("recovery", time.monotonic() - t0)

    # ── Stage 4: Materialize visual assets ──
    t0 = time.monotonic()
    from pdfdecomp.assets import materialize_assets
    asset_paths = materialize_assets(doc, config)
    timings.record("assets", time.monotonic() - t0)

    # ── Stage 5: Optional embedded image export ──
    if config.export_embedded_images:
        t0 = time.monotonic()
        from pdfdecomp.embedded import extract_embedded
        raw_dir = config.output_dir / "assets" / "raw-images"
        extract_embedded(config.input_path, raw_dir)
        timings.record("embedded", time.monotonic() - t0)

    # ── Stage 6: RAG chunking hints ──
    t0 = time.monotonic()
    from pdfdecomp.chunking import build_chunking_hints
    chunks = build_chunking_hints(doc, config)
    timings.record("chunking", time.monotonic() - t0)

    # ── Stage 7: Build and write manifest ──
    t0 = time.monotonic()
    from pdfdecomp.manifest import build_manifest
    from pdfdecomp.diagnostics import build_diagnostics, write_diagnostics

    diagnostics = build_diagnostics(timings, assessment, warnings)
    manifest = build_manifest(doc, config, source_info, asset_paths, chunks, diagnostics)

    (config.output_dir / "manifest.json").write_bytes(
        orjson.dumps(manifest, option=orjson.OPT_INDENT_2)
    )

    if config.debug:
        from pdfdecomp.diagnostics import write_debug_overlays
        debug_dir = config.output_dir / "debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        write_diagnostics(diagnostics, debug_dir)
        write_debug_overlays(doc, config, debug_dir)

    timings.record("manifest", time.monotonic() - t0)

    component_count = len(manifest.get("components", [])) if isinstance(manifest, dict) else 0

    return PipelineResult(
        source_info=source_info,
        component_count=component_count,
        page_count=source_info.page_count,
        timings=timings,
        output_dir=config.output_dir,
        warnings=warnings,
    )
