from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from .errors import ProjectError
from .models import Project


def load_project(path: str | Path) -> Project:
    project_path = Path(path).expanduser().resolve()
    try:
        raw = json.loads(project_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ProjectError(f"Projeto não encontrado: {project_path}") from exc
    except json.JSONDecodeError as exc:
        raise ProjectError(f"JSON inválido em {project_path}: {exc.msg} (linha {exc.lineno}).") from exc
    project = Project.from_dict(raw)
    project.base_dir = project_path.parent
    return project


def _safe_stem(value: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._")
    return stem or "asset"


def _source_path(project: Project, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (project.base_dir / path).resolve()


def _make_relative(project: Project, value: str, destination_dir: Path) -> str:
    source = _source_path(project, value)
    return Path(os.path.relpath(source, destination_dir)).as_posix()


def _copy_to_assets(project: Project, value: str, destination_dir: Path, stem: str) -> str:
    source = _source_path(project, value)
    if not source.is_file():
        raise ProjectError(f"Asset não encontrado ao salvar: {source}")
    assets_dir = destination_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    destination = assets_dir / f"{_safe_stem(stem)}{source.suffix.lower() or '.png'}"
    if source != destination.resolve():
        shutil.copy2(source, destination)
    return destination.relative_to(destination_dir).as_posix()


def save_project(project: Project, path: str | Path, copy_assets: bool = False) -> Path:
    destination = Path(path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    project.validate()
    if copy_assets:
        for layer in project.layers:
            layer.path = _copy_to_assets(project, layer.path, destination.parent, layer.id)
        if project.background.image:
            project.background.image = _copy_to_assets(
                project, project.background.image, destination.parent, "background"
            )
    else:
        for layer in project.layers:
            layer.path = _make_relative(project, layer.path, destination.parent)
        if project.background.image:
            project.background.image = _make_relative(project, project.background.image, destination.parent)
    project.base_dir = destination.parent
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(project.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(destination)
    return destination


def resolve_layer_path(project: Project, layer_path: str, input_dir: str | Path | None = None) -> Path:
    original = Path(layer_path).expanduser()
    if input_dir is None:
        return original.resolve() if original.is_absolute() else (project.base_dir / original).resolve()
    root = Path(input_dir).expanduser().resolve()
    candidates = []
    if not original.is_absolute():
        candidates.append(root / original)
    candidates.append(root / original.name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return candidates[-1].resolve()


def resolve_background_path(project: Project) -> Path | None:
    if not project.background.image:
        return None
    return _source_path(project, project.background.image)


def asset_paths(project: Project, input_dir: str | Path | None = None) -> list[Path]:
    paths = [resolve_layer_path(project, layer.path, input_dir) for layer in project.layers]
    background = resolve_background_path(project)
    if background:
        paths.append(background)
    return paths
