"""RAG chunking hints via Docling's HybridChunker."""

from __future__ import annotations

import logging
from typing import Any

from pdfdecomp.config import PdfdecompConfig

logger = logging.getLogger(__name__)


def build_chunking_hints(doc: Any, config: PdfdecompConfig) -> list[dict]:
    """Produce chunking hints for the manifest.

    Uses docling-core's HybridChunker to split the document into
    structure-aware chunks, then maps each chunk back to manifest component IDs.
    """
    try:
        from docling_core.transforms.chunker import HybridChunker
    except ImportError:
        logger.info("docling-core[chunking] not installed; skipping chunking hints")
        return []

    try:
        chunker = HybridChunker(max_tokens=config.chunking_max_tokens)
        chunks_raw = list(chunker.chunk(doc))
    except Exception as e:
        logger.warning("Chunking failed: %s", e)
        return []

    # Build mapping from doc item to manifest component ID.
    # ID assignment rule: seq increments only for items with prov.
    # This must match the counting in manifest.py and assets.py.
    item_to_cmp_id: dict[int, str] = {}
    seq = 0
    for item, _level in doc.iterate_items():
        if hasattr(item, "prov") and item.prov:
            item_to_cmp_id[id(item)] = f"cmp-{seq + 1:06d}"
            seq += 1

    hints = []
    for chunk_idx, chunk in enumerate(chunks_raw):
        # Map chunk's doc_items back to component IDs
        component_ids = []
        if hasattr(chunk, "meta") and hasattr(chunk.meta, "doc_items"):
            for doc_item in chunk.meta.doc_items:
                cmp_id = item_to_cmp_id.get(id(doc_item))
                if cmp_id:
                    component_ids.append(cmp_id)

        # Extract heading trail
        heading_trail = []
        if hasattr(chunk, "meta") and hasattr(chunk.meta, "headings"):
            heading_trail = chunk.meta.headings or []

        text = chunk.text if hasattr(chunk, "text") else ""

        hints.append({
            "chunk_id": f"chunk-{chunk_idx + 1:04d}",
            "component_ids": component_ids,
            "heading_trail": heading_trail,
            "text_preview": text[:200],
            "token_count": _rough_token_count(text),
        })

    logger.info("Produced %d chunking hints", len(hints))
    return hints


def _rough_token_count(text: str) -> int:
    """Approximate token count (words * 1.3 is a common heuristic for English)."""
    words = len(text.split())
    return int(words * 1.3)
