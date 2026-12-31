#  Copyright (c) 2021-2026, Manfred Moitzi
#  License: MIT License
from typing import List
import io
import pytest
import ezdxf
import math

from ezdxf import bbox
from ezdxf.disassemble import recursive_decompose
from ezdxf.entities import Point, Insert
from ezdxf.math import Vec3, Matrix44
from ezdxf.math.transformtools import InsertTransformationError


@pytest.fixture(scope="module")
def doc():
    d = ezdxf.new()
    l0 = d.blocks.new("L0")
    build_level_0(l0)
    l1 = d.blocks.new("L1")
    build_nesting_level_1(l1)
    return d


def build_level_0(l0):
    # Block of 4 lines in 4 different colors
    l0.add_line((1, -1), (1, 1), dxfattribs={"color": 1})
    l0.add_line((1, 1), (-1, 1), dxfattribs={"color": 2})
    l0.add_line((-1, 1), (-1, -1), dxfattribs={"color": 3})
    l0.add_line((-1, -1), (1, -1), dxfattribs={"color": 4})


def scale(sx, sy, sz):
    return {
        "xscale": sx,
        "yscale": sy,
        "zscale": sz,
    }


def build_nesting_level_1(l1, name="L0"):
    l1.add_blockref(name, (0, 0), dxfattribs=scale(1, 1, 1))
    l1.add_blockref(name, (3, 0), dxfattribs=scale(-1, 1, 1))
    l1.add_blockref(name, (6, 0), dxfattribs=scale(1, -1, 1))
    l1.add_blockref(name, (9, 0), dxfattribs=scale(-1, -1, 1))
    l1.add_blockref(name, (0, 3), dxfattribs=scale(1, 1, -1))
    l1.add_blockref(name, (3, 3), dxfattribs=scale(-1, 1, -1))
    l1.add_blockref(name, (6, 3), dxfattribs=scale(1, -1, -1))
    l1.add_blockref(name, (9, 3), dxfattribs=scale(-1, -1, -1))


def count(doc, block_names) -> int:
    count = 1
    for name in block_names:
        block = doc.blocks.get(name)
        count *= len(block)
    return count


def test_decompose_block_level_0(doc):
    l0 = doc.blocks.get("L0")
    result = list(recursive_decompose(l0))
    assert len(result) == count(doc, ["L0"])


REFLECTIONS = [(1, 1, 1), (-1, 1, 1), (1, -1, 1), (1, 1, -1)]
NAMES = [
    "normal",
    "reflect-x",
    "reflect-y",
    "reflect-z",
]


@pytest.mark.parametrize("sx,sy,sz", REFLECTIONS, ids=NAMES)
def test_decompose_block_reference_level_0(doc, sx, sy, sz):
    msp = doc.modelspace()
    msp.delete_all_entities()
    msp.add_blockref("L0", (0, 0), dxfattribs=scale(sx, sy, sz))
    result = list(recursive_decompose(msp))
    assert len(result) == count(doc, ["L0"])


def test_decompose_block_level_1(doc):
    l1 = doc.blocks.get("L1")
    types = [e.dxftype() for e in recursive_decompose(l1)]
    assert len(types) == count(doc, ["L0", "L1"])
    assert set(types) == {"LINE"}, "expected only LINES"


@pytest.mark.parametrize("sx,sy,sz", REFLECTIONS, ids=NAMES)
def test_decompose_block_reference_level_1(doc, sx, sy, sz):
    msp = doc.modelspace()
    msp.delete_all_entities()
    msp.add_blockref("L1", (0, 0), dxfattribs=scale(sx, sy, sz))
    types = [e.dxftype() for e in recursive_decompose(msp)]
    assert len(types) == count(doc, ["L0", "L1"])
    assert set(types) == {"LINE"}, "expected only LINES"


def test_decompose_minsert_level_1(doc):
    nrows = 2
    ncols = 2
    expected_count = count(doc, ["L0", "L1"]) * nrows * ncols

    msp = doc.modelspace()
    msp.delete_all_entities()
    msp.add_blockref(
        "L1",
        (0, 0),
        dxfattribs={
            "row_count": nrows,
            "row_spacing": 5,
            "column_count": ncols,
            "column_spacing": 5,
        },
    )
    types = [e.dxftype() for e in recursive_decompose(msp)]
    assert len(types) == expected_count
    assert set(types) == {"LINE"}, "expected only LINES"


