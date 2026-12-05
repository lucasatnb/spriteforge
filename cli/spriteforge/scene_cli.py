from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer

from .core.errors import SceneError, SpriteForgeError
from .core.pastas import listar_fundos, listar_personagens, resolver_fundo, resolver_personagem
from .core.resultado import (
    caminho_resultado,
    load_resultado_scene,
    read_resultado,
    render_simples,
    resolve_output,
    build_resultado_render,
    write_resultado,
)
from .core.scene import (
    SceneRenderer,
    export_scene,
    load_scene,
    make_sequence_manifest,
    parse_clip_list,
    resolve_scene_output,
    scene_from_dict,
    write_scene,
)
from .core.webproject import load_web_project, select_character
from .core.webrender import export_render, infer_format

scene_app = typer.Typer(
    name="scene",
    help="Roteiros com vários shots, personagens, cenários e câmera.",
    no_args_is_help=True,
    add_completion=False,
)

resultado_app = typer.Typer(
    name="resultado",
    help="Arquivos .resultado: tudo o que a CLI colocou no vídeo, para ajustes finos e nova renderização.",
    no_args_is_help=True,
    add_completion=False,
)


def _error(exc: Exception) -> typer.Exit:
    typer.secho(f"Erro: {exc}", err=True, fg=typer.colors.RED)
    return typer.Exit(code=1)


def _print_files(files: list[Path]) -> None:
    for file in files:
        typer.echo(f"  {file}")


def _print_summary(summary: dict) -> None:
    typer.echo(f"{summary['name']} — {summary['duration_seconds']:g}s, {summary['frame_count']} frames")
    typer.echo(f"Canvas: {summary['canvas']['width']}x{summary['canvas']['height']} · {summary['fps']:g} FPS")
    for member in summary["cast"]:
        typer.echo(f"Cast {member['id']}: {member['character']} ({', '.join(member['animations'])})")
    for shot in summary["shots"]:
        actors = ", ".join(f"{actor['cast']} / {actor['animation']}" for actor in shot["actors"]) or "sem atores"
        typer.echo(f"  {shot['id']}: {shot['duration_seconds']:g}s · {actors}")


def _render_scene(
    scene,
    output: Path,
    format_name: str,
    scale: int,
    fps: float | None,
    force: bool,
    json_output: bool = False,
    argumentos: dict | None = None,
    salvar_resultado: bool = True,
) -> None:
    renderer = SceneRenderer(scene, scale=scale, fps=fps)
    files = export_scene(renderer, output, format_name, force=force, argumentos=argumentos, resultado=salvar_resultado)
    if json_output:
        payload = renderer.metadata()
        payload["output"] = str(output)
        payload["output_format"] = format_name
        payload["files"] = [str(file) for file in files]
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    typer.secho(
        f"Sequência concluída: {scene.name} ({renderer.count} frames, "
        f"{renderer.width}x{renderer.height}, {renderer.out_fps:g} fps)",
        fg=typer.colors.GREEN,
    )
    _print_files(files)


def _escolher_fundo(source: Path, personagem: Optional[str], fundo: Optional[str], sem_fundo: bool) -> Path | None:
    """--fundo (caminho ou nome em fundos/); sem ele, usa o fundo mp4 escolhido para o personagem no editor."""
    if sem_fundo:
        return None
    if fundo:
        return resolver_fundo(fundo)
    background = select_character(load_web_project(source), personagem).background or {}
    nome = background.get("videoName")
    if background.get("mode") == "video" and nome:
        try:
            escolhido = resolver_fundo(nome)
        except SpriteForgeError as exc:
            typer.secho(f"Aviso: o fundo do editor ({nome}) não foi encontrado em fundos/; seguindo sem fundo. {exc}", err=True, fg=typer.colors.YELLOW)
            return None
        typer.echo(f"Fundo do editor: {escolhido.name}")
        return escolhido
    return None


