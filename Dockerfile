# ============================================================
# Stage 1: Builder — compile native extensions, install wheels
# ============================================================
FROM python:3.12-slim-bookworm AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential pkg-config cmake git curl \
    libtesseract-dev libleptonica-dev \
    libglib2.0-dev libgl-dev \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency resolution
RUN pip install --no-cache-dir uv

# CPU-only PyTorch — saves ~700MB vs default CUDA-bundled wheels
RUN uv pip install --system --no-cache \
    --extra-index-url https://download.pytorch.org/whl/cpu \
    torch torchvision

# Docling with tesserocr (thin C binding to system Tesseract)
RUN uv pip install --system --no-cache \
    --extra-index-url https://download.pytorch.org/whl/cpu \
    --index-strategy unsafe-best-match \
    "docling[tesserocr]>=2.80.0,<3.0.0" \
    "docling-core[chunking]>=2.70.0,<3.0.0"

# Application dependencies
RUN uv pip install --system --no-cache \
    "pypdf>=4.0.0" \
    "Pillow>=10.0.0" \
    "orjson>=3.9.0" \
    "typer>=0.12.0" \
    "pydantic>=2.0.0,<3.0.0" \
    "pydantic-settings>=2.0.0" \
    "rich>=13.0.0"

# ============================================================
# Stage 2: Models — prefetch all Docling model artifacts
# ============================================================
FROM builder AS models

ENV HF_HOME=/tmp/hf_build_cache
ENV TORCH_HOME=/tmp/torch_build_cache

RUN mkdir -p /opt/docling_models && \
    (docling-tools models download layout tableformer -o /opt/docling_models || true) && \
    ls -la /opt/docling_models

# Warm any Hugging Face assets required by docling-core chunking so the
# runtime image can stay fully offline.
RUN python - <<'PY'
from docling_core.transforms.chunker import HybridChunker

HybridChunker(max_tokens=512)
print("chunker_assets_ready")
PY

# ============================================================
# Stage 3: Runtime base — minimal production image
# ============================================================
FROM python:3.12-slim-bookworm AS runtime-base

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Copy Python environment from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages \
                    /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy pre-downloaded models
COPY --from=models /opt/docling_models /opt/docling_models
COPY --from=models /tmp/hf_build_cache /opt/hf_cache

# Create non-root user
RUN groupadd -r pdfdecomp && \
    useradd -r -g pdfdecomp -d /app -s /sbin/nologin pdfdecomp

# Create writable directories
RUN mkdir -p /app /data/input /data/output /tmp/pdfdecomp && \
    chmod 1777 /tmp/pdfdecomp && \
    chown -R pdfdecomp:pdfdecomp /app /data

# Runtime environment
ENV DOCLING_ARTIFACTS_PATH=/opt/docling_models \
    HF_HOME=/opt/hf_cache \
    HF_HUB_OFFLINE=1 \
    PYTHONNOUSERSITE=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=4 \
    MKL_NUM_THREADS=4 \
    OPENBLAS_NUM_THREADS=4 \
    ONNXRUNTIME_NUM_THREADS=4 \
    TOKENIZERS_PARALLELISM=false \
    MALLOC_TRIM_THRESHOLD_=65536 \
    TMPDIR=/tmp/pdfdecomp

WORKDIR /app

# Strip __pycache__ and test directories to save space
RUN find /usr/local/lib/python3.12/site-packages \
    -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; \
    find /usr/local/lib/python3.12/site-packages \
    -type d -name tests -exec rm -rf {} + 2>/dev/null; \
    find /usr/local/lib/python3.12/site-packages \
    -name "*.pyc" -delete 2>/dev/null; true

# ============================================================
# Target: slim — Docling + Tesseract, no OCRmyPDF
# ============================================================
FROM runtime-base AS slim

COPY pyproject.toml /app/
COPY src/ /app/src/

RUN pip install --no-cache-dir -e .

USER pdfdecomp
ENTRYPOINT ["python", "-m", "pdfdecomp"]

# ============================================================
# Target: full — adds OCRmyPDF + Ghostscript + qpdf + unpaper
# ============================================================
FROM runtime-base AS full

RUN apt-get update && apt-get install -y --no-install-recommends \
    ghostscript qpdf unpaper \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir ocrmypdf

COPY pyproject.toml /app/
COPY src/ /app/src/

RUN pip install --no-cache-dir -e .

USER pdfdecomp
ENTRYPOINT ["python", "-m", "pdfdecomp"]

# ============================================================
# Target: api — FastAPI wrapper on top of slim
# ============================================================
FROM slim AS api

USER root
RUN pip install --no-cache-dir fastapi uvicorn python-multipart
USER pdfdecomp

EXPOSE 8000
ENTRYPOINT ["uvicorn", "pdfdecomp.api:app", "--host", "0.0.0.0", "--port", "8000"]