class TestSourceBlockReferences:
    @pytest.fixture(scope="class")
    @classmethod
    def doc(cls):
        doc_ = ezdxf.new()
        blk0 = doc_.blocks.new("BLK0")
        blk1 = doc_.blocks.new("BLK1")
        blk2 = doc_.blocks.new("BLK2")

        blk2.add_point((2, 1))
        blk2.add_point((2, 2))
        blk1.add_point((1, 1))
        blk1.add_point((1, 2))
        # block reference 2
        blk1.add_blockref("BLK2", (2, 2))
        blk0.add_point((0, 1))
        blk0.add_point((0, 2))
        # block reference 1
        blk0.add_blockref("BLK1", (1, 1))
        # block reference 0
        doc_.modelspace().add_blockref("BLK0", (0, 0))
        return doc_

    @pytest.fixture(scope="class")
    @classmethod
    def entities(cls, doc):
        return list(recursive_decompose(doc.modelspace()))

    def test_count_of_expected_virtual_entities(self, entities: List[Point]):
        """The virtual INSERT entities are not returned by the
        recursive_decompose() function.
        """
        assert len(entities) == 6, "expected only 6 POINT entities"

    def test_same_source_block_references_blk0(self, entities):
        """Entities from the same INSERT entity have the same virtual source
        block reference.
        """
        insert0 = entities[0].source_block_reference
        insert1 = entities[1].source_block_reference
        assert isinstance(insert0, Insert)
        assert insert0 is insert1
        assert insert0.dxf.name == "BLK0"

    def test_same_source_block_references_blk1(self, entities):
        """Entities from the same INSERT entity have the same virtual source
        block reference.
        """
        insert0 = entities[2].source_block_reference
        insert1 = entities[3].source_block_reference
        assert insert0 is insert1
        assert insert0.dxf.name == "BLK1"

    def test_same_source_block_references_blk2(self, entities):
        """Entities from the same INSERT entity have the same virtual source
        block reference.
        """
        insert0 = entities[4].source_block_reference
        insert1 = entities[5].source_block_reference
        assert insert0 is insert1
        assert insert0.dxf.name == "BLK2"

    def test_link_structure_of_virtual_block_references(self, entities):
        """It is possible to trace back the nesting structure of the block
        references by the source_block_reference property of the virtual
        INSERT entities.
        """
        blkref0 = entities[0].source_block_reference
        blkref1 = entities[2].source_block_reference
        blkref2 = entities[4].source_block_reference
        # blkref2 resides in blkref1
        assert blkref2.source_block_reference is blkref1
        # and blkref1 resides in blkref0
        assert blkref1.source_block_reference is blkref0
        # and blkref0 has no source_block_reference
        assert blkref0.source_block_reference is None


def _nested_minsert_doc(outer_attribs):
    doc = ezdxf.new()
    doc.blocks.new("B").add_line((0, 0), (1, 0))
    doc.blocks.new("O").add_blockref("B", (3, 4), dxfattribs={"rotation": 20}).grid(
        size=(2, 2), spacing=(4, 5)
    )
    outer = doc.modelspace().add_blockref("O", (100, 0), dxfattribs=outer_attribs)
    return doc, outer


def _expected_nested_lines(doc, outer):
    minsert = doc.blocks.get("O")[0]
    expected = []
    for cell in minsert.multi_insert():
        matrix = cell.matrix44() @ outer.matrix44()
        expected.append(matrix.transform((0, 0, 0)))
        expected.append(matrix.transform((1, 0, 0)))
    return expected


def _actual_nested_lines(doc):
    points = []
    for entity in recursive_decompose(doc.modelspace()):
        if entity.dxftype() == "LINE":
            points.append(Vec3(entity.dxf.start))
            points.append(Vec3(entity.dxf.end))
    return points


def _assert_same_points(actual, expected):
    def sort_key(point):
        return (round(point.x, 4), round(point.y, 4), round(point.z, 4))

    actual = sorted(actual, key=sort_key)
    expected = sorted(expected, key=sort_key)
    assert len(actual) == len(expected)
    for got, want in zip(actual, expected):
        assert got.isclose(want, abs_tol=1e-6)


