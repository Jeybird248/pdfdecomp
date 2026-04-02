"""Single source of truth for all pdfdecomp configuration knobs."""

from __future__ import annotations

import sys
from enum import Enum
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class OcrMode(str, Enum):
    AUTO = "auto"
    FORCE_OCR = "force-ocr"
    OCRMYPDF = "ocrmypdf"


class PdfdecompConfig(BaseSettings):
    """Configuration for a single pdfdecomp run.

    Populated by the CLI from flags, by the API from request params,
    or directly from a dict for programmatic use.
    """

    input_path: Path
    output_dir: Path
    mode: OcrMode = OcrMode.AUTO
    ocr_lang: list[str] = Field(default_factory=lambda: ["eng"])
    export_embedded_images: bool = False
    export_page_images: bool = True
    tables: bool = True
    debug: bool = False
    max_pages: int = 0  # 0 = unlimited
    max_file_size_mb: int = 500
    images_scale: float = 2.0  # effective DPI = scale * 72
    chunking_max_tokens: int = 512

    @property
    def effective_max_pages(self) -> int:
        return sys.maxsize if self.max_pages <= 0 else self.max_pages

    model_config = {"env_prefix": "PDFDECOMP_"}
