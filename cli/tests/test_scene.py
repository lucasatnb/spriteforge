from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from PIL import Image
from typer.testing import CliRunner

from spriteforge.cli import app
from spriteforge.core.errors import SceneError
from spriteforge.core.scene import SceneRenderer, export_scene, load_scene, make_sequence_manifest, scene_from_dict

from .test_webrender import BLUE, GREEN, RED, make_project


runner = CliRunner()


def add_walk_animation(path: Path) -> Path:
    data = json.loads(path.read_text())
    animation = copy.deepcopy(data["characters"][0]["animations"][0])
    animation["id"] = "walk"
    animation["name"] = "Caminhada"
    data["characters"][0]["animations"].append(animation)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def scene_file(tmp_path: Path, **overrides) -> Path:
    source = make_project(tmp_path)
    background = tmp_path / "background.png"
    Image.new("RGBA", (2, 2), BLUE).save(background)
    data = {
        "format": "spriteforge.scene",
        "version": 1,
        "name": "Teste",
        "canvas": {"width": 4, "height": 4},
        "fps": 2,
        "cast": {"main": {"source": str(source), "scale": 1, "x": 2, "y": 4}},
        "background": {"color": "#000000", "layers": [{"src": str(background), "repeat": True}]},
        "shots": [
            {
                "id": "idle",
                "duration": 1,
                "actors": [{"cast": "main", "animation": "Idle"}],
            },
            {
                "id": "walk",
                "duration": 1,
                "autoScroll": True,
                "actors": [
                    {
                        "cast": "main",
                        "animation": "Idle",
                        "driveBackground": True,
                        "move": {"from": {"x": 1, "y": 4}, "to": {"x": 3, "y": 4}},
                    }
                ],
                "transition": {"type": "fade", "duration": 0.5},
            },
        ],
    }
    data.update(overrides)
    path = tmp_path / "test.scene.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_scene_loads_and_renders_multiple_shots(tmp_path: Path) -> None:
    scene = load_scene(scene_file(tmp_path))
    renderer = SceneRenderer(scene)
    assert scene.duration == 2
    assert renderer.count == 4
    assert renderer.render(0).size == (4, 4)
    assert renderer.render(2).size == (4, 4)
    assert renderer.metadata()["shots"][1]["auto_scroll"] is True


def test_scene_supports_two_actors_and_z_order(tmp_path: Path) -> None:
    source = make_project(tmp_path)
    data = {
        "format": "spriteforge.scene",
        "version": 1,
        "canvas": {"width": 4, "height": 4},
        "fps": 1,
        "cast": {"one": {"source": str(source), "scale": 1}, "two": {"source": str(source), "scale": 1}},
        "shots": [
            {
                "duration": 1,
                "actors": [
                    {"cast": "one", "animation": "Idle", "z": 2},
                    {"cast": "two", "animation": "Idle", "z": 1, "flip": True},
                ],
            }
        ],
    }
    scene = scene_from_dict(data, tmp_path)
    assert len(scene.shots[0].actors) == 2
    assert SceneRenderer(scene).render(0).size == (4, 4)


def test_scene_fade_transition_blends_frames(tmp_path: Path) -> None:
    source = make_project(tmp_path)
    data = {
        "format": "spriteforge.scene",
        "version": 1,
        "canvas": {"width": 2, "height": 2},
        "fps": 2,
        "cast": {"main": {"source": str(source)}},
        "shots": [
            {"duration": 1, "background": {"color": "#ff0000"}, "actors": []},
            {
                "duration": 1,
                "background": {"color": "#0000ff"},
                "actors": [],
                "transition": {"type": "fade", "duration": 1},
            },
        ],
    }
    renderer = SceneRenderer(scene_from_dict(data, tmp_path))
    assert renderer.render(2).getpixel((0, 0)) == (255, 0, 0, 255)
    middle = renderer.render(3).getpixel((0, 0))
    assert middle[0] in (127, 128) and middle[2] in (127, 128)
    assert 254 <= middle[0] + middle[2] <= 255


def test_scene_camera_and_scale(tmp_path: Path) -> None:
    path = scene_file(tmp_path)
    data = json.loads(path.read_text())
    data["shots"][0]["camera"] = {"from": {"zoom": 1}, "to": {"zoom": 1.5}}
    scene = scene_from_dict(data, tmp_path)
    renderer = SceneRenderer(scene, scale=2)
    assert renderer.render(0).size == (8, 8)
    assert renderer.render(1).size == (8, 8)


