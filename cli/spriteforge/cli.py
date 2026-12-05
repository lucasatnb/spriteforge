from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import typer

from . import __version__
from .core.engine import SpriteForgeEngine
from .core.errors import SpriteForgeError
from .core.pastas import EXT_VIDEO, resolver_personagem
from .core.project import asset_paths, load_project
from .core.webproject import load_web_project, select_animation, select_character
from .core.resultado import build_resultado_render, caminho_resultado, write_resultado
from .core.webrender import RenderOptions, WebRenderer, export_render, infer_format
from .scene_cli import listar_pastas_fundos, listar_pastas_personagens, moves, resultado_app, scene_app, sequence

app = typer.Typer(
    name="spriteforge",
    help="SpriteForge — animação e empacotamento de sprites em modo GUI ou headless.",
    no_args_is_help=True,
    add_completion=False,
)

app.add_typer(scene_app, name="scene")
app.add_typer(resultado_app, name="resultado")
app.command("sequence")(sequence)
app.command("moves")(moves)


def _build(project_path: Path, input_dir: Path | None, output_dir: Path | None, format_name: str | None = None):
    project = load_project(project_path)
    engine = SpriteForgeEngine(project)
    result = engine.export(output_dir=output_dir, input_dir=input_dir, format_name=format_name)
    return project, result


def _print_result(result) -> None:
    typer.secho(f"Exportação concluída em {result.output_dir}", fg=typer.colors.GREEN)
    for file in result.files:
        typer.echo(f"  {file}")