@pytest.mark.parametrize(
    "outer_attribs",
    [
        {"rotation": 30},
        {"xscale": 2, "yscale": 2},
        {"xscale": -1, "rotation": 30},
    ],
)
def test_nested_minsert_follows_outer_transform(outer_attribs):
    doc, outer = _nested_minsert_doc(outer_attribs)
    _assert_same_points(_actual_nested_lines(doc), _expected_nested_lines(doc, outer))


@pytest.mark.parametrize(
    "outer_attribs",
    [
        {"xscale": 2, "yscale": 3},
        {"xscale": 2, "yscale": 3, "rotation": 10},
    ],
)
def test_nested_sheared_minsert_expands_to_single_inserts(outer_attribs):
    doc, outer = _nested_minsert_doc(outer_attribs)
    actual = _actual_nested_lines(doc)
    # One line per grid cell, not just the first cell and not the old spacing.
    assert len(actual) == 8
    _assert_same_points(actual, _expected_nested_lines(doc, outer))


def test_axis_aligned_nested_minsert_keeps_a_grid_under_non_uniform_scale():
    # Unlike a rotated grid, this spacing stays representable. The nested
    # MINSERT is transformed in place rather than expanded.
    doc = ezdxf.new()
    doc.blocks.new("B").add_line((0, 0), (1, 0))
    doc.blocks.new("O").add_blockref("B", (3, 4)).grid(size=(2, 2), spacing=(4, 5))
    doc.modelspace().add_blockref("O", (100, 0), dxfattribs={"xscale": 2, "yscale": 3})
    from ezdxf.explode import virtual_block_reference_entities

    virtual = list(virtual_block_reference_entities(doc.modelspace()[0]))
    assert len(virtual) == 1
    assert virtual[0].dxftype() == "INSERT"
    assert virtual[0].mcount == 4
    assert virtual[0].dxf.row_spacing == pytest.approx(12)
    assert virtual[0].dxf.column_spacing == pytest.approx(10)


@pytest.mark.parametrize(
    ("inner_attribs", "outer_attribs", "expected_end", "uses_fallback"),
    [
        (
            {"rotation": 30},
            {"xscale": 2},
            (20 * math.cos(math.radians(30)), 5, 0),
            True,
        ),
        (
            {"yscale": 0.5, "rotation": -90},
            {"xscale": 2, "rotation": 90},
            (10, 0, 0),
            False,
        ),
    ],
)
def test_nested_insert_composes_rotation_and_non_uniform_scale(
    inner_attribs, outer_attribs, expected_end, uses_fallback
):
    doc = ezdxf.new()
    doc.blocks.new("INNER").add_line((0, 0), (10, 0))
    doc.blocks.new("MIDDLE").add_blockref("INNER", (0, 0), dxfattribs=inner_attribs)
    outer = doc.modelspace().add_blockref("MIDDLE", (0, 0), dxfattribs=outer_attribs)

    (virtual_entity,) = outer.virtual_entities()
    assert virtual_entity.dxftype() == ("LINE" if uses_fallback else "INSERT")
    (line,) = recursive_decompose([outer])
    assert Vec3(line.dxf.end).isclose(expected_end)
    assert bbox.extents([outer]).extmax.isclose(expected_end)



def _assert_same_matrix(actual, expected):
    for got, want in zip(actual, expected):
        assert got == pytest.approx(want, abs=1e-9)


def _on_ellipse(ellipse, point) -> bool:
    """`point` lies on the ELLIPSE entity."""
    e = ellipse.construction_tool()
    major = Vec3(e.major_axis)
    minor = Vec3(e.minor_axis)
    d = Vec3(point) - Vec3(e.center)
    u = d.dot(major) / major.magnitude_square
    v = d.dot(minor) / minor.magnitude_square
    return math.isclose(u * u + v * v, 1.0, abs_tol=1e-9)


def _edge_ends(hatch):
    points = []
    for boundary_path in hatch.paths:
        for edge in boundary_path.edges:
            points.append(Vec3(edge.start_point))
            points.append(Vec3(edge.end_point))
    return points


