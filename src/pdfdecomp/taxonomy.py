"""Component type taxonomy and Docling label mapping."""

from __future__ import annotations

from enum import Enum


class ComponentType(str, Enum):
    # Text-like
    SECTION_HEADER = "section_header"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    CAPTION = "caption"
    FOOTNOTE = "footnote"
    # Visual
    PICTURE = "picture"
    TABLE = "table"
    # Fallback
    UNKNOWN = "unknown"


TEXT_TYPES = {
    ComponentType.SECTION_HEADER,
    ComponentType.PARAGRAPH,
    ComponentType.LIST_ITEM,
    ComponentType.CAPTION,
    ComponentType.FOOTNOTE,
}

VISUAL_TYPES = {
    ComponentType.PICTURE,
    ComponentType.TABLE,
}


def is_visual(ct: ComponentType) -> bool:
    return ct in VISUAL_TYPES


# Mapping from Docling DocItemLabel string values to our taxonomy.
# We use string keys so this module does not import docling at load time.
DOCLING_LABEL_MAP: dict[str, ComponentType] = {
    "title": ComponentType.SECTION_HEADER,
    "section_header": ComponentType.SECTION_HEADER,
    "paragraph": ComponentType.PARAGRAPH,
    "text": ComponentType.PARAGRAPH,
    "list_item": ComponentType.LIST_ITEM,
    "caption": ComponentType.CAPTION,
    "footnote": ComponentType.FOOTNOTE,
    "page_header": ComponentType.UNKNOWN,
    "page_footer": ComponentType.UNKNOWN,
    "code": ComponentType.PARAGRAPH,
    "formula": ComponentType.UNKNOWN,
    "picture": ComponentType.PICTURE,
    "table": ComponentType.TABLE,
    "chart": ComponentType.PICTURE,
    "diagram": ComponentType.PICTURE,
    "checkbox_selected": ComponentType.UNKNOWN,
    "checkbox_unselected": ComponentType.UNKNOWN,
    "form": ComponentType.UNKNOWN,
    "key_value_region": ComponentType.UNKNOWN,
    "document_index": ComponentType.UNKNOWN,
    "reference": ComponentType.FOOTNOTE,
}


def classify(label_value: str) -> ComponentType:
    """Map a Docling label string to our component type."""
    return DOCLING_LABEL_MAP.get(label_value.lower(), ComponentType.UNKNOWN)
