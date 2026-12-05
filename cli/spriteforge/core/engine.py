from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from PIL import Image

from .exporter import ExportResult, export_frames
from .models import Project
from .renderer import SpriteRenderer


class SpriteForgeEngine:
    """Fachada única consumida pela GUI e pela CLI."""

    def __init__(self, project: Project, input_dir: str | Path | None = None) -> None:
        self.project = project
        self.renderer = SpriteRenderer(project, input_dir)

    def render_frame(self, frame_index: int, for_export: bool = False) -> Image.Image:
        return self.renderer.render(frame_index, for_export=for_export)

    def render_frames(self, for_export: bool = False) -> list[Image.Image]:
        return list(self.renderer.iter_frames(for_export=for_export))

    def clear_cache(self) -> None:
        self.renderer.clear_cache()

    def export(
        self,
        output_dir: str | Path | None = None,
        input_dir: str | Path | None = None,
        format_name: str | None = None,
        name: str | None = None,
        fps: int | None = None,
    ) -> ExportResult:
        project = deepcopy(self.project)
        if fps is not None:
            if not 1 <= fps <= 240:
                raise ValueError("FPS deve estar entre 1 e 240.")
            project.fps = fps
        if format_name is not None:
            project.export.format = format_name
        if name is not None:
            project.export.name = name
        project.validate()
        if output_dir is None:
            destination = project.base_dir / project.export.output_dir
        else:
            destination = Path(output_dir).expanduser()
            if not destination.is_absolute():
                destination = Path.cwd() / destination
        effective_input = input_dir if input_dir is not None else self.renderer.input_dir
        renderer = SpriteRenderer(project, effective_input)
        frames = list(renderer.iter_frames(for_export=True))
        return export_frames(frames, project, project.export, destination.resolve())
