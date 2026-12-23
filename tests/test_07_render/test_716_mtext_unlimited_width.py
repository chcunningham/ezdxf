# Copyright (c) 2026, Manfred Moitzi
# License: MIT License
import pytest

import ezdxf
from ezdxf.entities.mtext import ColumnType, MTextColumns
from ezdxf.tools import text_layout as tl
from ezdxf.tools.text_size import WordSizeDetector


@pytest.fixture(scope="module")
def msp():
    return ezdxf.new().modelspace()


def layout_of(msp, text: str, **attribs):
    mtext = msp.add_mtext(text, dxfattribs={"char_height": 1.0, **attribs})
    detector = WordSizeDetector()
    return detector.measure(mtext), detector.word_boxes()


def line_count(boxes) -> int:
    return len({round(lower_left.y, 3) for lower_left, _ in boxes})


@pytest.mark.parametrize("attachment_point", [1, 2, 3])
@pytest.mark.parametrize(
    "text",
    [
        r"{\H3x;LARGE INLINE TEXT}",
        r"{\W2;WIDE INLINE TEXT}",
        r"{\H3x;C:\\NEW PLAN}",
        "TAB\tTAB\tTAB",
        r"\pi4,l4,r4;INDENTED PARAGRAPH TEXT",
        r"\pqj;{\H3x;JUSTIFIED PARAGRAPH TEXT}",
    ],
)
def test_mtext_without_width_does_not_wrap(msp, text, attachment_point):
    _, boxes = layout_of(msp, text, attachment_point=attachment_point)
    assert line_count(boxes) == 1


def test_mtext_with_width_does_wrap(msp):
    _, boxes = layout_of(msp, r"{\H3x;LARGE INLINE TEXT}", width=10)
    assert line_count(boxes) == 3


@pytest.mark.parametrize("text", ["ONE TWO", r"{\H3x;ONE TWO}", r"{\H0.5x;ONE TWO}"])
def test_column_width_is_the_width_of_the_longest_line(msp, text):
    layout, boxes = layout_of(msp, r"A\P" + text + r"\P\PB")
    right = max(upper_right.x for _, upper_right in boxes)
    assert layout.total_width == pytest.approx(right)


def test_lines_are_aligned_to_the_longest_line(msp):
    # large text is not included in the estimated MTEXT width
    text = r"A\P{\H3x;LONGEST LINE}"
    layout, boxes = layout_of(msp, text, attachment_point=2)
    assert line_count(boxes) == 2
    lower_left, upper_right = boxes[0]
    assert (lower_left.x + upper_right.x) / 2 == pytest.approx(layout.total_width / 2)

    layout, boxes = layout_of(msp, text, attachment_point=3)
    assert boxes[0][1].x == pytest.approx(layout.total_width)
    assert boxes[-1][1].x == pytest.approx(layout.total_width)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("A\tB\tC\tD", [0, 4, 8, 12]),
        (r"\pl10;A" "\tB\tC", [10, 12, 16]),
        (r"\pi20,l0;A" "\tB\tC", [20, 24, 28]),
        (r"\pi-10,l0;A" "\tB\tC", [-10, 4, 8]),
        (r"\pxt100;A" "\tB\tC\tD", [0, 100, 104, 108]),
        (r"\pxtr10;AAAAAAAA" "\tLONGWORD\tX", [0, 12, 20]),
    ],
)
def test_default_tab_stops_are_not_limited(msp, text, expected):
    _, boxes = layout_of(msp, text)
    assert [lower_left.x for lower_left, _ in boxes] == pytest.approx(expected)
    _, boxes = layout_of(msp, text, width=300)
    assert [lower_left.x for lower_left, _ in boxes] == pytest.approx(expected)


def test_text_ends_at_a_default_tab_stop(msp):
    # 3 * (4 * 0.7) is not exactly 12 * 0.7
    _, boxes = layout_of(msp, r"\pxtr12;A" "\tB\tC", char_height=0.7)
    assert boxes[1][1].x == pytest.approx(8.4)
    assert boxes[2][0].x == pytest.approx(11.2)


def test_large_inline_text_and_tiny_char_height(msp):
    # must not create tab stops for the whole line in advance
    text = r"{\H250;TEXT" "\t" "TEXT}"
    _, boxes = layout_of(msp, text, char_height=1e-9)
    assert line_count(boxes) == 1


def test_negative_indent_does_not_reduce_the_width(msp):
    layout, boxes = layout_of(msp, r"\pl-5;ABC")
    assert layout.total_width == pytest.approx(boxes[0][1].x - boxes[0][0].x)


def test_column_break_without_columns(msp):
    layout, boxes = layout_of(msp, r"{\H3x;LONG LINE}\N{\H5x;BIG}")
    assert len(boxes) == 3
    assert len(layout) == 2


def test_column_type_none(msp):
    mtext = msp.add_mtext(r"{\H3x;AA BB CC}", dxfattribs={"char_height": 1.0})
    mtext._columns = MTextColumns()  # as loaded from a R2018 embedded object
    mtext._columns.column_type = ColumnType.NONE
    detector = WordSizeDetector()
    detector.measure(mtext)
    assert line_count(detector.word_boxes()) == 1


def test_fit_width_without_content():
    layout = tl.Layout(width=float("inf"))
    layout.append_column()
    layout.fit_width()
    assert layout.total_width == 0.0


if __name__ == "__main__":
    pytest.main([__file__])