class TestKeepSkewedInserts:
    """A nested INSERT which can not represent the transformation of its parent
    INSERT is yielded as virtual INSERT entity if `keep_skewed_inserts` is True.
    """

    @pytest.fixture
    def doc(self):
        doc = ezdxf.new()
        inner = doc.blocks.new("INNER")
        inner.add_text("T", dxfattribs={"insert": (1, 2), "height": 0.5})
        inner.add_arc((0, 0), 2, 10, 120)
        hatch = inner.add_hatch()
        edge_path = hatch.paths.add_edge_path()
        edge_path.add_line((0, 0), (3, 0))
        edge_path.add_arc((0, 0), 3, 0, 90)
        edge_path.add_line((0, 3), (0, 0))
        inner.add_attdef("TAG", (0, -1))
        out = doc.blocks.new("OUT")
        blkref = out.add_blockref("INNER", (4, 1), dxfattribs={"rotation": 30})
        blkref.add_attrib("TAG", "value", (5, 0))
        doc.modelspace().add_blockref(
            "OUT", (10, 20), dxfattribs={"xscale": 2, "yscale": 1}
        )
        return doc

    @staticmethod
    def kept_insert(doc):
        outer = doc.modelspace()[0]
        (virtual_insert,) = outer.virtual_entities(keep_skewed_inserts=True)
        return outer, virtual_insert

    def test_insert_is_yielded_with_composed_matrix(self, doc):
        outer, virtual_insert = self.kept_insert(doc)
        original = doc.blocks.get("OUT")[0]
        assert virtual_insert.dxftype() == "INSERT"
        assert virtual_insert.has_extra_transformation is True
        assert original.has_extra_transformation is False
        _assert_same_matrix(
            virtual_insert.matrix44(), original.matrix44() @ outer.matrix44()
        )

    def test_attribs_at_composed_location(self, doc):
        outer, virtual_insert = self.kept_insert(doc)
        (attrib,) = virtual_insert.attribs
        assert Vec3(attrib.dxf.insert).isclose(outer.matrix44().transform((5, 0)))

    def test_content_at_composed_location(self, doc):
        outer, virtual_insert = self.kept_insert(doc)
        m = doc.blocks.get("OUT")[0].matrix44() @ outer.matrix44()
        text, ellipse, hatch = virtual_insert.virtual_entities()
        assert Vec3(text.dxf.insert).isclose(m.transform((1, 2)))
        arc = doc.blocks.get("INNER")[1]
        assert ellipse.dxftype() == "ELLIPSE"
        assert ellipse.start_point.isclose(m.transform(arc.start_point))
        assert ellipse.end_point.isclose(m.transform(arc.end_point))
        source_hatch = doc.blocks.get("INNER")[2]
        expected = [m.transform(v) for v in _edge_ends(source_hatch)]
        _assert_same_points(_edge_ends(hatch), expected)

    def test_default_yields_transformed_content(self, doc):
        outer = doc.modelspace()[0]
        types = [e.dxftype() for e in outer.virtual_entities()]
        assert types == ["TEXT", "ELLIPSE", "HATCH"]

    def test_copy_keeps_extra_transformation(self, doc):
        _, virtual_insert = self.kept_insert(doc)
        copy = virtual_insert.copy()
        assert copy.has_extra_transformation is True
        _assert_same_matrix(copy.matrix44(), virtual_insert.matrix44())

    def test_transform_composes_extra_transformation(self, doc):
        _, virtual_insert = self.kept_insert(doc)
        expected = virtual_insert.matrix44() @ Matrix44.z_rotate(0.5)
        attrib_location = Matrix44.z_rotate(0.5).transform(
            virtual_insert.attribs[0].dxf.insert
        )
        virtual_insert.transform(Matrix44.z_rotate(0.5))
        _assert_same_matrix(virtual_insert.matrix44(), expected)
        assert Vec3(virtual_insert.attribs[0].dxf.insert).isclose(attrib_location)

    def test_translate_by_wcs_vector(self, doc):
        _, virtual_insert = self.kept_insert(doc)
        expected = virtual_insert.matrix44() @ Matrix44.translate(1, 2, 3)
        virtual_insert.translate(1, 2, 3)
        _assert_same_matrix(virtual_insert.matrix44(), expected)

    def test_export_raises(self, doc):
        _, virtual_insert = self.kept_insert(doc)
        doc.entitydb.add(virtual_insert)
        doc.modelspace().add_entity(virtual_insert)
        with pytest.raises(InsertTransformationError):
            doc.write(io.StringIO())

    def test_skew_in_skew(self):
        doc = ezdxf.new()
        doc.blocks.new("C").add_circle((1, 0), 1)
        doc.blocks.new("B").add_blockref("C", (1, 1), dxfattribs={"rotation": 40})
        doc.blocks.new("A").add_blockref("B", (2, 0), dxfattribs={"rotation": 30})
        outer = doc.modelspace().add_blockref(
            "A", (0, 0), dxfattribs={"xscale": 3, "yscale": 1}
        )
        (b_insert,) = outer.virtual_entities(keep_skewed_inserts=True)
        (c_insert,) = b_insert.virtual_entities(keep_skewed_inserts=True)
        assert c_insert.dxftype() == "INSERT"
        expected = (
            doc.blocks.get("B")[0].matrix44()
            @ doc.blocks.get("A")[0].matrix44()
            @ outer.matrix44()
        )
        _assert_same_matrix(c_insert.matrix44(), expected)

    def test_rotated_minsert_cells_and_attribs(self):
        doc = ezdxf.new()
        doc.blocks.new("C").add_line((0, 0), (1, 0))
        minsert = doc.blocks.new("O").add_blockref(
            "C", (3, 4), dxfattribs={"rotation": 20}
        )
        minsert.add_attrib("TAG", "value", (3, 3))
        minsert.grid(size=(1, 3), spacing=(1, 5))
        outer = doc.modelspace().add_blockref(
            "O", (100, 0), dxfattribs={"xscale": 2, "yscale": 1}
        )
        (virtual_minsert,) = outer.virtual_entities(keep_skewed_inserts=True)
        assert virtual_minsert.mcount == 3
        m = outer.matrix44()
        cells = list(minsert.multi_insert())
        virtual_cells = list(virtual_minsert.multi_insert())
        assert len(virtual_cells) == 3
        for cell, virtual_cell in zip(cells, virtual_cells):
            _assert_same_matrix(virtual_cell.matrix44(), cell.matrix44() @ m)
            assert Vec3(virtual_cell.attribs[0].dxf.insert).isclose(
                m.transform(cell.attribs[0].dxf.insert)
            )

    def test_minsert_cells_holding_a_rotated_block(self):
        doc = ezdxf.new()
        doc.blocks.new("C").add_circle((1, 0), 1)
        doc.blocks.new("IN").add_blockref("C", (1, 1), dxfattribs={"rotation": 30})
        minsert = doc.blocks.new("O").add_blockref("IN", (3, 4))
        minsert.grid(size=(2, 2), spacing=(4, 5))
        outer = doc.modelspace().add_blockref(
            "O", (100, 0), dxfattribs={"xscale": 2, "yscale": 1}
        )
        (virtual_minsert,) = outer.virtual_entities(keep_skewed_inserts=True)
        # An axis aligned grid stays a MINSERT under non-uniform scaling.
        assert virtual_minsert.has_extra_transformation is False
        inner = doc.blocks.get("IN")[0].matrix44()
        cells = list(minsert.multi_insert())
        virtual_cells = list(virtual_minsert.multi_insert())
        assert len(virtual_cells) == 4
        for cell, virtual_cell in zip(cells, virtual_cells):
            (nested,) = virtual_cell.virtual_entities(keep_skewed_inserts=True)
            assert nested.has_extra_transformation is True
            expected = inner @ cell.matrix44() @ outer.matrix44()
            _assert_same_matrix(nested.matrix44(), expected)


    @pytest.mark.parametrize("keep", [True, False])
    @pytest.mark.parametrize("angle", [45, 135])
    def test_circle_in_skew_with_equal_axes_is_an_ellipse(self, keep, angle):
        doc = ezdxf.new()
        doc.blocks.new("C").add_circle((2, 0), 1)
        doc.blocks.new("OUT").add_blockref("C", (0, 0), dxfattribs={"rotation": angle})
        outer = doc.modelspace().add_blockref(
            "OUT", (0, 0), dxfattribs={"xscale": 2, "yscale": 1}
        )
        entities = list(outer.virtual_entities(keep_skewed_inserts=keep))
        if keep:
            (insert,) = entities
            entities = list(insert.virtual_entities())
        (ellipse,) = entities
        assert ellipse.dxftype() == "ELLIPSE"
        m = doc.blocks.get("OUT")[0].matrix44() @ outer.matrix44()
        for t in range(0, 360, 30):
            p = m.transform((2 + math.cos(math.radians(t)), math.sin(math.radians(t))))
            assert _on_ellipse(ellipse, p), t


if __name__ == "__main__":
    pytest.main([__file__])
