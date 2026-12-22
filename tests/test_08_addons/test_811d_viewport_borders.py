#  Copyright (c) 2026, Manfred Moitzi
#  License: MIT License

import pytest
import ezdxf
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.config import Configuration
from ezdxf.addons.drawing.debug_backend import PathBackend
from ezdxf.lldxf import const


@pytest.fixture
def doc():
    doc = ezdxf.new()
    doc.layers.add("VP")
    doc.layers.add("CLIP")
    msp = doc.modelspace()
    msp.add_line((0, 0), (10, 10))
    psp = doc.paperspace()
    psp.page_setup(size=(297, 210), margins=(0, 0, 0, 0))
    psp.add_viewport(
        center=(50, 50),
        size=(40, 20),
        view_center_point=(5, 5),
        view_height=20,
        dxfattribs={"layer": "VP"},
    )
    return doc


def get_viewport(doc):
    psp = doc.paperspace()
    return [vp for vp in psp.query("VIEWPORT") if vp.dxf.layer == "VP"][0]


def border_paths(doc, export_mode=False, **config):
    psp = doc.paperspace()
    backend = PathBackend()
    ctx = RenderContext(doc, export_mode=export_mode)
    frontend = Frontend(ctx, backend, config=Configuration(**config))
    frontend.draw_layout(psp, finalize=True)
    # The modelspace LINE is drawn as "line" record, all "path" records are
    # paperspace borders.
    return [record for record in backend.collector if record[0] == "path"]


def bbox_of(record):
    path = record[1]
    xs = [v.x for v in path.control_vertices()]
    ys = [v.y for v in path.control_vertices()]
    return min(xs), min(ys), max(xs), max(ys)


def test_viewport_borders_are_not_drawn_by_default(doc):
    assert len(border_paths(doc)) == 0


def test_draw_rectangular_viewport_border(doc):
    paths = border_paths(doc, show_viewport_borders=True)
    # the "active" main viewport has no border
    assert len(paths) == 1
    assert bbox_of(paths[0]) == pytest.approx((30, 40, 70, 60))


@pytest.mark.parametrize("state", ["off", "freeze"])
def test_invisible_viewport_layer_hides_border(doc, state):
    layer = doc.layers.get("VP")
    getattr(layer, state)()
    assert len(border_paths(doc, show_viewport_borders=True)) == 0


def test_not_plotted_viewport_layer_hides_border_in_export_mode(doc):
    doc.layers.get("VP").dxf.plot = 0
    assert len(border_paths(doc, show_viewport_borders=True)) == 1
    assert len(border_paths(doc, export_mode=True, show_viewport_borders=True)) == 0


def add_clipping_triangle(doc):
    psp = doc.paperspace()
    triangle = psp.add_lwpolyline(
        [(30, 40), (70, 40), (50, 60)], close=True, dxfattribs={"layer": "CLIP"}
    )
    vp = get_viewport(doc)
    vp.dxf.flags = vp.dxf.flags | const.VSF_NON_RECTANGULAR_CLIPPING
    vp.dxf.clipping_boundary_handle = triangle.dxf.handle
    return triangle


def test_clipping_entity_replaces_rectangular_border(doc):
    add_clipping_triangle(doc)
    paths = border_paths(doc, show_viewport_borders=True)
    # only the clipping entity is drawn, not the rectangle
    assert len(paths) == 1
    assert bbox_of(paths[0]) == pytest.approx((30, 40, 70, 60))
    assert len(list(paths[0][1].control_vertices())) == 4  # closed triangle

    doc.layers.get("CLIP").off()
    assert len(border_paths(doc, show_viewport_borders=True)) == 0


def test_missing_clipping_entity_draws_rectangular_border(doc):
    vp = get_viewport(doc)
    vp.dxf.flags = vp.dxf.flags | const.VSF_NON_RECTANGULAR_CLIPPING
    vp.dxf.clipping_boundary_handle = "FFFF"
    paths = border_paths(doc, show_viewport_borders=True)
    assert len(paths) == 1
    assert len(list(paths[0][1].control_vertices())) == 5  # closed rectangle
    assert bbox_of(paths[0]) == pytest.approx((30, 40, 70, 60))


@pytest.mark.parametrize("state", [False, True])
def test_layout_plot_viewport_borders_flag_is_ignored(doc, state):
    doc.paperspace().plot_viewport_borders(state)
    paths = border_paths(doc, export_mode=True, show_viewport_borders=True)
    assert len(paths) == 1
