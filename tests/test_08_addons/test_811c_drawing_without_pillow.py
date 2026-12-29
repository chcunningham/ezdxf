# Copyright (c) 2026, Manfred Moitzi
# License: MIT License
import subprocess
import sys

# Pillow is blocked: any import of it raises ImportError.
SCRIPT = """
import sys
sys.modules["PIL"] = None

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import Configuration, ImagePolicy
from ezdxf.addons.drawing.debug_backend import BasicBackend

doc = ezdxf.new()
msp = doc.modelspace()
image_def = doc.add_image_def(filename="does-not-exist.png", size_in_pixel=(64, 32))
msp.add_image(image_def, insert=(0, 0), size_in_units=(6.4, 3.2))
msp.add_line((0, 0), (1, 1))
backend = BasicBackend()
config = Configuration(image_policy=ImagePolicy.RECT)
Frontend(RenderContext(doc), backend, config).draw_layout(msp)
print(len(backend.collector))
"""


def test_drawing_add_on_draws_without_pillow():
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert int(result.stdout) > 0
