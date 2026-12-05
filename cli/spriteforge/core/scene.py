from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator

from PIL import Image

from .errors import SceneError, SpriteForgeError
from .pastas import EXT_VIDEO, achar_fundo_por_nome
from .renderer import composite_at
from .video import VideoClip, open_clip
from .webproject import (
    WebAnimation,
    WebCharacter,
    load_image_source,
    load_web_project,
    select_animation,
    select_character,
)
from .webrender import RenderOptions, WebRenderer, export_render, hex_to_rgba, infer_format

SCENE_FORMAT = "spriteforge.scene"
SCENE_VERSION = 1

_EASINGS = {
    "linear": lambda value: value,
    "ease_in": lambda value: value * value,
    "ease_out": lambda value: 1 - (1 - value) * (1 - value),
    "ease_in_out": lambda value: 3 * value * value - 2 * value * value * value,
}


def _clamp(value: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
    return min(maximum, max(minimum, value))


def _ease(name: str, value: float) -> float:
    try:
        return _EASINGS[name](_clamp(value))
    except KeyError as exc:
        raise SceneError(f"Easing desconhecido: {name}. Use {', '.join(_EASINGS)}.") from exc


def _number(value: Any, default: float, label: str) -> float:
    if value is None:
        return default
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise SceneError(f"{label} precisa ser numérico.") from exc
    if not math.isfinite(result):
        raise SceneError(f"{label} precisa ser finito.")
    return result


def _positive(value: Any, default: float, label: str) -> float:
    result = _number(value, default, label)
    if result <= 0:
        raise SceneError(f"{label} precisa ser maior que zero.")
    return result


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "sim", "on"}
    return bool(value)


def _vec(value: Any, default: tuple[float, float] = (0.0, 0.0), label: str = "vetor") -> tuple[float, float]:
    if value is None:
        return default
    if isinstance(value, dict):
        return (
            _number(value.get("x"), default[0], f"{label}.x"),
            _number(value.get("y"), default[1], f"{label}.y"),
        )
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return (_number(value[0], default[0], f"{label}[0]"), _number(value[1], default[1], f"{label}[1]"))
    raise SceneError(f"{label} precisa ser um objeto {{x, y}} ou uma lista [x, y].")


def _names(value: Any) -> set[str]:
    if value is None:
        return set()
    values = value.split(",") if isinstance(value, str) else value
    if not isinstance(values, (list, tuple, set)):
        raise SceneError("ignoreAssets precisa ser uma lista ou texto separado por vírgulas.")
    return {str(item).strip().lower() for item in values if str(item).strip()}