def test_scene_export_writes_manifest_metadata(tmp_path: Path) -> None:
    renderer = SceneRenderer(load_scene(scene_file(tmp_path)))
    output = tmp_path / "frames"
    files = export_scene(renderer, output, "frames")
    assert (output / "cena.resultado").is_file()
    assert len(files) == 5
    metadata = json.loads((output / "cena.resultado").read_text())
    assert metadata["format"] == "spriteforge.resultado"
    assert metadata["cena"]["format"] == "spriteforge.scene"
    with pytest.raises(SceneError):
        export_scene(renderer, output, "frames")


def test_sequence_manifest_marks_locomotion(tmp_path: Path) -> None:
    source = add_walk_animation(make_project(tmp_path))
    data = make_sequence_manifest(source, [("Idle", 1), ("Caminhada", 2)], base_dir=tmp_path)
    scene = scene_from_dict(data, tmp_path)
    assert scene.shots[0].auto_scroll is False
    assert scene.shots[1].auto_scroll is True
    assert scene.shots[1].actors[0].drive_background is True


def test_sequence_cli_and_moves_json(tmp_path: Path) -> None:
    source = add_walk_animation(make_project(tmp_path))
    result = runner.invoke(app, ["moves", str(source), "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["animations"][0]["name"] == "Idle"
    output = tmp_path / "sequence-frames"
    result = runner.invoke(
        app,
        [
            "sequence",
            str(source),
            "--movimentos",
            "Idle:0.5,Caminhada:0.5",
            "--fps",
            "2",
            "--largura",
            "4",
            "--altura",
            "4",
            "--saida",
            str(output),
            "--formato",
            "frames",
        ],
    )
    assert result.exit_code == 0, result.output
    assert (output / "cena.resultado").is_file()


def test_scene_rejects_unknown_animation(tmp_path: Path) -> None:
    path = scene_file(tmp_path)
    data = json.loads(path.read_text())
    data["shots"][0]["actors"][0]["animation"] = "Inexistente"
    path.write_text(json.dumps(data))
    with pytest.raises(SceneError, match="não encontrado"):
        load_scene(path)


def test_scene_init_creates_parent_and_validates(tmp_path: Path) -> None:
    source = make_project(tmp_path)
    destination = tmp_path / "new" / "nested" / "cena.scene.json"
    result = runner.invoke(
        app,
        ["scene", "init", str(source), "--output", str(destination), "--movimentos", "Idle:1"],
    )
    assert result.exit_code == 0, result.output
    assert destination.is_file()
    assert load_scene(destination).shots[0].actors[0].animation.name == "Idle"
    result = runner.invoke(app, ["scene", "validate", str(destination), "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["format"] == "spriteforge.scene"


def test_scene_schema_accepts_example() -> None:
    from jsonschema import Draft202012Validator

    root = Path(__file__).parents[2]
    schema = json.loads((root / "cli" / "schema" / "scene.schema.json").read_text())
    example = json.loads((root / "cli" / "examples" / "cena.scene.json").read_text())
    Draft202012Validator(schema).validate(example)


def test_background_velocity_does_not_restart_between_shots(tmp_path: Path) -> None:
    source = make_project(tmp_path)
    background = tmp_path / "strip.png"
    image = Image.new("RGBA", (2, 1))
    image.putpixel((0, 0), RED)
    image.putpixel((1, 0), GREEN)
    image.save(background)
    data = {
        "format": "spriteforge.scene",
        "version": 1,
        "canvas": {"width": 2, "height": 1},
        "fps": 1,
        "cast": {"main": {"source": str(source)}},
        "background": {
            "color": "#000000",
            "layers": [{"src": str(background), "fit": "stretch", "velocity": {"x": -1, "y": 0}}],
        },
        "shots": [{"duration": 1, "actors": []}, {"duration": 1, "actors": []}],
    }
    renderer = SceneRenderer(scene_from_dict(data, tmp_path))
    assert renderer.render(0).getpixel((0, 0)) == RED
    assert renderer.render(1).getpixel((0, 0)) == GREEN
