from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from .errors import ExportError
from .models import ExportSettings, Project


@dataclass(slots=True)
class ExportResult:
    output_dir: Path
    files: list[Path] = field(default_factory=list)
    metadata: Path | None = None

    @property
    def primary_file(self) -> Path:
        return self.files[0]


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _base_metadata(project: Project, settings: ExportSettings) -> dict:
    return {
        "name": settings.name,
        "width": project.canvas_width,
        "height": project.canvas_height,
        "frame_count": project.frame_count,
        "fps": project.fps,
        "duration_ms": round(1000 / project.fps, 4),
        "loop": project.loop,
        "padding": settings.padding,
    }


def export_sheet(frames: list[Image.Image], project: Project, settings: ExportSettings, output_dir: Path) -> ExportResult:
    if not frames:
        raise ExportError("Não há frames para exportar.")
    count = len(frames)
    cell_width, cell_height = frames[0].size
    padding = settings.padding
    max_columns = (settings.max_atlas_width + padding) // (cell_width + padding)
    if max_columns < 1:
        raise ExportError("Um frame não cabe na largura máxima do atlas.")
    columns = settings.columns or math.ceil(math.sqrt(count))
    columns = min(columns, count, max_columns)
    rows = math.ceil(count / columns)
    width = columns * cell_width + (columns - 1) * padding
    height = rows * cell_height + (rows - 1) * padding
    if width > settings.max_atlas_width or height > settings.max_atlas_height:
        raise ExportError(
            f"O atlas ({width}x{height}) excede o limite configurado "
            f"({settings.max_atlas_width}x{settings.max_atlas_height})."
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    sheet_path = output_dir / f"{settings.name}.png"
    metadata_path = output_dir / f"{settings.name}.json"
    atlas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    frame_metadata = []
    for index, frame in enumerate(frames):
        column, row = index % columns, index // columns
        x = column * (cell_width + padding)
        y = row * (cell_height + padding)
        atlas.alpha_composite(frame.convert("RGBA"), (x, y))
        frame_metadata.append(
            {
                "name": f"{settings.name}_{index:04d}",
                "index": index,
                "x": x,
                "y": y,
                "width": cell_width,
                "height": cell_height,
                "duration_ms": round(1000 / project.fps, 4),
            }
        )
    atlas.save(sheet_path)
    metadata = _base_metadata(project, settings)
    metadata.update(
        {
            "image": sheet_path.name,
            "atlas_width": width,
            "atlas_height": height,
            "columns": columns,
            "rows": rows,
            "frames": frame_metadata,
        }
    )
    _write_json(metadata_path, metadata)
    return ExportResult(output_dir, [sheet_path, metadata_path], metadata_path)


def _gif_frame(frame: Image.Image) -> Image.Image:
    rgba = frame.convert("RGBA")
    alpha = rgba.getchannel("A")
    paletted = rgba.convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    transparent_pixels = alpha.point(lambda value: 255 if value < 128 else 0)
    paletted.paste(255, transparent_pixels)
    paletted.info["transparency"] = 255
    return paletted


def export_gif(frames: list[Image.Image], project: Project, settings: ExportSettings, output_dir: Path) -> ExportResult:
    if not frames:
        raise ExportError("Não há frames para exportar.")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{settings.name}.gif"
    paletted = [_gif_frame(frame) for frame in frames]
    options = {
        "save_all": True,
        "append_images": paletted[1:],
        "duration": max(1, round(1000 / project.fps)),
        "disposal": 2,
        "transparency": 255,
        "optimize": False,
    }
    if project.loop:
        options["loop"] = 0
    paletted[0].save(path, **options)
    return ExportResult(output_dir, [path])


def export_sequence(frames: list[Image.Image], project: Project, settings: ExportSettings, output_dir: Path) -> ExportResult:
    if not frames:
        raise ExportError("Não há frames para exportar.")
    output_dir.mkdir(parents=True, exist_ok=True)
    files: list[Path] = []
    frame_metadata = []
    for index, frame in enumerate(frames):
        path = output_dir / f"{settings.name}_{index + 1:04d}.png"
        frame.convert("RGBA").save(path)
        files.append(path)
        frame_metadata.append(
            {
                "name": path.stem,
                "index": index,
                "file": path.name,
                "width": frame.width,
                "height": frame.height,
                "duration_ms": round(1000 / project.fps, 4),
            }
        )
    metadata_path = output_dir / f"{settings.name}.json"
    metadata = _base_metadata(project, settings)
    metadata.update({"image": None, "frames": frame_metadata})
    _write_json(metadata_path, metadata)
    files.append(metadata_path)
    return ExportResult(output_dir, files, metadata_path)


def export_frames(frames: list[Image.Image], project: Project, settings: ExportSettings, output_dir: Path) -> ExportResult:
    if settings.format == "sheet":
        return export_sheet(frames, project, settings, output_dir)
    if settings.format == "gif":
        return export_gif(frames, project, settings, output_dir)
    if settings.format == "frames":
        return export_sequence(frames, project, settings, output_dir)
    raise ExportError(f"Formato não suportado: {settings.format}")
