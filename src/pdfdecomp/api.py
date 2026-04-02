"""FastAPI wrapper — Perspective C microservice interface."""

from __future__ import annotations

import io
import shutil
import tempfile
import zipfile
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import StreamingResponse

from pdfdecomp.config import OcrMode, PdfdecompConfig
from pdfdecomp.exceptions import PdfdecompError
from pdfdecomp.pipeline import run

app = FastAPI(
    title="pdfdecomp",
    description="Decompose PDFs into structured text, visual assets, and a canonical manifest",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/convert")
async def convert(
    file: UploadFile = File(...),
    mode: str = Form("auto"),
    ocr_lang: str = Form("eng"),
    export_embedded_images: bool = Form(False),
    tables: bool = Form(True),
    images_scale: float = Form(2.0),
    chunking_max_tokens: int = Form(512),
) -> StreamingResponse:
    """Accept a PDF upload, run the pipeline, return output as a zip archive."""
    tmpdir = Path(tempfile.mkdtemp(prefix="pdfdecomp_"))
    try:
        # Save uploaded file
        input_path = tmpdir / "input.pdf"
        content = await file.read()
        input_path.write_bytes(content)

        output_dir = tmpdir / "output"

        config = PdfdecompConfig(
            input_path=input_path,
            output_dir=output_dir,
            mode=OcrMode(mode),
            ocr_lang=ocr_lang.split(","),
            export_embedded_images=export_embedded_images,
            export_page_images=True,
            tables=tables,
            images_scale=images_scale,
            chunking_max_tokens=chunking_max_tokens,
        )

        run(config)

        # Package output as zip
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in output_dir.rglob("*"):
                if file_path.is_file():
                    arcname = file_path.relative_to(output_dir)
                    zf.write(file_path, arcname)

        zip_buffer.seek(0)
        filename = Path(file.filename or "output").stem

        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename={filename}_decomposed.zip"},
        )

    except PdfdecompError as e:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=422, content={"error": str(e)})
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
