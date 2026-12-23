#  Copyright (c) 2026, Manfred Moitzi
#  License: MIT License
import pytest

from ezdxf.addons.drawing.unified_text_renderer import UnifiedTextRenderer
from ezdxf.fonts import fonts
from ezdxf.fonts.font_manager import FontManager


def test_unknown_font_family_is_rendered_by_fallback_font():
    # The MTEXT layout engine uses the fallback font to measure the text.
    font = UnifiedTextRenderer().get_font(fonts.FontFace(family="Unknown"))
    assert font.name == fonts.font_manager.fallback_font_name()


def test_italic_style_of_font_family_is_rendered():
    font_face = fonts.FontFace(family="Open Sans", style="Italic")
    font = UnifiedTextRenderer().get_font(font_face)
    assert font.name == "OpenSans-Italic.ttf"


def test_system_without_fonts_uses_last_resort_font(monkeypatch):
    monkeypatch.setattr(fonts, "font_manager", FontManager())
    font = UnifiedTextRenderer().get_font(fonts.FontFace(family="Unknown"))
    assert font.name == fonts.MONOSPACE


if __name__ == "__main__":
    pytest.main([__file__])
