"""Tests for coordinate transforms — pure math, no Docling dependency."""

import pytest

from pdfdecomp.coordinates import BBox, clamp_bbox, pad_bbox, to_pixels, validate_bbox


def test_bbox_properties():
    b = BBox(10, 20, 100, 80)
    assert b.width == 90
    assert b.height == 60
    assert b.area == 5400
    assert b.as_tuple() == (10, 20, 100, 80)
    assert b.as_list() == [10, 20, 100, 80]


def test_to_pixels():
    bbox = BBox(72, 72, 540, 720)  # points
    # Page is 612x792 pt, image is 1224x1584 px (2x scale)
    result = to_pixels(bbox, 612, 792, 1224, 1584)
    assert abs(result.x0 - 144) < 0.01
    assert abs(result.y0 - 144) < 0.01
    assert abs(result.x1 - 1080) < 0.01
    assert abs(result.y1 - 1440) < 0.01


def test_to_pixels_preserves_aspect_ratio():
    bbox = BBox(0, 0, 100, 200)
    result = to_pixels(bbox, 612, 792, 1224, 1584)
    orig_aspect = bbox.width / bbox.height
    new_aspect = result.width / result.height
    assert abs(orig_aspect - new_aspect) < 0.01


def test_pad_bbox():
    bbox = BBox(50, 50, 200, 300)
    padded = pad_bbox(bbox, 612, 792, padding_pt=10)
    assert padded.x0 == 40
    assert padded.y0 == 40
    assert padded.x1 == 210
    assert padded.y1 == 310


def test_pad_bbox_clamps_to_page():
    bbox = BBox(2, 2, 610, 790)
    padded = pad_bbox(bbox, 612, 792, padding_pt=10)
    assert padded.x0 == 0
    assert padded.y0 == 0
    assert padded.x1 == 612
    assert padded.y1 == 792


def test_clamp_bbox():
    bbox = BBox(-5, -10, 700, 900)
    clamped = clamp_bbox(bbox, 612, 792)
    assert clamped.x0 == 0
    assert clamped.y0 == 0
    assert clamped.x1 == 612
    assert clamped.y1 == 792


def test_validate_bbox_valid():
    errors = validate_bbox(BBox(10, 10, 100, 100), 612, 792)
    assert errors == []


def test_validate_bbox_negative():
    errors = validate_bbox(BBox(-5, -5, 100, 100), 612, 792)
    assert any("Negative" in e for e in errors)


def test_validate_bbox_exceeds_page():
    errors = validate_bbox(BBox(10, 10, 700, 100), 612, 792)
    assert any("exceeds" in e for e in errors)


def test_validate_bbox_zero_area():
    errors = validate_bbox(BBox(10, 10, 10.5, 10.5), 612, 792)
    assert any("small area" in e for e in errors)


def test_validate_bbox_zero_width():
    errors = validate_bbox(BBox(10, 10, 10, 100), 612, 792)
    assert any("width" in e.lower() for e in errors)