@scene_app.command("validate")
def validate_scene(
    manifest: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="Arquivo .scene.json"),
    json_output: bool = typer.Option(False, "--json", help="Imprime o resultado em JSON para scripts"),
) -> None:
    """Valida referências, movimentos, imagens e duração sem renderizar."""
    try:
        scene = load_scene(manifest)
        if json_output:
            typer.echo(json.dumps(scene.summary(), ensure_ascii=False, indent=2))
        else:
            typer.secho(f"OK {manifest} — cena válida", fg=typer.colors.GREEN)
            _print_summary(scene.summary())
    except (SpriteForgeError, OSError, ValueError) as exc:
        raise _error(exc) from exc


@scene_app.command("inspect")
def inspect_scene(
    manifest: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="Arquivo .scene.json"),
    json_output: bool = typer.Option(False, "--json", help="Imprime o resultado em JSON para scripts"),
) -> None:
    """Mostra o elenco, os shots e os movimentos resolvidos."""
    validate_scene(manifest, json_output)


@scene_app.command("render")
def render_scene(
    manifest: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="Arquivo .scene.json"),
    saida: Optional[Path] = typer.Option(None, "--saida", "--output", "-o", help="Arquivo de saída ou pasta com --formato frames"),
    formato: Optional[str] = typer.Option(None, "--formato", "--format", "-f", help="mp4, webm, apng, gif ou frames"),
    escala: Optional[int] = typer.Option(None, "--escala", "--scale", "-s", min=1, max=16, help="Multiplicador do canvas"),
    fps: Optional[float] = typer.Option(None, "--fps", min=1, max=240, help="FPS de saída"),
    forcar: bool = typer.Option(False, "--forcar", "--force", help="Permite substituir a saída existente"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Resolve e mostra o plano sem gravar arquivos"),
    json_output: bool = typer.Option(False, "--json", help="Com --dry-run, imprime o plano em JSON"),
) -> None:
    """Renderiza todos os shots do manifesto em um único arquivo."""
    try:
        scene = load_scene(manifest)
        output = resolve_scene_output(scene, saida)
        format_name = (formato or (infer_format(output) if saida is not None else scene.output.get("format")) or infer_format(output)).lower()
        scale = escala or int(scene.output.get("scale", 1))
        if dry_run:
            renderer = SceneRenderer(scene, scale=scale, fps=fps)
            payload = renderer.metadata()
            payload.update({"output": str(output), "output_format": format_name, "dry_run": True})
            typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
            return
        _render_scene(
            scene,
            output,
            format_name,
            scale,
            fps,
            forcar,
            argumentos={"manifesto": str(manifest.resolve()), "formato": format_name, "escala": scale, "fps": fps},
        )
    except (SpriteForgeError, OSError, ValueError) as exc:
        raise _error(exc) from exc


