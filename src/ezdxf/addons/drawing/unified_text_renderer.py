# Copyright (c) 2023, Manfred Moitzi
# License: MIT License
from __future__ import annotations
from typing import TYPE_CHECKING
from ezdxf.fonts import fonts
from ezdxf.fonts.font_measurements import FontMeasurements

from .text_renderer import TextRenderer

if TYPE_CHECKING:
    from ezdxf.npshapes import NumpyPath2d


class UnifiedTextRenderer(TextRenderer):
    """This text renderer supports .ttf, .ttc, .otf, .shx, .shp and .lff fonts.

    The resolving order for .shx fonts is applied in the RenderContext.add_text_style()
    method.

    """

    def __init__(self) -> None:
        self._font_cache: dict[fonts.FontFace, fonts.AbstractFont] = dict()

    def get_font(self, font_face: fonts.FontFace) -> fonts.AbstractFont:
        try:
            return self._font_cache[font_face]
        except KeyError:
            pass
        font_name = font_face.filename
        if not font_name and font_face.family:
            # same font as used by the MTEXT layout engine to measure the text
            try:
                font_name = fonts.find_font_file_name(font_face)
            except fonts.FontNotFoundError:
                pass  # make_font() returns the last resort font
        abstract_font = fonts.make_font(font_name, 1.0)
        self._font_cache[font_face] = abstract_font
        return abstract_font

    def is_stroke_font(self, font_face: fonts.FontFace) -> bool:
        abstract_font = self.get_font(font_face)
        return abstract_font.font_render_type == fonts.FontRenderType.STROKE

    def get_font_measurements(
        self, font_face: fonts.FontFace, cap_height: float = 1.0
    ) -> FontMeasurements:
        abstract_font = self.get_font(font_face)
        return abstract_font.measurements.scale(cap_height)

    def get_text_path(
        self, text: str, font_face: fonts.FontFace, cap_height: float = 1.0
    ) -> NumpyPath2d:
        abstract_font = self.get_font(font_face)
        return abstract_font.text_path_ex(text, cap_height)

    def get_text_glyph_paths(
        self, text: str, font_face: fonts.FontFace, cap_height: float = 1.0
    ) -> list[NumpyPath2d]:
        abstract_font = self.get_font(font_face)
        return abstract_font.text_glyph_paths(text, cap_height)

    def get_text_line_width(
        self,
        text: str,
        font_face: fonts.FontFace,
        cap_height: float = 1.0,
    ) -> float:
        abstract_font = self.get_font(font_face)
        return abstract_font.text_width_ex(text, cap_height)
