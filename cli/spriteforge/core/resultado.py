"""Formato ``.resultado``: tudo o que a CLI decidiu ao gerar um vídeo, num JSON para ajustes finos.

Um ``.resultado`` é gravado ao lado de cada vídeo gerado por ``sequence``, ``scene render`` e ``render``.
O bloco ``cena`` (ou ``parametros``, no ``render``) traz *todos* os valores já resolvidos — posição, escala,
movimento, rolagem, câmera, transição, camadas de fundo — e pode ser editado à mão. Depois basta rodar:

    spriteforge resultado render meu-video.resultado

Os blocos ``linha_do_tempo``, ``personagens`` e ``fundos`` são só consulta e são recalculados a cada geração.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .errors import SceneError, SpriteForgeError
from .pastas import EXT_VIDEO, resolver_fundo, resolver_personagem
from .scene import Scene, SceneRenderer, scene_from_dict

if TYPE_CHECKING:
    from .webrender import WebRenderer

RESULTADO_FORMAT = "spriteforge.resultado"
RESULTADO_VERSION = 1
EXTENSAO = ".resultado"

COMO_AJUSTAR = [
    "Edite os valores dentro de 'cena' (ou de 'parametros', quando tipo = render) e salve o arquivo.",
    "Gere o vídeo de novo com: spriteforge resultado render <este arquivo>",
    "cena.cast.<id>: scale, x, y, anchor, opacity e ignoreAssets do personagem.",
    "cena.shots[].actors[]: animation, x, y, scale, rotation, flip, z, opacity, move.from/to e driveBackground.",
    "cena.shots[]: duration, scroll, autoScroll, camera.from/to e transition.",
    "cena.background e shots[].background.layers[]: src (.mp4 ou imagem), fit, repeat, velocity, offset, parallax, scale, opacity e loop.",
    "linha_do_tempo, personagens e fundos são só consulta; são recalculados quando o vídeo é gerado de novo.",
]


# --------------------------------------------------------------------------- utilidades


def _rel(path: Path, base: Path) -> str:
    try:
        return os.path.relpath(path, base).replace(os.sep, "/")
    except ValueError:  # outro drive no Windows
        return str(path)


def _xy(value: tuple[float, float]) -> dict[str, float]:
    return {"x": _num(value[0]), "y": _num(value[1])}


def _num(value: float) -> float | int:
    rounded = round(float(value), 6)
    return int(rounded) if rounded == int(rounded) else rounded


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def comando_atual() -> str:
    return shlex.join(["spriteforge", *sys.argv[1:]]) if len(sys.argv) > 1 else "spriteforge"


def caminho_resultado(saida: Path, formato: str) -> Path:
    """``dist/video.mp4`` -> ``dist/video.resultado``; pasta de frames -> ``pasta/cena.resultado``."""
    if formato == "frames":
        return saida / f"cena{EXTENSAO}"
    return saida.with_suffix(EXTENSAO)


# --------------------------------------------------------------------------- cena -> dict explícito


def _fundo_dict(background: Any, base: Path) -> dict[str, Any]:
    layers = []
    for layer in background.layers:
        item: dict[str, Any] = {
            "src": _rel(layer.path, base) if layer.path else layer.src,
            "fit": layer.fit,
            "repeat": layer.repeat,
            "parallax": _num(layer.parallax),
            "velocity": _xy(layer.velocity),
            "offset": _xy(layer.offset),
            "scale": _num(layer.scale),
            "opacity": _num(layer.opacity),
        }
        if layer.video is not None:
            item["loop"] = layer.video_loop
        layers.append(item)
    return {"color": background.color, "layers": layers}


def scene_to_dict(scene: Scene, base_dir: Path) -> dict[str, Any]:
    """Serializa a cena com todos os valores explícitos (nada depende de padrão implícito)."""
    cast: dict[str, Any] = {}
    for member in scene.cast.values():
        cast[member.id] = {
            "source": _rel(member.source, base_dir),
            "character": member.character.name,
            "scale": _num(member.scale),
            "x": _num(member.x),
            "y": _num(member.y),
            "anchor": _xy(member.anchor),
            "opacity": _num(member.opacity),
            "ignoreAssets": sorted(member.ignore_assets),
        }

    shared = scene.shots[0].background if scene.shots else None
    if shared is not None and any(shot.background is not shared for shot in scene.shots):
        shared = None

    shots: list[dict[str, Any]] = []
    for shot in scene.shots:
        actors = []
        for actor in shot.actors:
            item: dict[str, Any] = {
                "cast": actor.cast.id,
                "animation": actor.animation.name,
                "x": _num(actor.x),
                "y": _num(actor.y),
                "scale": _num(actor.scale),
                "opacity": _num(actor.opacity),
                "rotation": _num(actor.rotation),
                "flip": actor.flip,
                "z": actor.z,
                "anchor": _xy(actor.anchor),
                "driveBackground": actor.drive_background,
                "visible": actor.visible,
                "ignoreAssets": sorted(actor.ignore_assets - actor.cast.ignore_assets),
            }
            if actor.move_from is not None and actor.move_to is not None:
                item["move"] = {"from": _xy(actor.move_from), "to": _xy(actor.move_to), "easing": actor.move_easing}
            actors.append(item)
        entry: dict[str, Any] = {"id": shot.id, "duration": _num(shot.duration)}
        if shared is None:
            entry["background"] = _fundo_dict(shot.background, base_dir)
        entry.update(
            {
                "actors": actors,
                "scroll": _xy(shot.scroll),
                "autoScroll": shot.auto_scroll,
                "camera": {
                    "from": {"x": _num(shot.camera_from.x), "y": _num(shot.camera_from.y), "zoom": _num(shot.camera_from.zoom)},
                    "to": {"x": _num(shot.camera_to.x), "y": _num(shot.camera_to.y), "zoom": _num(shot.camera_to.zoom)},
                    "easing": shot.camera_easing,
                },
                "transition": {
                    "type": shot.transition,
                    "duration": _num(shot.transition_duration),
                    "easing": shot.transition_easing,
                },
            }
        )
        shots.append(entry)

    data: dict[str, Any] = {
        "format": "spriteforge.scene",
        "version": 1,
        "name": scene.name,
        "canvas": {"width": scene.width, "height": scene.height},
        "fps": _num(scene.fps),
        "loop": scene.loop,
        "pixelated": scene.pixelated,
        "cast": cast,
    }
    if shared is not None:
        data["background"] = _fundo_dict(shared, base_dir)
    data["shots"] = shots
    data["output"] = dict(scene.output)
    return data


# --------------------------------------------------------------------------- blocos de consulta


def _personagens(scene: Scene, base: Path) -> list[dict[str, Any]]:
    result = []
    for member in scene.cast.values():
        character = member.character
        result.append(
            {
                "id": member.id,
                "arquivo": _rel(member.source, base),
                "nome": character.name,
                "canvas": {"largura": character.canvas_width, "altura": character.canvas_height},
                "pecas": [{"nome": asset.name, "imagens": 1 + len(asset.variants)} for asset in character.assets],
                "articulacoes": len(character.rig),
                "movimentos": [
                    {"nome": animation.name, "fps": _num(animation.fps), "quadros": len(animation.frames), "loop": animation.loop}
                    for animation in character.animations
                ],
            }
        )
    return result


def _fundos(scene: Scene, base: Path) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for shot in scene.shots:
        for layer in shot.background.layers:
            key = str(layer.path or layer.src)[:200]
            if key in seen:
                seen[key]["shots"].append(shot.id)
                continue
            item: dict[str, Any] = {
                "arquivo": _rel(layer.path, base) if layer.path else "(imagem embutida)",
                "tipo": "video" if layer.video is not None else "imagem",
                "fit": layer.fit,
                "shots": [shot.id],
            }
            if layer.video is not None:
                info = layer.video.info
                item.update(
                    {
                        "largura": info.width,
                        "altura": info.height,
                        "fps_original": _num(info.fps),
                        "duracao_segundos": _num(info.duration),
                        "repete_no_tempo": layer.video_loop,
                    }
                )
            seen[key] = item
    return list(seen.values())


def _linha_do_tempo(renderer: SceneRenderer) -> list[dict[str, Any]]:
    scene = renderer.scene
    timeline = []
    for index, shot in enumerate(scene.shots):
        start = renderer._starts[index]
        runtime = renderer._shots[index]
        scroll_end = runtime._scroll_at(shot.duration)
        timeline.append(
            {
                "shot": shot.id,
                "inicio_segundos": _num(start),
                "fim_segundos": _num(start + shot.duration),
                "quadro_inicial": round(start * renderer.out_fps),
                "quadro_final": max(round(start * renderer.out_fps), round((start + shot.duration) * renderer.out_fps) - 1),
                "atores": [
                    {
                        "personagem": actor.cast.id,
                        "movimento": actor.animation.name,
                        "posicao_inicial": _xy(actor.move_from if actor.move_from is not None else (actor.x, actor.y)),
                        "posicao_final": _xy(actor.move_to if actor.move_to is not None else (actor.x, actor.y)),
                        "escala_final": _num(actor.cast.scale * actor.scale),
                        "z": actor.z,
                    }
                    for actor in shot.actors
                ],
                "rolagem_do_fundo_no_fim": _xy(scroll_end),
                "transicao": shot.transition,
            }
        )
    return timeline


# --------------------------------------------------------------------------- montagem do arquivo


def build_resultado(
    renderer: SceneRenderer,
    *,
    output: Path,
    fmt: str,
    base_dir: Path,
    comando: str | None = None,
    argumentos: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from .. import __version__

    scene = renderer.scene
    scene_data = scene_to_dict(scene, base_dir)
    scene_data["output"] = {
        **scene_data.get("output", {}),
        "path": _rel(output, base_dir),
        "format": fmt,
        "scale": renderer.scale,
    }
    return {
        "format": RESULTADO_FORMAT,
        "version": RESULTADO_VERSION,
        "tipo": "cena",
        "gerado_em": _agora(),
        "spriteforge": __version__,
        "comando": comando or comando_atual(),
        "argumentos": argumentos or {},
        "saida": {
            "arquivo": _rel(output, base_dir),
            "formato": fmt,
            "escala": renderer.scale,
            "fps": _num(renderer.out_fps),
            "largura": renderer.width,
            "altura": renderer.height,
            "quadros": renderer.count,
            "duracao_segundos": _num(scene.duration),
        },
        "como_ajustar": COMO_AJUSTAR,
        "cena": scene_data,
        "linha_do_tempo": _linha_do_tempo(renderer),
        "personagens": _personagens(scene, base_dir),
        "fundos": _fundos(scene, base_dir),
    }


def write_resultado(path: Path, data: dict[str, Any]) -> Path:
    destination = Path(path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    return destination


def read_resultado(path: Path) -> dict[str, Any]:
    source = Path(path).expanduser().resolve()
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SceneError(f"Resultado não encontrado: {source}") from exc
    except json.JSONDecodeError as exc:
        raise SceneError(f"JSON inválido em {source}: {exc.msg} (linha {exc.lineno}).") from exc
    except OSError as exc:
        raise SceneError(f"Não foi possível ler {source}: {exc}") from exc
    if not isinstance(data, dict) or data.get("format") != RESULTADO_FORMAT:
        raise SceneError(f'{source.name} não é um arquivo .resultado (format precisa ser "{RESULTADO_FORMAT}").')
    if data.get("version", RESULTADO_VERSION) != RESULTADO_VERSION:
        raise SceneError(f"Versão de .resultado não suportada: {data.get('version')}")
    return data


def load_resultado_scene(path: Path) -> tuple[Scene, dict[str, Any]]:
    """Lê o .resultado e monta a cena a partir do bloco editável ``cena``."""
    source = Path(path).expanduser().resolve()
    data = read_resultado(source)
    if data.get("tipo", "cena") != "cena" or not isinstance(data.get("cena"), dict):
        raise SceneError(f"{source.name} não tem o bloco 'cena' (tipo: {data.get('tipo')}).")
    return scene_from_dict(data["cena"], source.parent), data


def resolve_output(data: dict[str, Any], source: Path, override: Path | None) -> Path:
    if override is not None:
        path = Path(override).expanduser()
        return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()
    saida = (data.get("saida") or {}).get("arquivo") or "render.mp4"
    path = Path(str(saida)).expanduser()
    return path.resolve() if path.is_absolute() else (Path(source).resolve().parent / path).resolve()


# --------------------------------------------------------------------------- comando "render" (personagem único)

PARAMETROS_RENDER_PADRAO: dict[str, Any] = {
    "projeto": None,
    "personagem": None,
    "movimento": None,
    "fundo": None,
    "fundo_vx": 0.0,
    "fundo_vy": 0.0,
    "fundo_loop": False,
    "sem_fundo": False,
    "ignorar_assets": [],
    "segundos": None,
    "fps": None,
    "escala": 1,
    "cor_fundo": "#000000",
    "assets_dir": None,
}


def _abs(value: Any, base: Path) -> Path | None:
    if value in (None, ""):
        return None
    path = Path(str(value)).expanduser()
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def render_simples(parametros: dict[str, Any], base_dir: Path) -> "WebRenderer":
    """Monta o WebRenderer do comando ``render`` a partir do bloco ``parametros`` do .resultado."""
    from .webproject import load_web_project, select_animation, select_character
    from .webrender import RenderOptions, WebRenderer

    params = {**PARAMETROS_RENDER_PADRAO, **parametros}
    projeto = _abs(params["projeto"], base_dir)
    if projeto is None:
        raise SceneError("parametros.projeto é obrigatório.")
    try:
        projeto = resolver_personagem(projeto) if not projeto.is_file() else projeto
        character = select_character(load_web_project(projeto), params["personagem"])
        animation = select_animation(character, params["movimento"])
    except SpriteForgeError as exc:
        raise SceneError(str(exc)) from exc
    fundo = _abs(params["fundo"], base_dir)
    if fundo is not None and fundo.suffix.lower() in EXT_VIDEO:
        raise SceneError("O comando render só aceita imagem como fundo. Para mp4 use: spriteforge sequence ... --fundo <nome>.")
    options = RenderOptions(
        scale=int(params["escala"]),
        seconds=params["segundos"],
        fps=params["fps"],
        background_path=fundo,
        background_vx=float(params["fundo_vx"]),
        background_vy=float(params["fundo_vy"]),
        background_loop=bool(params["fundo_loop"]),
        no_background=bool(params["sem_fundo"]),
        ignore_assets={str(name).strip().lower() for name in params["ignorar_assets"] if str(name).strip()},
        assets_dir=_abs(params["assets_dir"], base_dir) or projeto.parent,
        flatten_color=str(params["cor_fundo"]),
    )
    return WebRenderer(character, animation, options)


def build_resultado_render(
    renderer: "WebRenderer",
    *,
    parametros: dict[str, Any],
    output: Path,
    fmt: str,
    base_dir: Path,
    comando: str | None = None,
) -> dict[str, Any]:
    from .. import __version__

    character, animation = renderer.character, renderer.animation
    explicit = {**PARAMETROS_RENDER_PADRAO, **parametros}
    for key in ("projeto", "fundo", "assets_dir"):
        resolved = _abs(explicit[key], base_dir)
        explicit[key] = _rel(resolved, base_dir) if resolved else None
    explicit["personagem"] = character.name
    explicit["movimento"] = animation.name
    return {
        "format": RESULTADO_FORMAT,
        "version": RESULTADO_VERSION,
        "tipo": "render",
        "gerado_em": _agora(),
        "spriteforge": __version__,
        "comando": comando or comando_atual(),
        "saida": {
            "arquivo": _rel(output, base_dir),
            "formato": fmt,
            "escala": renderer.options.scale,
            "fps": _num(renderer.out_fps),
            "largura": renderer.width,
            "altura": renderer.height,
            "quadros": renderer.count,
        },
        "como_ajustar": COMO_AJUSTAR,
        "parametros": explicit,
        "personagem": {
            "nome": character.name,
            "pecas": [{"nome": asset.name, "imagens": 1 + len(asset.variants)} for asset in character.assets],
            "articulacoes": len(character.rig),
            "movimento": {"nome": animation.name, "fps": _num(animation.fps), "quadros": len(animation.frames), "loop": animation.loop},
        },
    }


__all__ = [
    "COMO_AJUSTAR",
    "EXTENSAO",
    "RESULTADO_FORMAT",
    "RESULTADO_VERSION",
    "build_resultado",
    "build_resultado_render",
    "caminho_resultado",
    "comando_atual",
    "load_resultado_scene",
    "read_resultado",
    "render_simples",
    "resolve_output",
    "resolver_fundo",
    "scene_to_dict",
    "write_resultado",
]