@scene_app.command("init")
def init_scene(
    source: str = typer.Argument(..., help="Personagem: caminho de .sprite/JSON ou nome em personagens/"),
    output: Path = typer.Option(Path("cena.scene.json"), "--output", "-o", help="Manifesto a criar"),
    personagem: Optional[str] = typer.Option(None, "--personagem", "-p", help="Nome ou ID do personagem"),
    movimentos: Optional[str] = typer.Option(None, "--movimentos", "-m", help="Ex.: Idle:2,Caminhada:4; padrão: todos"),
    fundo: Optional[str] = typer.Option(None, "--fundo", help="Fundo: imagem ou vídeo .mp4 (caminho ou nome em fundos/)"),
    fundo_vx: float = typer.Option(0.0, "--fundo-vx", help="Velocidade horizontal do cenário em px/s"),
    fundo_vy: float = typer.Option(0.0, "--fundo-vy", help="Velocidade vertical do cenário em px/s"),
    fundo_loop: bool = typer.Option(True, "--fundo-loop/--sem-fundo-loop", help="Repete o cenário para rolagem infinita"),
    sem_fundo: bool = typer.Option(False, "--sem-fundo", help="Ignora o cenário e mantém alpha na saída"),
    largura: int = typer.Option(320, "--largura", min=1, help="Largura do canvas"),
    altura: int = typer.Option(180, "--altura", min=1, help="Altura do canvas"),
    fps: float = typer.Option(12, "--fps", min=1, max=240, help="FPS da sequência"),
    escala_personagem: Optional[float] = typer.Option(None, "--escala-personagem", min=0.001, help="Escala absoluta do personagem no canvas"),
    transicao: float = typer.Option(0.25, "--transicao", min=0, help="Duração do fade entre shots"),
    forcar: bool = typer.Option(False, "--forcar", "--force", help="Permite substituir o manifesto"),
) -> None:
    """Cria um roteiro editável usando os movimentos que já existem no personagem."""
    try:
        source = resolver_personagem(source)
        project = load_web_project(source.resolve())
        character = select_character(project, personagem)
        fundo_escolhido = _escolher_fundo(source, personagem, fundo, sem_fundo)
        clips = parse_clip_list(movimentos) if movimentos else [
            (animation.name, max(1.0, len(animation.frames) / animation.fps))
            for animation in character.animations
        ]
        data = make_sequence_manifest(
            source,
            clips,
            character=character.name,
            width=largura,
            height=altura,
            fps=fps,
            actor_scale=escala_personagem,
            background=fundo_escolhido,
            background_vx=fundo_vx,
            background_vy=fundo_vy,
            background_loop=fundo_loop,
            no_background=sem_fundo,
            transition=transicao,
            base_dir=output.resolve().parent,
        )
        destination = write_scene(output, data, force=forcar)
        typer.secho(f"Manifesto criado: {destination}", fg=typer.colors.GREEN)
        typer.echo(f"Valide: spriteforge scene validate {destination}")
        typer.echo(f"Renderize: spriteforge scene render {destination} --saida dist/cena.mp4")
    except (SpriteForgeError, OSError, ValueError) as exc:
        raise _error(exc) from exc


