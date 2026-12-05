from __future__ import annotations

import base64
import io
import json
import shutil

import pytest
from PIL import Image

from spriteforge.core.errors import SpriteForgeError
from spriteforge.core.webproject import load_web_project, select_animation, select_character
from spriteforge.core.webrender import RenderOptions, WebRenderer, export_render, infer_format

RED = (255, 0, 0, 255)
GREEN = (0, 255, 0, 255)
BLUE = (0, 0, 255, 255)
TRANSPARENT = (0, 0, 0, 0)


def data_url(color, size=(2, 2)):
    img = Image.new("RGBA", size, color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def transform(x, y, **overrides):
    base = {"x": x, "y": y, "scaleX": 1, "scaleY": 1, "rotation": 0, "opacity": 1, "visible": True, "flipX": False}
    base.update(overrides)
    return base


def make_project(tmp_path):
    project = {
        "version": 1,
        "characters": [
            {
                "id": "char1",
                "name": "Herói",
                "canvasWidth": 4,
                "canvasHeight": 4,
                "background": {"mode": "checker", "color": "#1c1c1c", "imageSrc": None, "showInExport": False},
                "assets": [
                    {"id": "a2", "name": "Cenário", "src": data_url(GREEN), "width": 2, "height": 2},
                    {"id": "a1", "name": "Boneco", "src": data_url(RED), "width": 2, "height": 2},
                ],
                "animations": [
                    {
                        "id": "an1",
                        "name": "Idle",
                        "fps": 2,
                        "loop": True,
                        "frames": [
                            {"id": "f1", "transforms": {"a2": transform(1, 1), "a1": transform(2, 2)}},
                            {"id": "f2", "transforms": {"a2": transform(1, 1), "a1": transform(3, 2)}},
                        ],
                    }
                ],
            }
        ],
    }
    path = tmp_path / "proj.json"
    path.write_text(json.dumps(project), encoding="utf-8")
    return path


def make_renderer(tmp_path, **options):
    project = load_web_project(make_project(tmp_path))
    character = select_character(project, None)
    animation = select_animation(character, None)
    opts = RenderOptions(assets_dir=tmp_path, ignore_assets={"cenário"}, **options)
    return WebRenderer(character, animation, opts)


def test_load_and_select(tmp_path):
    project = load_web_project(make_project(tmp_path))
    character = select_character(project, "herói")
    assert character.name == "Herói"
    assert select_animation(character, "idle").name == "Idle"
    with pytest.raises(SpriteForgeError):
        select_character(project, "inexistente")
    with pytest.raises(SpriteForgeError):
        select_animation(character, "inexistente")


def test_render_center_position_and_ignore(tmp_path):
    renderer = make_renderer(tmp_path)
    frame = renderer.render(0)
    assert frame.size == (4, 4)
    assert frame.getpixel((1, 1)) == RED
    assert frame.getpixel((2, 2)) == RED
    assert frame.getpixel((0, 0)) == TRANSPARENT


def test_animation_advances_frames(tmp_path):
    renderer = make_renderer(tmp_path)
    assert renderer.count == 2
    frame = renderer.render(1)
    assert frame.getpixel((2, 1)) == RED
    assert frame.getpixel((1, 1)) == TRANSPARENT


def test_scale_and_opacity(tmp_path):
    renderer = make_renderer(tmp_path, scale=2)
    frame = renderer.render(0)
    assert frame.size == (8, 8)
    assert frame.getpixel((2, 2)) == RED


def test_scrolling_background_offsets(tmp_path):
    bg = tmp_path / "bg.png"
    Image.new("RGBA", (4, 4), BLUE).save(bg)
    renderer = make_renderer(tmp_path, background_path=bg, background_vx=-2)
    first = renderer.render(0)
    second = renderer.render(1)
    assert first.getpixel((3, 3)) == BLUE
    assert second.getpixel((3, 3)) == TRANSPARENT
    assert second.getpixel((0, 0)) == BLUE


def test_background_loop_tiles_canvas(tmp_path):
    bg = tmp_path / "bg.png"
    Image.new("RGBA", (2, 2), BLUE).save(bg)
    renderer = make_renderer(tmp_path, background_path=bg, background_loop=True)
    frame = renderer.render(0)
    assert frame.getpixel((3, 3)) == BLUE
    assert frame.getpixel((0, 0)) == BLUE


def test_no_background_ignores_solid(tmp_path):
    path = make_project(tmp_path)
    data = json.loads(path.read_text())
    data["characters"][0]["background"] = {"mode": "solid", "color": "#ff00ff", "imageSrc": None, "showInExport": True}
    path.write_text(json.dumps(data))
    project = load_web_project(path)
    character = select_character(project, None)
    animation = select_animation(character, None)
    renderer = WebRenderer(
        character,
        animation,
        RenderOptions(assets_dir=tmp_path, no_background=True, ignore_assets={"cenário"}),
    )
    assert renderer.render(0).getpixel((0, 0)) == TRANSPARENT


def test_export_frame_sequence(tmp_path):
    renderer = make_renderer(tmp_path)
    files = export_render(renderer, tmp_path / "out_frames", "frames")
    assert len(files) == 2
    assert all(f.is_file() for f in files)


def test_export_apng_and_gif(tmp_path):
    renderer = make_renderer(tmp_path)
    apng = export_render(renderer, tmp_path / "out.apng", "apng")[0]
    gif = export_render(renderer, tmp_path / "out.gif", "gif")[0]
    assert Image.open(apng).n_frames == 2
    assert Image.open(gif).n_frames == 2


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg indisponível")
def test_export_mp4_and_webm(tmp_path):
    renderer = make_renderer(tmp_path)
    mp4 = export_render(renderer, tmp_path / "out.mp4", "mp4")[0]
    webm = export_render(renderer, tmp_path / "out.webm", "webm")[0]
    assert mp4.stat().st_size > 0
    assert webm.stat().st_size > 0


def test_infer_format(tmp_path):
    assert infer_format(tmp_path / "a.mp4") == "mp4"
    assert infer_format(tmp_path / "a.webm") == "webm"
    assert infer_format(tmp_path / "a.gif") == "gif"
    assert infer_format(tmp_path / "a.png") == "apng"
    assert infer_format(tmp_path / "pasta") == "frames"
    with pytest.raises(SpriteForgeError):
        infer_format(tmp_path / "a.avi")


def test_variant_escolhe_a_imagem_do_frame(tmp_path):
    """Asset com variações (ex.: bocas): cada frame escolhe a imagem por transform['variant']."""
    project = {
        "characters": [
            {
                "id": "c",
                "name": "C",
                "canvasWidth": 4,
                "canvasHeight": 4,
                "background": {},
                "assets": [
                    {
                        "id": "boca",
                        "name": "Boca",
                        "src": data_url(RED),
                        "width": 2,
                        "height": 2,
                        "variants": [
                            {"id": "v1", "name": "Boca 2", "src": data_url(GREEN), "width": 2, "height": 2},
                            {"id": "v2", "name": "Boca 3", "src": data_url(BLUE), "width": 2, "height": 2},
                        ],
                    }
                ],
                "animations": [
                    {
                        "id": "a",
                        "name": "Fala",
                        "fps": 1,
                        "loop": True,
                        "frames": [
                            {"id": f"f{i}", "transforms": {"boca": transform(2, 2, **({"variant": v} if v is not None else {}))}}
                            for i, v in enumerate([None, 1, 2, 99])
                        ],
                    }
                ],
            }
        ]
    }
    path = tmp_path / "p.json"
    path.write_text(json.dumps(project), encoding="utf-8")
    web = load_web_project(path)
    character = select_character(web, None)
    animation = select_animation(character, None)
    renderer = WebRenderer(character, animation, RenderOptions(scale=1, assets_dir=tmp_path))
    assert renderer.render(0).getpixel((2, 2)) == RED
    assert renderer.render(1).getpixel((2, 2)) == GREEN
    assert renderer.render(2).getpixel((2, 2)) == BLUE
    assert renderer.render(3).getpixel((2, 2)) == RED  # variação inexistente -> principal
