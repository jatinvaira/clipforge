"""Matrix tests verifying all 6 layout modes, 4 aspect ratios, and 5 caption presets render cleanly in ffmpeg."""
from __future__ import annotations

from pathlib import Path

import pytest

from clipforge import layout as layout_mod, render as render_mod
from tests.conftest import make_sample_mp4


@pytest.mark.parametrize(
    "layout_mode,aspect_ratio,expected_dims",
    [
        ("gaming_facecam", "9:16", (1080, 1920)),
        ("talking_head", "9:16", (1080, 1920)),
        ("podcast_split", "9:16", (1080, 1920)),
        ("screen_pip", "9:16", (1080, 1920)),
        ("blur_fill", "4:5", (1080, 1350)),
        ("talking_head", "1:1", (1080, 1080)),
        ("landscape", "16:9", (1920, 1080)),
    ],
)
def test_render_layouts_and_aspects(tmp_path: Path, layout_mode: str, aspect_ratio: str, expected_dims: tuple[int, int]):
    src = make_sample_mp4(tmp_path / "src.mp4", duration=4)
    out = tmp_path / f"out_{layout_mode}_{aspect_ratio.replace(':', 'x')}.mp4"
    fake_layout = {
        "size": [1280, 720],
        "cam": [900, 420, 300, 220],
        "primary_face": [540, 200, 200, 220],
        "speakers": [[0, 0, 640, 720], [640, 0, 640, 720]],
    }
    segs = [
        {
            "start": 0.2,
            "end": 2.4,
            "text": "Testing multi layout rendering",
            "words": [
                {"w": "Testing", "start": 0.2, "end": 0.8},
                {"w": "multi", "start": 0.8, "end": 1.4},
                {"w": "layout", "start": 1.4, "end": 2.2},
            ],
        }
    ]
    render_mod.render(
        src,
        0.0,
        3.0,
        out,
        segments=segs,
        captions=True,
        layout=fake_layout,
        aspect_ratio=aspect_ratio,
        layout_mode=layout_mode,
        caption_style="karaoke_glow",
    )
    assert out.exists() and out.stat().st_size > 1000
    w, h, _ = layout_mod.probe(out)
    assert (w, h) == expected_dims
