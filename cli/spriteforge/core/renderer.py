from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .animation import interpolate_pose
from .errors import RenderError
from .models import Layer, Pose, Project, Sway, Vec2
from .project import resolve_background_path, resolve_layer_path


RESAMPLE = Image.Resampling.LANCZOS


def parse_color(value: str) -> tuple[int, int, int, int]:
    text = value.strip().lstrip("#")
    if len(text) == 6:
        text += "ff"
    if len(text) != 8:
        raise RenderError(f"Cor inválida: {value}. Use #RRGGBB ou #RRGGBBAA.")
    try:
        return tuple(int(text[index : index + 2], 16) for index in range(0, 8, 2))  # type: ignore[return-value]
    except ValueError as exc:
        raise RenderError(f"Cor inválida: {value}.") from exc


class ImageCache:
    def __init__(self) -> None:
        self._items: dict[Path, tuple[int, Image.Image]] = {}

    def get(self, path: Path) -> Image.Image:
        try:
            modified = path.stat().st_mtime_ns
        except FileNotFoundError as exc:
            raise RenderError(f"Imagem não encontrada: {path}") from exc
        cached = self._items.get(path)
        if cached and cached[0] == modified:
            return cached[1].copy()
        try:
            with Image.open(path) as source:
                image = source.convert("RGBA")
        except (OSError, ValueError) as exc:
            raise RenderError(f"Não foi possível ler a imagem {path}: {exc}") from exc
        self._items[path] = (modified, image)
        return image.copy()

    def clear(self) -> None:
        self._items.clear()


@dataclass(slots=True)
class TransformedSprite:
    image: Image.Image
    anchor: tuple[float, float]


def _apply_sway(image: Image.Image, sway: Sway, time_seconds: float) -> tuple[Image.Image, int]:
    padding = int(math.ceil(abs(sway.amplitude))) + 2
    source = np.asarray(image, dtype=np.uint8)
    height, width = source.shape[:2]
    output_width = width + padding * 2
    rows = np.arange(height, dtype=np.float32)
    strength = 1.0 - rows / max(1, height - 1)
    offsets = sway.amplitude * np.sin(
        math.tau * sway.frequency * time_seconds
        + sway.phase
        + sway.vertical_phase * rows / max(1, height)
    ) * strength
    sample_x = np.arange(output_width, dtype=np.float32)[None, :] - padding - offsets[:, None]
    left = np.floor(sample_x).astype(np.int32)
    fraction = (sample_x - left)[..., None]
    valid = (sample_x >= 0) & (sample_x <= width - 1)
    left_clipped = np.clip(left, 0, width - 1)
    right_clipped = np.clip(left + 1, 0, width - 1)
    row_indices = np.arange(height)[:, None]
    first = source[row_indices, left_clipped]
    second = source[row_indices, right_clipped]
    interpolated = np.rint(first * (1 - fraction) + second * fraction).astype(np.uint8)
    interpolated[~valid] = 0
    return Image.fromarray(interpolated, "RGBA"), padding


def transform_sprite(image: Image.Image, pose: Pose, anchor: Vec2, sway: Sway, time_seconds: float) -> TransformedSprite:
    if pose.scale.x == 0 or pose.scale.y == 0:
        raise RenderError("A escala de um sprite não pode ser zero.")
    width = max(1, round(image.width * abs(pose.scale.x)))
    height = max(1, round(image.height * abs(pose.scale.y)))
    transformed = image.resize((width, height), RESAMPLE)
    anchor_x = 1 - anchor.x if pose.scale.x < 0 else anchor.x
    anchor_y = 1 - anchor.y if pose.scale.y < 0 else anchor.y
    if pose.scale.x < 0:
        transformed = transformed.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if pose.scale.y < 0:
        transformed = transformed.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    anchor_point = [anchor_x * width, anchor_y * height]
    if sway.enabled and sway.amplitude != 0:
        transformed, padding = _apply_sway(transformed, sway, time_seconds)
        anchor_point[0] += padding
    old_width, old_height = transformed.size
    if pose.rotation % 360:
        transformed = transformed.rotate(pose.rotation, resample=Image.Resampling.BICUBIC, expand=True)
        radians = math.radians(pose.rotation)
        cosine, sine = math.cos(radians), math.sin(radians)
        relative_x = anchor_point[0] - old_width / 2
        relative_y = anchor_point[1] - old_height / 2
        anchor_point = [
            transformed.width / 2 + cosine * relative_x + sine * relative_y,
            transformed.height / 2 - sine * relative_x + cosine * relative_y,
        ]
    if pose.opacity < 1:
        alpha = transformed.getchannel("A").point(lambda value: round(value * max(0, min(1, pose.opacity))))
        transformed.putalpha(alpha)
    return TransformedSprite(transformed, (anchor_point[0], anchor_point[1]))


