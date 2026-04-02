"""Tests for taxonomy module — pure logic, no external deps."""

from pdfdecomp.taxonomy import ComponentType, classify, is_visual


def test_classify_text_types():
    assert classify("title") == ComponentType.SECTION_HEADER
    assert classify("section_header") == ComponentType.SECTION_HEADER
    assert classify("paragraph") == ComponentType.PARAGRAPH
    assert classify("text") == ComponentType.PARAGRAPH
    assert classify("list_item") == ComponentType.LIST_ITEM
    assert classify("caption") == ComponentType.CAPTION
    assert classify("footnote") == ComponentType.FOOTNOTE


def test_classify_visual_types():
    assert classify("picture") == ComponentType.PICTURE
    assert classify("table") == ComponentType.TABLE
    assert classify("chart") == ComponentType.PICTURE
    assert classify("diagram") == ComponentType.PICTURE


def test_classify_unknown():
    assert classify("some_nonsense_label") == ComponentType.UNKNOWN
    assert classify("") == ComponentType.UNKNOWN


def test_classify_case_insensitive():
    assert classify("TITLE") == ComponentType.SECTION_HEADER
    assert classify("Picture") == ComponentType.PICTURE
    assert classify("TABLE") == ComponentType.TABLE


def test_is_visual():
    assert is_visual(ComponentType.PICTURE)
    assert is_visual(ComponentType.TABLE)
    assert not is_visual(ComponentType.PARAGRAPH)
    assert not is_visual(ComponentType.SECTION_HEADER)
    assert not is_visual(ComponentType.UNKNOWN)
