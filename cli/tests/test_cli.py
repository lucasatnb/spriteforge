from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from spriteforge.cli import app

from .test_core import make_project


runner = CliRunner()


def test_build_and_preview_commands(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    from spriteforge.core.project import save_project

    project_path = save_project(project, tmp_path / "cli.sforge")
    output = tmp_path / "cli-dist"
    result = runner.invoke(app, ["build", str(project_path), "--output", str(output)])
    assert result.exit_code == 0, result.output
    assert (output / "hero.png").is_file()
    assert (output / "hero.json").is_file()
    gif = tmp_path / "preview.gif"
    result = runner.invoke(app, ["preview", str(project_path), "--fps", "12", "--out", str(gif)])
    assert result.exit_code == 0, result.output
    assert gif.is_file()


def test_invalid_format_returns_error(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    from spriteforge.core.project import save_project

    project_path = save_project(project, tmp_path / "invalid.sforge")
    result = runner.invoke(app, ["build", str(project_path), "--format", "video"])
    assert result.exit_code == 1
    assert "Erro" in result.output