def sequence(
    source: str = typer.Argument(..., help="Personagem: caminho de .sprite/JSON ou nome em personagens/"),
    movimentos: str = typer.Option(..., "--movimentos", "-m", help="Sequência nome:segundos, ex.: Idle:2,Caminhada:4"),
    personagem: Optional[str] = typer.Option(None, "--personagem", "-p", help="Nome ou ID do personagem"),
    fundo: Optional[str] = typer.Option(None, "--fundo", help="Fundo: imagem ou vídeo .mp4 (caminho ou nome em fundos/)"),
    fundo_vx: float = typer.Option(0.0, "--fundo-vx", help="Velocidade horizontal adicional do cenário"),
    fundo_vy: float = typer.Option(0.0, "--fundo-vy", help="Velocidade vertical adicional do cenário"),
    fundo_loop: bool = typer.Option(True, "--fundo-loop/--sem-fundo-loop", help="Repete o cenário"),
    sem_fundo: bool = typer.Option(False, "--sem-fundo", help="Ignora o cenário e mantém alpha na saída"),
    largura: int = typer.Option(320, "--largura", min=1, help="Largura do canvas"),
    altura: int = typer.Option(180, "--altura", min=1, help="Altura do canvas"),
    fps: float = typer.Option(12, "--fps", min=1, max=240, help="FPS de saída"),
    escala_personagem: Optional[float] = typer.Option(None, "--escala-personagem", min=0.001, help="Escala absoluta do personagem"),
    transicao: float = typer.Option(0.25, "--transicao", min=0, help="Fade entre movimentos; 0 desativa"),

    saida: Path = typer.Option(Path("dist/sequencia.mp4"), "--saida", "--output", "-o", help="Arquivo de saída ou pasta com --formato frames"),
    formato: Optional[str] = typer.Option(None, "--formato", "--format", "-f", help="mp4, webm, apng, gif ou frames"),
    escala: int = typer.Option(1, "--escala", "--scale", "-s", min=1, max=16, help="Multiplicador do canvas"),
    manifest: Optional[Path] = typer.Option(None, "--manifest", help="Também salva o roteiro .scene.json gerado"),
    forcar: bool = typer.Option(False, "--forcar", "--force", help="Permite substituir saída e manifesto"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Mostra o plano sem renderizar"),
    json_output: bool = typer.Option(False, "--json", help="Com --dry-run, imprime o plano em JSON"),
) -> None:
    """Uma linha: encadeia movimentos prontos, anima o fundo e exporta."""
    try:
        clips = parse_clip_list(movimentos)
        source = resolver_personagem(source)
        fundo_escolhido = _escolher_fundo(source, personagem, fundo, sem_fundo)
        base_dir = manifest.resolve().parent if manifest else Path.cwd()
        data = make_sequence_manifest(
            source,
            clips,
            character=personagem,
            width=largura,
            height=altura,
            fps=fps,
            actor_scale=escala_personagem,
            background=fundo_escolhido,
            background_vx=fundo_vx,
            background_vy=fundo_vy,
            background_loop=fundo_loop,
            no_background=sem_fundo,
            transition=transicao,
            base_dir=base_dir,
            output=saida,
        )
        scene = scene_from_dict(data, base_dir)
        output = resolve_scene_output(scene, saida)
        format_name = (formato or infer_format(output)).lower()
        if manifest and not dry_run:
            write_scene(manifest, data, force=forcar)
            typer.echo(f"Manifesto salvo: {manifest.resolve()}")
        if dry_run:
            renderer = SceneRenderer(scene, scale=escala, fps=fps)
            payload = renderer.metadata()
            payload.update({"output": str(output), "output_format": format_name, "dry_run": True})
            typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
            return
        argumentos = {
            "personagem": personagem,
            "personagem_arquivo": str(source),
            "movimentos": movimentos,
            "fundo": str(fundo_escolhido) if fundo_escolhido else None,
            "fundo_vx": fundo_vx,
            "fundo_vy": fundo_vy,
            "fundo_loop": fundo_loop,
            "sem_fundo": sem_fundo,
            "largura": largura,
            "altura": altura,
            "fps": fps,
            "escala_personagem": escala_personagem,
            "transicao": transicao,
            "formato": format_name,
            "escala": escala,
        }
        _render_scene(scene, output, format_name, escala, fps, forcar, json_output, argumentos=argumentos)
    except (SpriteForgeError, OSError, ValueError) as exc:
        raise _error(exc) from exc


def moves(
    source: str = typer.Argument(..., help="Personagem: caminho de .sprite/JSON ou nome em personagens/"),
    personagem: Optional[str] = typer.Option(None, "--personagem", "-p", help="Nome ou ID do personagem"),
    json_output: bool = typer.Option(False, "--json", help="Imprime os movimentos em JSON"),
) -> None:
    """Lista os movimentos prontos que podem entrar em uma sequência."""
    try:
        project = load_web_project(resolver_personagem(source))
        character = select_character(project, personagem)
        payload = {
            "character": character.name,
            "id": character.id,
            "animations": [
                {
                    "id": animation.id,
                    "name": animation.name,
                    "fps": animation.fps,
                    "frames": len(animation.frames),
                    "duration_seconds": round(len(animation.frames) / animation.fps, 4),
                    "loop": animation.loop,
                }
                for animation in character.animations
            ],
        }
        if json_output:
            typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
            return
        typer.echo(f"{character.name} — movimentos disponíveis")
        for animation in payload["animations"]:
            typer.echo(
                f"  {animation['name']}: {animation['frames']} frames · "
                f"{animation['duration_seconds']:g}s · {animation['fps']:g} FPS"
                f"{' · loop' if animation['loop'] else ''}"
            )
    except (SpriteForgeError, OSError, ValueError) as exc:
        raise _error(exc) from exc


# --------------------------------------------------------------------------- resultado


def _print_resultado(data: dict) -> None:
    saida = data.get("saida") or {}
    typer.echo(
        f"{data.get('tipo', 'cena')} · {saida.get('largura')}x{saida.get('altura')} · {saida.get('fps')} FPS · "
        f"{saida.get('quadros')} quadros · {saida.get('formato')}"
    )
    typer.echo(f"Gerado em {data.get('gerado_em')} por: {data.get('comando')}")
    typer.echo(f"Vídeo: {saida.get('arquivo')}")
    for item in data.get("personagens") or []:
        movimentos = ", ".join(m["nome"] for m in item.get("movimentos", []))
        typer.echo(f"Personagem {item['id']}: {item['nome']} ({item['arquivo']}) — {len(item.get('pecas', []))} peças; {movimentos}")
    for fundo in data.get("fundos") or []:
        extra = f" · {fundo['largura']}x{fundo['altura']} · {fundo['duracao_segundos']}s" if fundo.get("tipo") == "video" else ""
        typer.echo(f"Fundo {fundo['tipo']}: {fundo['arquivo']}{extra} · shots: {', '.join(fundo['shots'])}")
    for shot in data.get("linha_do_tempo") or []:
        atores = ", ".join(f"{a['personagem']}/{a['movimento']}" for a in shot["atores"]) or "sem atores"
        typer.echo(
            f"  {shot['shot']}: {shot['inicio_segundos']}s–{shot['fim_segundos']}s "
            f"(quadros {shot['quadro_inicial']}–{shot['quadro_final']}) · {atores}"
        )


@resultado_app.command("inspect")
def inspect_resultado(
    arquivo: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="Arquivo .resultado"),
    json_output: bool = typer.Option(False, "--json", help="Imprime o conteúdo completo em JSON"),
) -> None:
    """Mostra o que a CLI colocou: personagens, fundos, shots e quadros."""
    try:
        data = read_resultado(arquivo)
        if json_output:
            typer.echo(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            _print_resultado(data)
            typer.echo("Para ajustar: edite o bloco 'cena' (ou 'parametros') e rode 'spriteforge resultado render'.")
    except (SpriteForgeError, OSError, ValueError) as exc:
        raise _error(exc) from exc


@resultado_app.command("render")
def render_resultado(
    arquivo: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="Arquivo .resultado (editado ou não)"),
    saida: Optional[Path] = typer.Option(None, "--saida", "--output", "-o", help="Vídeo de saída; padrão: o mesmo do .resultado"),
    formato: Optional[str] = typer.Option(None, "--formato", "--format", "-f", help="mp4, webm, apng, gif ou frames"),
    escala: Optional[int] = typer.Option(None, "--escala", "--scale", "-s", min=1, max=16, help="Multiplicador do canvas"),
    fps: Optional[float] = typer.Option(None, "--fps", min=1, max=240, help="FPS de saída"),
    forcar: bool = typer.Option(False, "--forcar", "--force", help="Permite substituir o vídeo existente"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Resolve e mostra o plano sem gravar arquivos"),
) -> None:
    """Gera o vídeo de novo a partir de um .resultado, usando os valores ajustados."""
    try:
        source = arquivo.resolve()
        data = read_resultado(source)
        saida_info = data.get("saida") or {}
        output = resolve_output(data, source, saida)
        format_name = (formato or (infer_format(output) if saida is not None else saida_info.get("formato")) or infer_format(output)).lower()
        if data.get("tipo", "cena") == "render":
            renderer = render_simples(data.get("parametros") or {}, source.parent)
            if dry_run:
                typer.echo(f"{renderer.count} quadros, {renderer.width}x{renderer.height}, {renderer.out_fps:g} fps -> {output}")
                return
            if output.exists() and not forcar and format_name != "frames":
                raise SceneError(f"O arquivo {output} já existe. Use --forcar para substituí-lo.")
            files = export_render(renderer, output, format_name)
            destino = caminho_resultado(output, format_name)
            if destino != source:
                parametros = {**(data.get("parametros") or {})}
                base = destino.parent
                novo = build_resultado_render(
                    renderer,
                    parametros=_parametros_absolutos(parametros, source.parent),
                    output=output,
                    fmt=format_name,
                    base_dir=base,
                )
                files = [*files, write_resultado(destino, novo)]
            typer.secho(f"Render concluído ({renderer.count} frames, {renderer.width}x{renderer.height})", fg=typer.colors.GREEN)
            _print_files(files)
            return
        scene, _ = load_resultado_scene(source)
        scale = escala or int(saida_info.get("escala") or scene.output.get("scale", 1))
        if dry_run:
            renderer = SceneRenderer(scene, scale=scale, fps=fps)
            payload = renderer.metadata()
            payload.update({"output": str(output), "output_format": format_name, "dry_run": True})
            typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
            return
        # O .resultado de origem é o que o usuário ajustou: nunca o sobrescrevemos.
        salvar = caminho_resultado(output, format_name) != source
        _render_scene(
            scene,
            output,
            format_name,
            scale,
            fps,
            forcar,
            argumentos={"origem": str(source), "formato": format_name, "escala": scale, "fps": fps},
            salvar_resultado=salvar,
        )
        if not salvar:
            typer.echo(f"O arquivo {source.name} foi mantido como você deixou.")
    except (SpriteForgeError, OSError, ValueError) as exc:
        raise _error(exc) from exc


def _parametros_absolutos(parametros: dict, base: Path) -> dict:
    """Troca caminhos relativos ao .resultado de origem por absolutos, para regravar noutra pasta."""
    resultado = dict(parametros)
    for chave in ("projeto", "fundo", "assets_dir"):
        valor = resultado.get(chave)
        if valor:
            caminho = Path(str(valor)).expanduser()
            resultado[chave] = str(caminho if caminho.is_absolute() else (base / caminho).resolve())
    return resultado


# --------------------------------------------------------------------------- pastas


def listar_pastas_personagens(json_output: bool = False) -> None:
    arquivos = listar_personagens()
    itens = []
    for arquivo in arquivos:
        try:
            personagem = select_character(load_web_project(arquivo), None)
            itens.append(
                {
                    "arquivo": str(arquivo),
                    "nome": personagem.name,
                    "pecas": len(personagem.assets),
                    "imagens": sum(1 + len(asset.variants) for asset in personagem.assets),
                    "movimentos": [animation.name for animation in personagem.animations],
                }
            )
        except SpriteForgeError as exc:
            itens.append({"arquivo": str(arquivo), "erro": str(exc)})
    if json_output:
        typer.echo(json.dumps(itens, ensure_ascii=False, indent=2))
        return
    if not itens:
        typer.echo("Nenhum .sprite na pasta personagens/. Salve um pelo editor (aba Personagens) ou copie para lá.")
        return
    for item in itens:
        if "erro" in item:
            typer.echo(f"  {Path(item['arquivo']).stem}: ERRO {item['erro']}")
        else:
            typer.echo(
                f"  {Path(item['arquivo']).stem}: {item['nome']} · {item['pecas']} peças ({item['imagens']} imagens) · "
                f"{', '.join(item['movimentos']) or 'sem movimentos'}"
            )


def listar_pastas_fundos(json_output: bool = False) -> None:
    from .core.video import probe_video

    itens = []
    for arquivo in listar_fundos():
        try:
            info = probe_video(arquivo)
            itens.append({"arquivo": str(arquivo), "largura": info.width, "altura": info.height, "fps": info.fps, "duracao_segundos": info.duration})
        except SpriteForgeError as exc:
            itens.append({"arquivo": str(arquivo), "erro": str(exc)})
    if json_output:
        typer.echo(json.dumps(itens, ensure_ascii=False, indent=2))
        return
    if not itens:
        typer.echo("Nenhum vídeo na pasta fundos/. Coloque arquivos .mp4 lá e use --fundo <nome>.")
        return
    for item in itens:
        if "erro" in item:
            typer.echo(f"  {Path(item['arquivo']).stem}: ERRO {item['erro']}")
        else:
            typer.echo(f"  {Path(item['arquivo']).stem}: {item['largura']}x{item['altura']} · {item['duracao_segundos']:g}s · {item['fps']:g} fps")
