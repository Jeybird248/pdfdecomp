"""Typer CLI application — convert, batch, inspect."""

from __future__ import annotations

import sys
from pathlib import Path

import typer
from rich import print as rprint

from pdfdecomp.config import OcrMode, PdfdecompConfig

app = typer.Typer(
    name="pdfdecomp",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
)


@app.command()
def convert(
    input_path: Path = typer.Argument(..., help="Path to input PDF", exists=True),
    out: Path = typer.Option(..., "--out", "-o", help="Output directory"),
    mode: OcrMode = typer.Option(OcrMode.AUTO, "--mode", "-m", help="OCR mode"),
    ocr_lang: list[str] = typer.Option(["eng"], "--ocr-lang", help="OCR language(s)"),
    export_embedded_images: bool = typer.Option(
        False, "--export-embedded-images", help="Export raw embedded images via pypdf"
    ),
    export_page_images: bool = typer.Option(True, "--page-images/--no-page-images"),
    tables: bool = typer.Option(True, "--tables/--no-tables"),
    debug: bool = typer.Option(False, "--debug", help="Write debug artifacts"),
    max_pages: int = typer.Option(0, "--max-pages", help="Max pages to process (0=unlimited)"),
    max_file_size_mb: int = typer.Option(500, "--max-file-size-mb"),
    images_scale: float = typer.Option(2.0, "--images-scale", help="Page render scale (DPI=scale*72)"),
    chunking_max_tokens: int = typer.Option(512, "--chunking-max-tokens"),
) -> None:
    """Decompose a single PDF into its canonical package."""
    from pdfdecomp.exceptions import PdfdecompError
    from pdfdecomp.pipeline import run

    config = PdfdecompConfig(
        input_path=input_path,
        output_dir=out,
        mode=mode,
        ocr_lang=ocr_lang,
        export_embedded_images=export_embedded_images,
        export_page_images=export_page_images,
        tables=tables,
        debug=debug,
        max_pages=max_pages,
        max_file_size_mb=max_file_size_mb,
        images_scale=images_scale,
        chunking_max_tokens=chunking_max_tokens,
    )

    try:
        result = run(config)
        rprint(f"[green]Done.[/green] {result.component_count} components, "
               f"{result.page_count} pages -> {config.output_dir}")
    except PdfdecompError as e:
        rprint(f"[red]Error:[/red] {e}", file=sys.stderr)
        raise typer.Exit(code=1)


@app.command()
def batch(
    input_dir: Path = typer.Argument(..., help="Directory containing PDFs", exists=True),
    out: Path = typer.Option(..., "--out", "-o", help="Output root directory"),
    mode: OcrMode = typer.Option(OcrMode.AUTO, "--mode", "-m"),
    ocr_lang: list[str] = typer.Option(["eng"], "--ocr-lang"),
    export_embedded_images: bool = typer.Option(False, "--export-embedded-images"),
    export_page_images: bool = typer.Option(True, "--page-images/--no-page-images"),
    tables: bool = typer.Option(True, "--tables/--no-tables"),
    debug: bool = typer.Option(False, "--debug"),
    max_pages: int = typer.Option(0, "--max-pages"),
    max_file_size_mb: int = typer.Option(500, "--max-file-size-mb"),
    images_scale: float = typer.Option(2.0, "--images-scale"),
    chunking_max_tokens: int = typer.Option(512, "--chunking-max-tokens"),
) -> None:
    """Batch-process all PDFs in a directory."""
    from rich.progress import track

    from pdfdecomp.exceptions import PdfdecompError
    from pdfdecomp.pipeline import run

    pdfs = sorted(input_dir.glob("*.pdf"))
    if not pdfs:
        rprint(f"[yellow]No PDF files found in {input_dir}[/yellow]")
        raise typer.Exit(code=0)

    rprint(f"Found {len(pdfs)} PDF(s) in {input_dir}")
    failed = []

    for pdf in track(pdfs, description="Processing..."):
        sub_out = out / pdf.stem
        sub_out.mkdir(parents=True, exist_ok=True)
        config = PdfdecompConfig(
            input_path=pdf,
            output_dir=sub_out,
            mode=mode,
            ocr_lang=ocr_lang,
            export_embedded_images=export_embedded_images,
            export_page_images=export_page_images,
            tables=tables,
            debug=debug,
            max_pages=max_pages,
            max_file_size_mb=max_file_size_mb,
            images_scale=images_scale,
            chunking_max_tokens=chunking_max_tokens,
        )
        try:
            run(config)
        except PdfdecompError as e:
            rprint(f"[red]FAILED[/red] {pdf.name}: {e}", file=sys.stderr)
            failed.append(pdf.name)

    if failed:
        rprint(f"\n[red]{len(failed)} failed:[/red] {', '.join(failed)}")
        raise typer.Exit(code=1)
    rprint(f"[green]All {len(pdfs)} PDFs processed successfully.[/green]")


@app.command()
def inspect(
    input_path: Path = typer.Argument(..., help="Path to PDF to inspect", exists=True),
) -> None:
    """Quick metadata inspection without full conversion."""
    import hashlib

    from pypdf import PdfReader

    reader = PdfReader(str(input_path))
    sha256 = hashlib.sha256(input_path.read_bytes()).hexdigest()
    page_count = len(reader.pages)
    file_size_mb = input_path.stat().st_size / (1024 * 1024)

    rprint(f"[bold]{input_path.name}[/bold]")
    rprint(f"  SHA256:     {sha256}")
    rprint(f"  Size:       {file_size_mb:.1f} MB")
    rprint(f"  Pages:      {page_count}")

    for i, page in enumerate(reader.pages[:5]):
        box = page.mediabox
        w = float(box.width)
        h = float(box.height)
        rprint(f"  Page {i + 1}:    {w:.0f} x {h:.0f} pt")

    if page_count > 5:
        rprint(f"  ... and {page_count - 5} more pages")

    # Quick text check: sample first page for text content
    first_text = (reader.pages[0].extract_text() or "").strip()
    has_text = len(first_text) > 20
    rprint(f"  Text layer: {'[green]yes[/green]' if has_text else '[yellow]likely scanned[/yellow]'}")