@app.command()
def build(
    project: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="Arquivo .sforge"),
    input_dir: Optional[Path] = typer.Option(None, "--input", "-i", help="Pasta para substituir os sprites de entrada"),
    output_dir: Optional[Path] = typer.Option(None, "--output", "-o", help="Pasta de saída"),
    format_name: Optional[str] = typer.Option(None, "--format", "-f", help="sheet, gif ou frames"),
) -> None:
    """Gera os frames e exporta o projeto sem abrir uma janela."""
    try:
        _, result = _build(project, input_dir, output_dir, format_name)
        _print_result(result)
    except (SpriteForgeError, OSError, ValueError) as exc:
        typer.secho(f"Erro: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc


def _signature(project_path: Path, project, input_dir: Path | None) -> dict[str, tuple[int, int] | None]:
    paths = [project_path.resolve(), *asset_paths(project, input_dir)]
    signature: dict[str, tuple[int, int] | None] = {}
    for path in paths:
        try:
            stat = path.stat()
            signature[str(path)] = (stat.st_mtime_ns, stat.st_size)
        except FileNotFoundError:
            signature[str(path)] = None
    return signature


@app.command()
def watch(
    project: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="Arquivo .sforge"),
    input_dir: Optional[Path] = typer.Option(None, "--input", "-i", help="Pasta para substituir os sprites de entrada"),
    output_dir: Optional[Path] = typer.Option(None, "--output", "-o", help="Pasta de saída"),
    interval: float = typer.Option(0.75, "--interval", min=0.1, help="Intervalo de verificação em segundos"),
) -> None:
    """Recompila automaticamente quando o projeto ou uma imagem muda."""
    try:
        current_project, result = _build(project, input_dir, output_dir)
        _print_result(result)
        last_signature = _signature(project, current_project, input_dir)
        typer.echo(f"Monitorando alterações a cada {interval:g}s. Pressione Ctrl+C para sair.")
        while True:
            time.sleep(interval)
            signature = _signature(project, current_project, input_dir)
            if signature == last_signature:
                continue
            typer.echo("Alteração detectada; recompilando...")
            try:
                current_project, result = _build(project, input_dir, output_dir)
                _print_result(result)
            except (SpriteForgeError, OSError, ValueError) as exc:
                typer.secho(f"Erro na recompilação: {exc}", err=True, fg=typer.colors.RED)
            last_signature = _signature(project, current_project, input_dir)
    except KeyboardInterrupt:
        typer.echo("Monitoramento encerrado.")
    except (SpriteForgeError, OSError, ValueError) as exc:
        typer.secho(f"Erro: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc


@app.command()
def preview(
    project: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="Arquivo .sforge"),
    fps: Optional[int] = typer.Option(None, "--fps", min=1, max=240, help="FPS do GIF de teste"),
    out: Path = typer.Option(Path("preview.gif"), "--out", "-o", help="Caminho do GIF gerado"),
    input_dir: Optional[Path] = typer.Option(None, "--input", "-i", help="Pasta para substituir os sprites de entrada"),
) -> None:
    """Gera um GIF rápido usando as regras de exportação do projeto."""
    if out.suffix.lower() != ".gif":
        typer.secho("Erro: --out precisa terminar em .gif", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1)
    try:
        current_project = load_project(project)
        engine = SpriteForgeEngine(current_project)
        result = engine.export(
            output_dir=out.parent,
            input_dir=input_dir,
            format_name="gif",
            name=out.stem,
            fps=fps,
        )
        _print_result(result)
    except (SpriteForgeError, OSError, ValueError) as exc:
        typer.secho(f"Erro: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc


@app.command()
def render(
    project: str = typer.Argument(..., help="JSON do editor, .sprite ou nome em personagens/"),
    personagem: Optional[str] = typer.Option(None, "--personagem", "-p", help="Nome ou ID do personagem (padrão: o primeiro)"),
    movimento: Optional[str] = typer.Option(None, "--movimento", "-m", help="Nome ou ID do movimento (padrão: o primeiro)"),
    fundo: Optional[Path] = typer.Option(None, "--fundo", help="Imagem de cenário (pode ser bem grande) atrás do personagem"),
    fundo_vx: float = typer.Option(0.0, "--fundo-vx", help="Velocidade horizontal do cenário em px/s do canvas"),
    fundo_vy: float = typer.Option(0.0, "--fundo-vy", help="Velocidade vertical do cenário em px/s do canvas"),
    fundo_loop: bool = typer.Option(False, "--fundo-loop", help="Repete o cenário em mosaico para rolagem infinita"),
    sem_fundo: bool = typer.Option(False, "--sem-fundo", help="Fundo transparente: ignora o cenário do projeto e --fundo"),
    ignorar_assets: Optional[str] = typer.Option(None, "--ignorar-assets", help='Assets para não desenhar, por nome, separados por vírgula (ex.: "Cenário,Sombra")'),
    segundos: Optional[float] = typer.Option(None, "--segundos", "-d", min=0.1, help="Duração; padrão: um loop do movimento"),
    fps: Optional[float] = typer.Option(None, "--fps", min=1, max=240, help="FPS de saída; padrão: FPS do movimento"),
    escala: int = typer.Option(1, "--escala", "-s", min=1, max=16, help="Multiplicador do tamanho do canvas"),
    cor_fundo: str = typer.Option("#000000", "--cor-fundo", help="Cor de preenchimento do MP4 quando não há cenário"),
    assets_dir: Optional[Path] = typer.Option(None, "--assets-dir", help="Pasta base para localizar as imagens do projeto"),
    formato: Optional[str] = typer.Option(None, "--formato", "-f", help="mp4, webm, apng, gif ou frames; padrão: pela extensão de --saida"),
    saida: Path = typer.Option(Path("render.mp4"), "--saida", "-o", help="Arquivo de saída (ou pasta com --formato frames)"),
) -> None:
    """Renderiza personagem + movimento do editor web, com cenário rolante, e exporta vídeo."""
    try:
        project_path = resolver_personagem(project)
        if fundo is not None and fundo.suffix.lower() in EXT_VIDEO:
            raise SpriteForgeError(
                "O comando render só aceita imagem como fundo. Para fundo em vídeo (.mp4) use: "
                "spriteforge sequence <personagem> --movimentos Idle:2 --fundo <nome>."
            )
        web_project = load_web_project(project_path)
        character = select_character(web_project, personagem)
        animation = select_animation(character, movimento)
        fmt = (formato or infer_format(saida)).lower()
        options = RenderOptions(
            scale=escala,
            seconds=segundos,
            fps=fps,
            background_path=fundo,
            background_vx=fundo_vx,
            background_vy=fundo_vy,
            background_loop=fundo_loop,
            no_background=sem_fundo,
            ignore_assets={name.strip().lower() for name in (ignorar_assets or "").split(",") if name.strip()},
            assets_dir=assets_dir or project_path.parent,
            flatten_color=cor_fundo,
        )
        renderer = WebRenderer(character, animation, options)
        files = export_render(renderer, saida, fmt)
        destino = caminho_resultado(saida.resolve(), fmt)
        parametros = {
            "projeto": str(project_path),
            "personagem": character.name,
            "movimento": animation.name,
            "fundo": str(fundo.resolve()) if fundo else None,
            "fundo_vx": fundo_vx,
            "fundo_vy": fundo_vy,
            "fundo_loop": fundo_loop,
            "sem_fundo": sem_fundo,
            "ignorar_assets": sorted(options.ignore_assets),
            "segundos": segundos,
            "fps": fps,
            "escala": escala,
            "cor_fundo": cor_fundo,
            "assets_dir": str(assets_dir.resolve()) if assets_dir else None,
        }
        files = [
            *files,
            write_resultado(
                destino,
                build_resultado_render(
                    renderer, parametros=parametros, output=saida.resolve(), fmt=fmt, base_dir=destino.parent
                ),
            ),
        ]
        typer.secho(
            f"Render concluído: {character.name} / {animation.name} "
            f"({renderer.count} frames, {renderer.width}x{renderer.height}, {renderer.out_fps:g} fps)",
            fg=typer.colors.GREEN,
        )
        for file in files:
            typer.echo(f"  {file}")
    except (SpriteForgeError, OSError, ValueError) as exc:
        typer.secho(f"Erro: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc


@app.command("personagens")
def personagens_cmd(json_output: bool = typer.Option(False, "--json", help="Imprime em JSON")) -> None:
    """Lista os .sprite da pasta personagens/."""
    try:
        listar_pastas_personagens(json_output)
    except (SpriteForgeError, OSError, ValueError) as exc:
        typer.secho(f"Erro: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc


@app.command("fundos")
def fundos_cmd(json_output: bool = typer.Option(False, "--json", help="Imprime em JSON")) -> None:
    """Lista os vídeos .mp4 da pasta fundos/."""
    try:
        listar_pastas_fundos(json_output)
    except (SpriteForgeError, OSError, ValueError) as exc:
        typer.secho(f"Erro: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc


@app.command("gui")
def open_gui() -> None:
    """Abre a interface gráfica PySide6."""
    try:
        from .gui.app import main
    except ImportError as exc:
        typer.secho(
            "A GUI precisa do extra gráfico. Instale com: pip install -e '.[gui]'",
            err=True,
            fg=typer.colors.RED,
        )
        raise typer.Exit(code=1) from exc
    raise typer.Exit(code=main())


@app.command("version")
def version() -> None:
    """Mostra a versão instalada."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
