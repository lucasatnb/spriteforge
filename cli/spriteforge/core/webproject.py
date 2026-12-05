from __future__ import annotations

import base64
import io
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

from .errors import SpriteForgeError


@dataclass(slots=True)
class WebAsset:
    id: str
    name: str
    src: str
    width: int
    height: int
    # Imagens alternativas do mesmo asset (ex.: bocas). Frame escolhe com transform["variant"]: 0 = principal.
    variants: list["WebAsset"] = field(default_factory=list)


@dataclass(slots=True)
class WebAnimation:
    id: str
    name: str
    fps: float
    loop: bool
    frames: list[dict[str, Any]]


@dataclass(slots=True)
class WebCharacter:
    id: str
    name: str
    canvas_width: int
    canvas_height: int
    background: dict[str, Any]
    assets: list[WebAsset]
    animations: list[WebAnimation]
    # Ligações de articulação (formato novo do editor): assetId -> {parentId, parentAnchor, childAnchor}
    rig: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass(slots=True)
class WebProject:
    characters: list[WebCharacter]


def load_web_project(path: Path) -> WebProject:
    """Lê o JSON salvo pelo editor web ou um arquivo .sprite do SpriteForge."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SpriteForgeError(f"Não foi possível ler o projeto: {exc}") from exc

    # Arquivo .sprite: um único personagem dentro de {format, version, name, character, bindings}.
    if isinstance(data, dict) and data.get("format") == "spriteforge.sprite" and data.get("character"):
        data = {"characters": [data["character"]]}

    characters: list[WebCharacter] = []
    for raw in data.get("characters") or []:
        assets = [
            WebAsset(
                id=asset["id"],
                name=asset.get("name", asset["id"]),
                src=asset["src"],
                width=int(asset.get("width") or 0),
                height=int(asset.get("height") or 0),
                variants=[
                    WebAsset(
                        id=variant.get("id", f"{asset['id']}_v{index + 1}"),
                        name=variant.get("name", f"{asset.get('name', asset['id'])} {index + 2}"),
                        src=variant["src"],
                        width=int(variant.get("width") or 0),
                        height=int(variant.get("height") or 0),
                    )
                    for index, variant in enumerate(asset.get("variants") or [])
                ],
            )
            for asset in raw.get("assets", [])
        ]
        animations = [
            WebAnimation(
                id=animation["id"],
                name=animation.get("name", animation["id"]),
                fps=float(animation.get("fps") or 8),
                loop=bool(animation.get("loop", True)),
                frames=[frame.get("transforms", {}) for frame in animation.get("frames", [])],
            )
            for animation in raw.get("animations", [])
        ]
        characters.append(
            WebCharacter(
                id=raw["id"],
                name=raw.get("name", raw["id"]),
                canvas_width=int(raw.get("canvasWidth") or 96),
                canvas_height=int(raw.get("canvasHeight") or 96),
                background=raw.get("background") or {},
                assets=assets,
                animations=animations,
                rig=raw.get("rig") or {},
            )
        )
    if not characters:
        raise SpriteForgeError(
            "O projeto não tem personagens. Use o JSON salvo pelo editor web (botão Salvar)."
        )
    return WebProject(characters)


def _find(items: list, ref: str | None, kind: str):
    if not items:
        raise SpriteForgeError(f"Nenhum {kind.lower()} disponível no projeto.")
    if ref is None:
        return items[0]
    ref_lower = ref.lower()
    for item in items:
        if item.id == ref or item.name.lower() == ref_lower:
            return item
    names = ", ".join(item.name for item in items)
    raise SpriteForgeError(f'{kind} "{ref}" não encontrado. Disponíveis: {names}')


def select_character(project: WebProject, ref: str | None) -> WebCharacter:
    return _find(project.characters, ref, "Personagem")


def select_animation(character: WebCharacter, ref: str | None) -> WebAnimation:
    animation = _find(character.animations, ref, "Movimento")
    if not animation.frames:
        raise SpriteForgeError(f'O movimento "{animation.name}" não tem frames.')
    return animation


def load_image_source(src: str, assets_dir: Path) -> Image.Image:
    """Carrega uma imagem a partir de data URL ou de caminho no disco."""
    if src.startswith("data:"):
        try:
            _, encoded = src.split(",", 1)
            return Image.open(io.BytesIO(base64.b64decode(encoded))).convert("RGBA")
        except Exception as exc:
            raise SpriteForgeError(f"Imagem embutida inválida: {exc}") from exc

    path = Path(src)
    candidates = [path] if path.is_absolute() else []
    candidates += [assets_dir / src, assets_dir / src.lstrip("/"), assets_dir / path.name]
    for candidate in candidates:
        if candidate.is_file():
            return Image.open(candidate).convert("RGBA")
    raise SpriteForgeError(f"Imagem não encontrada: {src} (procurei em {assets_dir})")


_FALLBACK = {"x": 0, "y": 0, "scaleX": 1, "scaleY": 1, "rotation": 0, "opacity": 1, "visible": True, "flipX": False}


def _rotate(x: float, y: float, degrees: float) -> tuple[float, float]:
    angle = math.radians(degrees)
    cos, sin = math.cos(angle), math.sin(angle)
    return x * cos - y * sin, x * sin + y * cos


def resolve_world_transforms(character: WebCharacter, transforms: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Resolve a pose em coordenadas do canvas (porte de getWorldTransforms, do rig.ts do editor).

    Peças ligadas a um pai guardam rotação/escala *locais* ao pai e a posição vem do encaixe;
    peças sem ligação usam o transform do frame como está (projetos antigos, sem rig).
    """
    world: dict[str, dict[str, Any]] = {}
    visiting: set[str] = set()
    asset_ids = {asset.id for asset in character.assets}

    def resolve(asset_id: str) -> dict[str, Any] | None:
        if asset_id in world:
            return world[asset_id]
        link = character.rig.get(asset_id)
        raw = transforms.get(asset_id)
        if raw is None:
            if not link:
                return None  # sem transform e sem pai: não aparece (comportamento antigo)
            raw = dict(_FALLBACK)
        raw = {**_FALLBACK, **raw}

        if not link or link.get("parentId") == asset_id or asset_id in visiting or link.get("parentId") not in asset_ids:
            world[asset_id] = raw
            return raw

        visiting.add(asset_id)
        parent = resolve(link["parentId"]) or dict(_FALLBACK)
        visiting.discard(asset_id)

        rotation = float(parent["rotation"]) + float(raw["rotation"])
        scale_x = float(parent["scaleX"]) * float(raw["scaleX"])
        scale_y = float(parent["scaleY"]) * float(raw["scaleY"])
        flip_x = bool(parent["flipX"]) != bool(raw["flipX"])

        pa, ca = link["parentAnchor"], link["childAnchor"]
        p_sx = -float(parent["scaleX"]) if parent["flipX"] else float(parent["scaleX"])
        px, py = _rotate(pa["x"] * p_sx, pa["y"] * float(parent["scaleY"]), float(parent["rotation"]))
        joint_x, joint_y = float(parent["x"]) + px, float(parent["y"]) + py
        cx, cy = _rotate(ca["x"] * (-scale_x if flip_x else scale_x), ca["y"] * scale_y, rotation)

        world[asset_id] = {
            **raw,
            "x": joint_x - cx,
            "y": joint_y - cy,
            "rotation": rotation,
            "scaleX": scale_x,
            "scaleY": scale_y,
            "flipX": flip_x,
            "opacity": float(parent["opacity"]) * float(raw["opacity"]),
            "visible": bool(parent["visible"]) and bool(raw["visible"]),
        }
        return world[asset_id]

    for asset in character.assets:
        resolve(asset.id)
    return world