def composite_at(base: Image.Image, overlay: Image.Image, x: int, y: int) -> None:
    left, top = max(0, x), max(0, y)
    right, bottom = min(base.width, x + overlay.width), min(base.height, y + overlay.height)
    if left >= right or top >= bottom:
        return
    cropped = overlay.crop((left - x, top - y, right - x, bottom - y))
    region = base.crop((left, top, right, bottom))
    base.paste(Image.alpha_composite(region, cropped), (left, top))


class SpriteRenderer:
    def __init__(self, project: Project, input_dir: str | Path | None = None) -> None:
        self.project = project
        self.input_dir = input_dir
        self.cache = ImageCache()

    def clear_cache(self) -> None:
        self.cache.clear()

    def _background(self) -> Image.Image:
        settings = self.project.background
        size = (self.project.canvas_width, self.project.canvas_height)
        if settings.mode == "solid":
            return Image.new("RGBA", size, parse_color(settings.color))
        if settings.mode == "image":
            path = resolve_background_path(self.project)
            if path is None:
                raise RenderError("O fundo está configurado como imagem, mas nenhum arquivo foi definido.")
            image = self.cache.get(path)
            if settings.fit == "stretch":
                return image.resize(size, RESAMPLE)
            if settings.fit == "contain":
                contained = ImageOps.contain(image, size, RESAMPLE)
                result = Image.new("RGBA", size, (0, 0, 0, 0))
                result.alpha_composite(contained, ((size[0] - contained.width) // 2, (size[1] - contained.height) // 2))
                return result
            return ImageOps.fit(image, size, RESAMPLE)
        tile = max(1, settings.checker_size)
        result = Image.new("RGBA", size, parse_color("#303642"))
        draw = ImageDraw.Draw(result)
        alternate = parse_color("#20252e")
        for y in range(0, size[1], tile):
            for x in range(0, size[0], tile):
                if (x // tile + y // tile) % 2:
                    draw.rectangle((x, y, x + tile - 1, y + tile - 1), fill=alternate)
        return result

    def render(self, frame_index: int, for_export: bool = False) -> Image.Image:
        if not 0 <= frame_index < self.project.frame_count:
            raise RenderError(f"Frame fora do intervalo: {frame_index}")
        include_background = not for_export or self.project.background.include_in_export
        canvas = self._background() if include_background else Image.new(
            "RGBA", (self.project.canvas_width, self.project.canvas_height), (0, 0, 0, 0)
        )
        time_seconds = frame_index / self.project.fps
        for layer in sorted(self.project.layers, key=lambda item: item.z_index):
            if not layer.visible or (for_export and layer.preview_only):
                continue
            pose = interpolate_pose(layer, frame_index)
            if pose.opacity <= 0:
                continue
            path = resolve_layer_path(self.project, layer.path, self.input_dir)
            image = self.cache.get(path)
            transformed = transform_sprite(image, pose, layer.anchor, layer.sway, time_seconds)
            x = round(pose.position.x - transformed.anchor[0])
            y = round(pose.position.y - transformed.anchor[1])
            composite_at(canvas, transformed.image, x, y)
        return canvas

    def iter_frames(self, for_export: bool = False):
        for frame_index in range(self.project.frame_count):
            yield self.render(frame_index, for_export=for_export)
