from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from spriteforge.core.animation import add_or_update_keyframe, apply_preset, interpolate_pose
from spriteforge.core.engine import SpriteForgeEngine
from spriteforge.core.models import Background, ExportSettings, Keyframe, Layer, Pose, Project, Vec2
from spriteforge.core.project import load_project, save_project


def make_project(tmp_path: Path) -> Project:
    assets = tmp_path / "assets"
    assets.mkdir()
    Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(assets / "hero.png")
    Image.new("RGBA", (8, 8), (0, 0, 255, 255)).save(assets / "preview.png")
    project = Project(
        name="Teste",
        canvas_width=32,
        canvas_height=32,
        fps=10,
        frame_count=4,
        background=Background(mode="solid", color="#101820", include_in_export=False),
        export=ExportSettings(output_dir="dist", name="hero", columns=2, padding=1),
        base_dir=tmp_path,
    )
    project.layers = [
        Layer(id="hero", name="Hero", path="assets/hero.png", position=Vec2(16, 16)),
        Layer(id="preview", name="Preview", path="assets/preview.png", position=Vec2(16, 16), preview_only=True),
    ]
    return project


def test_project_round_trip(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    add_or_update_keyframe(project.layers[0], 0, Pose(position=Vec2(8, 8)))
    add_or_update_keyframe(project.layers[0], 3, Pose(position=Vec2(24, 24)))
    path = save_project(project, tmp_path / "test.sforge")
    loaded = load_project(path)
    assert loaded.to_dict() == project.to_dict()
    assert loaded.base_dir == tmp_path
    assert loaded.layers[0].keyframes[0].position.x == 8


def test_interpolation_and_presets() -> None:
    layer = Layer(id="hero", name="Hero", path="hero.png", position=Vec2(0, 0))
    layer.keyframes = [
        Keyframe(frame=0, position=Vec2(0, 0), scale=Vec2(1, 1)),
        Keyframe(frame=10, position=Vec2(10, 20), scale=Vec2(2, 3), easing="linear"),
    ]
    pose = interpolate_pose(layer, 5)
    assert pose.position.x == 5
    assert pose.position.y == 10
    assert pose.scale.x == 1.5
    apply_preset(layer, "jump", 12)
    assert len(layer.keyframes) == 5
    assert layer.keyframes[0].frame == 0
    assert layer.keyframes[-1].frame == 11


def test_preview_background_and_preview_only_layer(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    engine = SpriteForgeEngine(project)
    preview = engine.render_frame(0)
    exported = engine.render_frame(0, for_export=True)
    assert preview.getpixel((0, 0))[3] == 255
    assert exported.getpixel((0, 0))[3] == 0
    assert exported.getpixel((16, 16))[:3] == (255, 0, 0)


def test_sheet_sequence_and_gif_exports(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    add_or_update_keyframe(project.layers[0], 0, Pose(position=Vec2(10, 16)))
    add_or_update_keyframe(project.layers[0], 3, Pose(position=Vec2(22, 16)))
    engine = SpriteForgeEngine(project)
    sheet = engine.export()
    assert sheet.primary_file.name == "hero.png"
    atlas = Image.open(sheet.primary_file)
    assert atlas.size == (65, 65)
    metadata = json.loads(sheet.metadata.read_text())
    assert len(metadata["frames"]) == 4
    assert metadata["columns"] == 2
    sequence = engine.export(format_name="frames", output_dir=tmp_path / "sequence")
    assert len(list((tmp_path / "sequence").glob("hero_*.png"))) == 4
    gif = engine.export(format_name="gif", output_dir=tmp_path / "gif")
    with Image.open(gif.primary_file) as image:
        assert image.format == "GIF"
        assert image.n_frames == 4


def test_input_override(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    override = tmp_path / "override"
    override.mkdir()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(override / "hero.png")
    Image.new("RGBA", (8, 8), (0, 0, 255, 255)).save(override / "preview.png")
    engine = SpriteForgeEngine(project)
    result = engine.export(input_dir=override, output_dir=tmp_path / "override-dist")
    with Image.open(result.primary_file) as atlas:
        assert atlas.getpixel((16, 16))[:3] == (0, 255, 0)


def test_sway_and_rotation_render(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    layer = project.layers[0]
    layer.rotation = 25
    layer.sway.enabled = True
    layer.sway.amplitude = 3
    layer.sway.frequency = 1.2
    image = SpriteForgeEngine(project).render_frame(2)
    assert image.size == (32, 32)
    assert image.getbbox() is not None