def _slug(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-") or "shot"


def is_locomotion(name: str) -> bool:
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return any(token in normalized for token in ("walk", "caminh", "run", "corrid", "andar", "sprint"))


@dataclass(slots=True)
class CastMember:
    id: str
    source: Path
    character: WebCharacter
    scale: float
    x: float
    y: float
    anchor: tuple[float, float]
    opacity: float
    ignore_assets: set[str]


@dataclass(slots=True)
class BackgroundLayer:
    src: str
    image: Image.Image
    fit: str = "cover"
    repeat: bool = True
    parallax: float = 1.0
    velocity: tuple[float, float] = (0.0, 0.0)
    offset: tuple[float, float] = (0.0, 0.0)
    scale: float = 1.0
    opacity: float = 1.0
    # Arquivo no disco (None quando a imagem veio embutida em data URL) e, para mp4/webm, o vídeo decodificável.
    path: Path | None = None
    video: VideoClip | None = None
    video_loop: bool = True


@dataclass(slots=True)
class SceneBackground:
    color: str = "#101827"
    layers: list[BackgroundLayer] = field(default_factory=list)


@dataclass(slots=True)
class CameraPose:
    x: float = 0.0
    y: float = 0.0
    zoom: float = 1.0


@dataclass(slots=True)
class Actor:
    cast: CastMember
    animation: WebAnimation
    x: float
    y: float
    scale: float
    opacity: float
    rotation: float
    flip: bool
    z: int
    anchor: tuple[float, float]
    move_from: tuple[float, float] | None = None
    move_to: tuple[float, float] | None = None
    move_easing: str = "linear"
    drive_background: bool = False
    visible: bool = True
    ignore_assets: set[str] = field(default_factory=set)

    def position_at(self, seconds: float, duration: float) -> tuple[float, float]:
        if self.move_from is None or self.move_to is None:
            return self.x, self.y
        amount = _ease(self.move_easing, seconds / max(duration, 1e-9))
        return (
            self.move_from[0] + (self.move_to[0] - self.move_from[0]) * amount,
            self.move_from[1] + (self.move_to[1] - self.move_from[1]) * amount,
        )

    @property
    def travel(self) -> tuple[float, float]:
        if self.move_from is None or self.move_to is None:
            return (0.0, 0.0)
        return (self.move_to[0] - self.move_from[0], self.move_to[1] - self.move_from[1])


@dataclass(slots=True)
class Shot:
    id: str
    duration: float
    background: SceneBackground
    actors: list[Actor]
    scroll: tuple[float, float] = (0.0, 0.0)
    auto_scroll: bool = False
    camera_from: CameraPose = field(default_factory=CameraPose)
    camera_to: CameraPose = field(default_factory=CameraPose)
    camera_easing: str = "linear"
    transition: str = "cut"
    transition_duration: float = 0.0
    transition_easing: str = "linear"


@dataclass(slots=True)
class Scene:
    name: str
    width: int
    height: int
    fps: float
    loop: bool
    cast: dict[str, CastMember]
    shots: list[Shot]
    base_dir: Path
    output: dict[str, Any] = field(default_factory=dict)
    pixelated: bool = True

    @property
    def duration(self) -> float:
        return sum(shot.duration for shot in self.shots)

    def summary(self) -> dict[str, Any]:
        return {
            "format": SCENE_FORMAT,
            "version": SCENE_VERSION,
            "name": self.name,
            "canvas": {"width": self.width, "height": self.height},
            "fps": self.fps,
            "duration_seconds": round(self.duration, 4),
            "frame_count": max(1, round(self.duration * self.fps)),
            "loop": self.loop,
            "cast": [
                {
                    "id": member.id,
                    "character": member.character.name,
                    "source": str(member.source),
                    "animations": [animation.name for animation in member.character.animations],
                }
                for member in self.cast.values()
            ],
            "shots": [
                {
                    "id": shot.id,
                    "duration_seconds": shot.duration,
                    "actors": [
                        {"cast": actor.cast.id, "animation": actor.animation.name, "z": actor.z}
                        for actor in shot.actors
                    ],
                    "background_layers": len(shot.background.layers),
                    "auto_scroll": shot.auto_scroll,
                    "transition": shot.transition,
                }
                for shot in self.shots
            ],
        }


def _resolve_background_file(src: str, base_dir: Path) -> tuple[Path | None, VideoClip | None]:
    """Acha o arquivo do fundo (caminho, relativo à cena ou nome dentro de fundos/) e abre vídeos mp4/webm."""
    if src.startswith("data:"):
        return None, None
    candidate = Path(src).expanduser()
    options = [candidate] if candidate.is_absolute() else [base_dir / candidate]
    found = next((option.resolve() for option in options if option.is_file()), None)
    if found is None:
        found = achar_fundo_por_nome(src)
    if found is None:
        return None, None
    if found.suffix.lower() in EXT_VIDEO:
        try:
            return found, open_clip(found)
        except SpriteForgeError as exc:
            raise SceneError(str(exc)) from exc
    return found, None


def _parse_background(value: Any, base_dir: Path) -> SceneBackground:
    if value is None:
        return SceneBackground()
    if isinstance(value, str):
        value = {"layers": [{"src": value}]}
    if not isinstance(value, dict):
        raise SceneError("background precisa ser um objeto, uma imagem ou null.")
    color = str(value.get("color", "#101827"))
    hex_to_rgba(color)
    raw_layers = value.get("layers")
    if raw_layers is None:
        source = value.get("src", value.get("image"))
        raw_layers = [{"src": source}] if source else []
    if not isinstance(raw_layers, list):
        raise SceneError("background.layers precisa ser uma lista.")
    layers: list[BackgroundLayer] = []
    for index, raw in enumerate(raw_layers):
        if isinstance(raw, str):
            raw = {"src": raw}
        if not isinstance(raw, dict) or not raw.get("src"):
            raise SceneError(f"Camada de fundo {index + 1} precisa ter src.")
        src = str(raw["src"])
        layer_path, video = _resolve_background_file(src, base_dir)
        try:
            if video is not None:
                # O tamanho do vídeo guia o ajuste (cover/contain); os quadros são lidos depois, no tamanho final.
                image = Image.new("RGBA", video.size, (0, 0, 0, 0))
            else:
                image = load_image_source(str(layer_path) if layer_path else src, base_dir).convert("RGBA")
        except (SpriteForgeError, OSError, ValueError) as exc:
            raise SceneError(f"Não foi possível carregar o fundo {src}: {exc}") from exc
        fit = str(raw.get("fit", "cover"))
        if fit not in {"cover", "contain", "stretch"}:
            raise SceneError(f"fit inválido no fundo {src}: {fit}")
        opacity = _number(raw.get("opacity"), 1.0, f"opacity do fundo {src}")
        if not 0 <= opacity <= 1:
            raise SceneError(f"opacity do fundo {src} precisa estar entre 0 e 1.")
        layers.append(
            BackgroundLayer(
                src=src,
                image=image,
                fit=fit,
                repeat=_bool(raw.get("repeat"), True),
                parallax=_number(raw.get("parallax"), 1.0, f"parallax do fundo {src}"),
                velocity=_vec(raw.get("velocity"), label=f"velocity do fundo {src}"),
                offset=_vec(raw.get("offset"), label=f"offset do fundo {src}"),
                scale=_positive(raw.get("scale"), 1.0, f"scale do fundo {src}"),
                opacity=opacity,
                path=layer_path,
                video=video,
                video_loop=_bool(raw.get("loop"), True),
            )
        )
    return SceneBackground(color=color, layers=layers)


def _camera_pose(value: Any, default: CameraPose | None = None) -> CameraPose:
    fallback = default or CameraPose()
    if value is None:
        return fallback
    if not isinstance(value, dict):
        raise SceneError("Cada pose de câmera precisa ser um objeto.")
    zoom = _positive(value.get("zoom"), fallback.zoom, "camera.zoom")
    return CameraPose(
        x=_number(value.get("x"), fallback.x, "camera.x"),
        y=_number(value.get("y"), fallback.y, "camera.y"),
        zoom=zoom,
    )


def _parse_camera(value: Any) -> tuple[CameraPose, CameraPose, str]:
    if value is None:
        return CameraPose(), CameraPose(), "linear"
    if not isinstance(value, dict):
        raise SceneError("camera precisa ser um objeto.")
    start = _camera_pose(value.get("from", value.get("start")))
    end = _camera_pose(value.get("to", value.get("end")), start)
    easing = str(value.get("easing", "linear"))
    _ease(easing, 0.5)
    return start, end, easing


def _parse_transition(value: Any) -> tuple[str, float, str]:
    if value is None:
        return "cut", 0.0, "linear"
    if isinstance(value, str):
        value = {"type": value}
    if not isinstance(value, dict):
        raise SceneError("transition precisa ser um texto ou objeto.")
    kind = str(value.get("type", "fade")).lower()
    if kind not in {"cut", "fade"}:
        raise SceneError(f"Transição não suportada: {kind}. Use cut ou fade.")
    duration = 0.0 if kind == "cut" else _number(value.get("duration"), 0.35, "transition.duration")
    if duration < 0:
        raise SceneError("transition.duration não pode ser negativa.")
    easing = str(value.get("easing", "linear"))
    _ease(easing, 0.5)
    return kind, duration, easing


def scene_from_dict(data: dict[str, Any], base_dir: str | Path = Path.cwd()) -> Scene:
    if not isinstance(data, dict):
        raise SceneError("A cena precisa conter um objeto JSON.")
    if data.get("format") != SCENE_FORMAT:
        raise SceneError(f'format precisa ser "{SCENE_FORMAT}".')
    version = data.get("version", SCENE_VERSION)
    if version != SCENE_VERSION:
        raise SceneError(f"Versão de cena não suportada: {version}")
    root = Path(base_dir).expanduser().resolve()
    canvas = data.get("canvas") or {}
    if not isinstance(canvas, dict):
        raise SceneError("canvas precisa ser um objeto.")
    width = round(_positive(canvas.get("width"), 320, "canvas.width"))
    height = round(_positive(canvas.get("height"), 180, "canvas.height"))
    fps = _positive(data.get("fps"), 12, "fps")
    if fps > 240:
        raise SceneError("fps precisa estar entre 1 e 240.")

    raw_cast = data.get("cast") or {}
    if isinstance(raw_cast, list):
        if any(not isinstance(item, dict) or not item.get("id") for item in raw_cast):
            raise SceneError("Todo item de cast em lista precisa ser um objeto com id.")
        raw_cast = {str(item["id"]): item for item in raw_cast}
    if not isinstance(raw_cast, dict) or not raw_cast:
        raise SceneError("A cena precisa definir ao menos um item em cast.")
    project_cache: dict[Path, Any] = {}
    cast: dict[str, CastMember] = {}
    for cast_id, raw_member in raw_cast.items():
        if not isinstance(raw_member, dict):
            raise SceneError(f"Cast {cast_id} precisa ser um objeto.")
        source_value = raw_member.get("source", raw_member.get("sprite", raw_member.get("path")))
        if not source_value:
            raise SceneError(f"Cast {cast_id} precisa indicar source com um .sprite ou JSON.")
        source = Path(str(source_value)).expanduser()
        if not source.is_absolute():
            source = root / source
        source = source.resolve()
        if not source.is_file():
            raise SceneError(f"Arquivo do cast {cast_id} não encontrado: {source}")
        if source not in project_cache:
            try:
                project_cache[source] = load_web_project(source)
            except (SpriteForgeError, OSError, ValueError) as exc:
                raise SceneError(f"Não foi possível ler o cast {cast_id}: {exc}") from exc
        try:
            character = select_character(project_cache[source], raw_member.get("character"))
        except SpriteForgeError as exc:
            raise SceneError(f"Cast {cast_id}: {exc}") from exc
        default_scale = min(
            height * 0.82 / max(1, character.canvas_height),
            width * 0.82 / max(1, character.canvas_width),
        )
        scale = _positive(raw_member.get("scale"), default_scale, f"cast.{cast_id}.scale")
        opacity = _number(raw_member.get("opacity"), 1.0, f"cast.{cast_id}.opacity")
        if not 0 <= opacity <= 1:
            raise SceneError(f"cast.{cast_id}.opacity precisa estar entre 0 e 1.")
        cast[str(cast_id)] = CastMember(
            id=str(cast_id),
            source=source,
            character=character,
            scale=scale,
            x=_number(raw_member.get("x"), width / 2, f"cast.{cast_id}.x"),
            y=_number(raw_member.get("y"), height * 0.92, f"cast.{cast_id}.y"),
            anchor=_vec(raw_member.get("anchor"), (0.5, 1.0), f"cast.{cast_id}.anchor"),
            opacity=opacity,
            ignore_assets=_names(raw_member.get("ignoreAssets", raw_member.get("ignore_assets"))),
        )

    raw_backgrounds = data.get("backgrounds") or {}
    if not isinstance(raw_backgrounds, dict):
        raise SceneError("backgrounds precisa ser um objeto de nomes para fundos.")
    backgrounds = {name: _parse_background(value, root) for name, value in raw_backgrounds.items()}
    default_background = _parse_background(data.get("background"), root)
    raw_shots = data.get("shots", data.get("sequence"))
    if not isinstance(raw_shots, list) or not raw_shots:
        raise SceneError("A cena precisa ter uma lista shots com pelo menos um shot.")
    shots: list[Shot] = []
    shot_ids: set[str] = set()
    for index, raw_shot in enumerate(raw_shots):
        if not isinstance(raw_shot, dict):
            raise SceneError(f"Shot {index + 1} precisa ser um objeto.")
        shot_id = str(raw_shot.get("id", f"shot-{index + 1:02d}"))
        if shot_id in shot_ids:
            raise SceneError(f"ID de shot duplicado: {shot_id}")
        shot_ids.add(shot_id)
        duration = _positive(raw_shot.get("duration", raw_shot.get("seconds")), 2.0, f"shots[{index}].duration")
        background_value = raw_shot.get("background")
        if isinstance(background_value, str) and background_value in backgrounds:
            background = backgrounds[background_value]
        elif background_value is None:
            background = default_background
        else:
            background = _parse_background(background_value, root)
        raw_actors = raw_shot.get("actors", [])
        if isinstance(raw_actors, dict):
            raw_actors = [raw_actors]
        if not isinstance(raw_actors, list):
            raise SceneError(f"actors do shot {shot_id} precisa ser uma lista.")
        actors: list[Actor] = []
        for actor_index, raw_actor in enumerate(raw_actors):
            if not isinstance(raw_actor, dict):
                raise SceneError(f"Ator {actor_index + 1} do shot {shot_id} precisa ser um objeto.")
            cast_id = str(raw_actor.get("cast", raw_actor.get("character", "")))
            if cast_id not in cast:
                raise SceneError(f"Shot {shot_id}: cast não encontrado: {cast_id}")
            member = cast[cast_id]
            animation_ref = raw_actor.get("animation", raw_actor.get("movement", raw_actor.get("motion")))
            try:
                animation = select_animation(member.character, animation_ref)
            except SpriteForgeError as exc:
                raise SceneError(f"Shot {shot_id}, ator {cast_id}: {exc}") from exc
            actor_scale = _positive(raw_actor.get("scale"), 1.0, f"shot.{shot_id}.actor.scale")
            if raw_actor.get("height") is not None:
                actor_scale = _positive(raw_actor.get("height"), 1.0, f"shot.{shot_id}.actor.height") / (
                    member.character.canvas_height * member.scale
                )
            opacity = _number(raw_actor.get("opacity"), member.opacity, f"shot.{shot_id}.actor.opacity")
            if not 0 <= opacity <= 1:
                raise SceneError(f"Opacidade do ator {cast_id} precisa estar entre 0 e 1.")
            x = _number(raw_actor.get("x"), member.x, f"shot.{shot_id}.actor.x")
            y = _number(raw_actor.get("y"), member.y, f"shot.{shot_id}.actor.y")
            move = raw_actor.get("move")
            if move is not None and not isinstance(move, dict):
                raise SceneError(f"move do ator {cast_id} precisa ser um objeto.")
            move_from = _vec((move or {}).get("from"), (x, y), "move.from") if move is not None else None
            move_to = _vec((move or {}).get("to"), move_from or (x, y), "move.to") if move is not None else None
            move_easing = str((move or {}).get("easing", "linear"))
            _ease(move_easing, 0.5)
            actors.append(
                Actor(
                    cast=member,
                    animation=animation,
                    x=x,
                    y=y,
                    scale=actor_scale,
                    opacity=opacity,
                    rotation=_number(raw_actor.get("rotation"), 0.0, f"shot.{shot_id}.actor.rotation"),
                    flip=_bool(raw_actor.get("flip", raw_actor.get("flipX"))),
                    z=round(_number(raw_actor.get("z"), 0.0, f"shot.{shot_id}.actor.z")),
                    anchor=_vec(raw_actor.get("anchor"), member.anchor, f"shot.{shot_id}.actor.anchor"),
                    move_from=move_from,
                    move_to=move_to,
                    move_easing=move_easing,
                    drive_background=_bool(raw_actor.get("driveBackground", raw_actor.get("drive_background"))),
                    visible=_bool(raw_actor.get("visible"), True),
                    ignore_assets=member.ignore_assets | _names(raw_actor.get("ignoreAssets", raw_actor.get("ignore_assets"))),
                )
            )
        camera_from, camera_to, camera_easing = _parse_camera(raw_shot.get("camera"))
        transition, transition_duration, transition_easing = _parse_transition(raw_shot.get("transition"))
        if transition_duration > duration and transition != "cut":
            raise SceneError(f"A transição do shot {shot_id} não pode ser maior que sua duração.")
        shots.append(
            Shot(
                id=shot_id,
                duration=duration,
                background=background,
                actors=actors,
                scroll=_vec(raw_shot.get("scroll"), label=f"shot.{shot_id}.scroll"),
                auto_scroll=_bool(raw_shot.get("autoScroll", raw_shot.get("auto_scroll"))),
                camera_from=camera_from,
                camera_to=camera_to,
                camera_easing=camera_easing,
                transition=transition,
                transition_duration=transition_duration,
                transition_easing=transition_easing,
            )
        )
    output = data.get("output") or {}
    if not isinstance(output, dict):
        raise SceneError("output precisa ser um objeto.")
    output_format = output.get("format")
    if output_format is not None and str(output_format).lower() not in {"mp4", "webm", "apng", "gif", "frames"}:
        raise SceneError(f"Formato de saída não suportado: {output_format}")
    output_scale = output.get("scale", 1)
    if not isinstance(output_scale, int) or not 1 <= output_scale <= 16:
        raise SceneError("output.scale precisa ser um inteiro entre 1 e 16.")
    return Scene(
        name=str(data.get("name", "SpriteForge Scene")),
        width=width,
        height=height,
        fps=fps,
        loop=_bool(data.get("loop"), True),
        cast=cast,
        shots=shots,
        base_dir=root,
        output=output,
        pixelated=_bool(data.get("pixelated"), True),
    )


def load_scene(path: str | Path) -> Scene:
    scene_path = Path(path).expanduser().resolve()
    try:
        data = json.loads(scene_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SceneError(f"Cena não encontrada: {scene_path}") from exc
    except json.JSONDecodeError as exc:
        raise SceneError(f"JSON inválido em {scene_path}: {exc.msg} (linha {exc.lineno}).") from exc
    except OSError as exc:
        raise SceneError(f"Não foi possível ler a cena {scene_path}: {exc}") from exc
    return scene_from_dict(data, scene_path.parent)


def write_scene(path: str | Path, data: dict[str, Any], force: bool = False) -> Path:
    destination = Path(path).expanduser().resolve()
    if destination.exists() and not force:
        raise SceneError(f"O arquivo {destination} já existe. Use --forcar para substituí-lo.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    scene_from_dict(data, destination.parent)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    return destination


class _BackgroundRuntime:
    def __init__(self, background: SceneBackground, width: int, height: int, pixelated: bool, fps: float = 12.0):
        self.background = background
        self.width = width
        self.height = height
        self.fps = fps
        self.resample = Image.Resampling.NEAREST if pixelated else Image.Resampling.LANCZOS
        self.layers: list[tuple[BackgroundLayer, Image.Image]] = []
        for layer in background.layers:
            source = layer.image
            if layer.fit == "stretch":
                size = (width, height)
            else:
                ratio = (
                    max(width / source.width, height / source.height)
                    if layer.fit == "cover"
                    else min(width / source.width, height / source.height)
                )
                size = (max(1, round(source.width * ratio)), max(1, round(source.height * ratio)))
            size = (max(1, round(size[0] * layer.scale)), max(1, round(size[1] * layer.scale)))
            if layer.video is not None:
                # Vídeo: o quadro certo é escolhido a cada render(); aqui só guardamos o tamanho final.
                self.layers.append((layer, Image.new("RGBA", size, (0, 0, 0, 0))))
                continue
            image = source.resize(size, self.resample)
            if layer.opacity < 1:
                image = image.copy()
                image.putalpha(image.getchannel("A").point(lambda value: round(value * layer.opacity)))
            self.layers.append((layer, image))

    def render(self, seconds: float, scroll: tuple[float, float]) -> Image.Image:
        canvas = Image.new("RGBA", (self.width, self.height), hex_to_rgba(self.background.color))
        for layer, image in self.layers:
            if layer.video is not None:
                image = layer.video.frame_at(seconds, image.size, self.fps, layer.video_loop)
                if layer.opacity < 1:
                    image = image.copy()
                    image.putalpha(image.getchannel("A").point(lambda value: round(value * layer.opacity)))
            ox = round(layer.offset[0] + layer.velocity[0] * seconds + scroll[0] * layer.parallax)
            oy = round(layer.offset[1] + layer.velocity[1] * seconds + scroll[1] * layer.parallax)
            if layer.repeat:
                start_x = ox % image.width - image.width
                start_y = oy % image.height - image.height
                for x in range(start_x, self.width, image.width):
                    for y in range(start_y, self.height, image.height):
                        composite_at(canvas, image, x, y)
            else:
                x = round((self.width - image.width) / 2 + ox)
                y = round((self.height - image.height) / 2 + oy)
                composite_at(canvas, image, x, y)
        return canvas


class _ActorRuntime:
    def __init__(self, actor: Actor, fps: float, duration: float, pixelated: bool):
        self.actor = actor
        self.fps = fps
        self.duration = duration
        self.resample = Image.Resampling.NEAREST if pixelated else Image.Resampling.LANCZOS
        self.renderer = WebRenderer(
            actor.cast.character,
            actor.animation,
            RenderOptions(
                scale=1,
                seconds=duration,
                fps=fps,
                no_background=True,
                ignore_assets=actor.ignore_assets,
                assets_dir=actor.cast.source.parent,
            ),
        )

    def render(self, seconds: float) -> tuple[Image.Image, tuple[float, float]] | None:
        actor = self.actor
        if not actor.visible or actor.opacity <= 0:
            return None
        frame_index = max(0, math.floor(seconds * self.fps + 1e-7))
        image = self.renderer.render(frame_index)
        scale = actor.cast.scale * actor.scale
        size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
        if size != image.size:
            image = image.resize(size, self.resample)
        if actor.flip:
            image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if actor.rotation % 360:
            image = image.rotate(-actor.rotation, expand=True, resample=Image.Resampling.BICUBIC)
        if actor.opacity < 1:
            image = image.copy()
            image.putalpha(image.getchannel("A").point(lambda value: round(value * actor.opacity)))
        return image, actor.position_at(seconds, self.duration)


class _ShotRuntime:
    def __init__(self, shot: Shot, scene: Scene, fps: float, start_seconds: float = 0.0):
        self.shot = shot
        self.scene = scene
        self.fps = fps
        self.start_seconds = start_seconds
        self.background = _BackgroundRuntime(shot.background, scene.width, scene.height, scene.pixelated, fps)
        self.actors = [_ActorRuntime(actor, fps, shot.duration, scene.pixelated) for actor in shot.actors]

    def _scroll_at(self, seconds: float) -> tuple[float, float]:
        amount = _clamp(seconds / max(self.shot.duration, 1e-9))
        scroll = [self.shot.scroll[0] * amount, self.shot.scroll[1] * amount]
        if self.shot.auto_scroll:
            driver = next((actor for actor in self.shot.actors if actor.drive_background), None)
            driver = driver or next((actor for actor in self.shot.actors if actor.travel != (0.0, 0.0)), None)
            if driver:
                driver_amount = _ease(driver.move_easing, seconds / max(self.shot.duration, 1e-9))
                scroll[0] -= driver.travel[0] * driver_amount
                scroll[1] -= driver.travel[1] * driver_amount
        return scroll[0], scroll[1]

    def _camera_at(self, seconds: float) -> CameraPose:
        amount = _ease(self.shot.camera_easing, seconds / max(self.shot.duration, 1e-9))
        start, end = self.shot.camera_from, self.shot.camera_to
        return CameraPose(
            x=start.x + (end.x - start.x) * amount,
            y=start.y + (end.y - start.y) * amount,
            zoom=start.zoom + (end.zoom - start.zoom) * amount,
        )

    def render(self, seconds: float) -> Image.Image:
        seconds = _clamp(seconds, 0.0, self.shot.duration)
        canvas = self.background.render(self.start_seconds + seconds, self._scroll_at(seconds))
        for runtime in sorted(self.actors, key=lambda item: item.actor.z):
            rendered = runtime.render(seconds)
            if rendered is None:
                continue
            image, (x, y) = rendered
            actor = runtime.actor
            composite_at(
                canvas,
                image,
                round(x - image.width * actor.anchor[0]),
                round(y - image.height * actor.anchor[1]),
            )
        return _apply_camera(canvas, self._camera_at(seconds), hex_to_rgba(self.shot.background.color))


def _apply_camera(image: Image.Image, camera: CameraPose, fill: tuple[int, int, int, int] = (0, 0, 0, 0)) -> Image.Image:
    if camera.zoom == 1 and camera.x == 0 and camera.y == 0:
        return image
    width, height = image.size
    scaled = image.resize(
        (max(1, round(width * camera.zoom)), max(1, round(height * camera.zoom))),
        Image.Resampling.LANCZOS,
    )
    source_left = round((scaled.width - width) / 2 + camera.x * camera.zoom)
    source_top = round((scaled.height - height) / 2 + camera.y * camera.zoom)
    crop_left, crop_top = max(0, source_left), max(0, source_top)
    crop_right, crop_bottom = min(scaled.width, source_left + width), min(scaled.height, source_top + height)
    result = Image.new("RGBA", (width, height), fill)
    if crop_right > crop_left and crop_bottom > crop_top:
        result.paste(
            scaled.crop((crop_left, crop_top, crop_right, crop_bottom)),
            (max(0, -source_left), max(0, -source_top)),
        )
    return result


class SceneRenderer:
    """Renderer determinístico de uma sequência de shots, compatível com os exportadores atuais."""

    def __init__(self, scene: Scene, scale: int = 1, fps: float | None = None):
        if not 1 <= scale <= 16:
            raise SceneError("A escala de saída precisa estar entre 1 e 16.")
        self.scene = scene
        self.scale = scale
        self.out_fps = fps or scene.fps
        if not 1 <= self.out_fps <= 240:
            raise SceneError("FPS de saída precisa estar entre 1 e 240.")
        self.width = scene.width * scale
        self.height = scene.height * scale
        self.count = max(1, round(scene.duration * self.out_fps))
        self.options = RenderOptions(
            scale=scale,
            fps=self.out_fps,
            flatten_color=str(scene.output.get("flattenColor", scene.output.get("flatten_color", "#000000"))),
        )
        self.animation = SimpleNamespace(loop=scene.loop)
        self._starts: list[float] = []
        cursor = 0.0
        for shot in scene.shots:
            self._starts.append(cursor)
            cursor += shot.duration
        self._shots = [
            _ShotRuntime(shot, scene, self.out_fps, start_seconds=self._starts[index])
            for index, shot in enumerate(scene.shots)
        ]

    def _locate(self, seconds: float) -> tuple[int, float]:
        for index in range(len(self._shots) - 1, -1, -1):
            if seconds >= self._starts[index] - 1e-9:
                return index, max(0.0, seconds - self._starts[index])
        return 0, 0.0

    def render(self, index: int) -> Image.Image:
        if not 0 <= index < self.count:
            raise SceneError(f"Frame fora do intervalo: {index}")
        seconds = index / self.out_fps
        shot_index, local_seconds = self._locate(seconds)
        runtime = self._shots[shot_index]
        image = runtime.render(local_seconds)
        shot = runtime.shot
        if shot_index > 0 and shot.transition == "fade" and local_seconds < shot.transition_duration:
            previous = self._shots[shot_index - 1]
            previous_image = previous.render(max(0.0, previous.shot.duration - 1 / self.out_fps))
            amount = _ease(shot.transition_easing, local_seconds / shot.transition_duration)
            image = Image.blend(previous_image, image, amount)
        if self.scale != 1:
            image = image.resize((self.width, self.height), Image.Resampling.NEAREST if self.scene.pixelated else Image.Resampling.LANCZOS)
        return image

    def frames(self) -> Iterator[Image.Image]:
        for index in range(self.count):
            yield self.render(index)

    def metadata(self) -> dict[str, Any]:
        result = self.scene.summary()
        result.update(
            {
                "width": self.width,
                "height": self.height,
                "fps": self.out_fps,
                "frame_count": self.count,
                "scale": self.scale,
            }
        )
        return result


def export_scene(
    renderer: SceneRenderer,
    output: str | Path,
    fmt: str,
    force: bool = False,
    *,
    comando: str | None = None,
    argumentos: dict[str, Any] | None = None,
    resultado: bool = True,
) -> list[Path]:
    """Exporta a cena e grava o ``.resultado`` ao lado, com tudo o que foi colocado para ajustes finos."""
    from .resultado import build_resultado, caminho_resultado, write_resultado

    destination = Path(output).expanduser().resolve()
    fmt = fmt.lower()
    if fmt == "frames":
        if destination.exists() and not destination.is_dir():
            raise SceneError(f"O destino de frames não é uma pasta: {destination}")
        if destination.exists() and any(destination.iterdir()) and not force:
            raise SceneError(f"A pasta {destination} não está vazia. Use --forcar para substituir os arquivos.")
    elif destination.exists() and not force:
        raise SceneError(f"O arquivo {destination} já existe. Use --forcar para substituí-lo.")
    metadata_path = caminho_resultado(destination, fmt)
    if resultado and metadata_path.exists() and not force:
        raise SceneError(f"O arquivo {metadata_path} já existe. Use --forcar para substituí-lo.")
    files = export_render(renderer, destination, fmt)
    if resultado:
        data = build_resultado(
            renderer,
            output=destination,
            fmt=fmt,
            base_dir=metadata_path.parent,
            comando=comando,
            argumentos=argumentos,
        )
        files = [*files, write_resultado(metadata_path, data)]
    return files


def parse_clip_list(value: str) -> list[tuple[str, float]]:
    clips: list[tuple[str, float]] = []
    for item in value.split(","):
        text = item.strip()
        if not text:
            continue
        if ":" in text:
            name, raw_duration = text.rsplit(":", 1)
        elif "@" in text:
            name, raw_duration = text.rsplit("@", 1)
        else:
            name, raw_duration = text, "2"
        name = name.strip()
        if not name:
            raise SceneError(f"Movimento inválido em {text!r}.")
        duration = _positive(raw_duration, 2.0, f"duração de {name}")
        clips.append((name, duration))
    if not clips:
        raise SceneError("Informe ao menos um movimento, por exemplo Idle:2,Caminhada:4.")
    return clips


def make_sequence_manifest(
    source: str | Path,
    clips: list[tuple[str, float]],
    *,
    name: str = "Sequência SpriteForge",
    character: str | None = None,
    width: int = 320,
    height: int = 180,
    fps: float = 12,
    actor_scale: float | None = None,
    background: str | Path | None = None,
    background_vx: float = 0.0,
    background_vy: float = 0.0,
    background_loop: bool = True,
    no_background: bool = False,
    transition: float = 0.25,
    base_dir: str | Path | None = None,
    output: str | Path = "dist/sequencia.mp4",
) -> dict[str, Any]:
    root = Path(base_dir).expanduser().resolve() if base_dir is not None else None
    source_path = Path(source).expanduser().resolve()
    source_ref = os.path.relpath(source_path, root).replace(os.sep, "/") if root else str(source_path)
    background_ref = None
    if background is not None and not no_background:
        background_path = Path(background).expanduser().resolve()
        background_ref = os.path.relpath(background_path, root).replace(os.sep, "/") if root else str(background_path)
    member: dict[str, Any] = {"source": source_ref}
    if character:
        member["character"] = character
    if actor_scale is not None:
        member["scale"] = actor_scale
    shots: list[dict[str, Any]] = []
    for index, (animation, duration) in enumerate(clips):
        actor: dict[str, Any] = {"cast": "main", "animation": animation}
        locomotion = is_locomotion(animation)
        if locomotion:
            actor["move"] = {
                "from": {"x": width * 0.38, "y": height * 0.92},
                "to": {"x": width * 0.62, "y": height * 0.92},
                "easing": "linear",
            }
            actor["driveBackground"] = True
        shot: dict[str, Any] = {
            "id": f"{index + 1:02d}-{_slug(animation)}",
            "duration": duration,
            "autoScroll": locomotion,
            "actors": [actor],
        }
        if index and transition > 0:
            shot["transition"] = {"type": "fade", "duration": min(transition, duration / 2), "easing": "ease_in_out"}
        shots.append(shot)
    background_data: dict[str, Any] = {"color": "#00000000" if no_background else "#101827", "layers": []}
    if background_ref:
        background_data["layers"] = [
            {
                "src": background_ref,
                "fit": "cover",
                "repeat": background_loop,
                "parallax": 1.0,
                "velocity": {"x": background_vx, "y": background_vy},
            }
        ]
    return {
        "format": SCENE_FORMAT,
        "version": SCENE_VERSION,
        "name": name,
        "canvas": {"width": width, "height": height},
        "fps": fps,
        "loop": True,
        "pixelated": False,
        "cast": {"main": member},
        "background": background_data,
        "shots": shots,
        "output": {"path": str(output), "format": infer_format(Path(output)), "scale": 1},
    }


def resolve_scene_output(scene: Scene, override: str | Path | None) -> Path:
    if override is not None:
        path = Path(override).expanduser()
        return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()
    configured = Path(str(scene.output.get("path", "dist/scene.mp4"))).expanduser()
    return configured.resolve() if configured.is_absolute() else (scene.base_dir / configured).resolve()
