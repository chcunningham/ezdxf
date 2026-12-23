#  Copyright (c) 2026, Manfred Moitzi
#  License: MIT License
import pytest

import ezdxf
from ezdxf.entities import Arc, Circle, Ellipse, Hatch, LWPolyline
from ezdxf.path import from_hatch, make_path

RADIUS = 1000.0


def full_circles():
    yield Circle.new(dxfattribs={"radius": RADIUS})
    yield Arc.new(
        dxfattribs={"radius": RADIUS, "start_angle": 10, "end_angle": 370 - 1e-6}
    )
    yield Ellipse.new(dxfattribs={"major_axis": (RADIUS, 0), "ratio": 1})
    polyline = LWPolyline.new()
    polyline.append_points([(-RADIUS, 0, 1), (RADIUS, 0, 1)], format="xyb")
    polyline.closed = True
    yield polyline


def deviation(path) -> float:
    return max(abs(v.magnitude - RADIUS) for v in path.flattening(1e-5))


@pytest.mark.parametrize("entity", full_circles(), ids=lambda e: e.dxftype())
def test_smaller_curve_span_is_more_precise(entity, monkeypatch):
    assert deviation(make_path(entity)) > 0.2
    monkeypatch.setattr(ezdxf.options, "max_curve_span", 22.5)
    assert deviation(make_path(entity)) < 1e-4


def test_curve_span_applies_to_hatch_edges(monkeypatch):
    hatch = Hatch.new()
    hatch.paths.add_edge_path().add_arc((0, 0), RADIUS)
    monkeypatch.setattr(ezdxf.options, "max_curve_span", 22.5)
    (path,) = from_hatch(hatch)
    assert deviation(path) < 1e-4


def test_short_arcs_keep_a_single_curve(monkeypatch):
    monkeypatch.setattr(ezdxf.options, "max_curve_span", 22.5)
    arc = Arc.new(dxfattribs={"radius": 1, "start_angle": 0, "end_angle": 22.5})
    assert len(make_path(arc)) == 1


def test_default_is_one_curve_for_each_quarter():
    assert len(make_path(Circle.new(dxfattribs={"radius": 1}))) == 4
