"""Shared test fixtures."""

from __future__ import annotations

import pytest
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"

DOCLING_AVAILABLE = False
try:
    import docling
    DOCLING_AVAILABLE = True
except ImportError:
    pass

requires_docling = pytest.mark.skipif(
    not DOCLING_AVAILABLE,
    reason="docling not installed",
)

integration = pytest.mark.integration
