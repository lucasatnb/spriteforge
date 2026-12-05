from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image
from typer.testing import CliRunner

from spriteforge.cli import app
from spriteforge.core.errors import SceneError, SpriteForgeError
from spriteforge.core.pastas import listar_fundos, listar_personagens, resolver_fundo, resolver_personagem
from spriteforge.core.resultado import (
    caminho_resultado,
    load_resultado_scene,
    read_resultado,
    scene_to_dict,
)
from spriteforge.core.scene import SceneRenderer, export_scene, make_sequence_manifest, scene_from_dict

from .test_webrender import make_project

runner = CliRunner()
precisa_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg indisponível")


def montar_projeto(tmp_path: Path, monkeypatch=None) -> Path:
    """Cria personagens/heroi.sprite e (se houver ffmpeg) fundos/praia.mp4 numa raiz de projeto."""
    (tmp_path / "personagens").mkdir()
    (tmp_path / "fundos").mkdir()
    origem = make_project(tmp_path)
    (tmp_path / "personagens" / "heroi.sprite").write_text(origem.read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path


def criar_video(destino: Path, segundos: int = 2) -> Path:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=160x90:rate=10:duration={segundos}",
         "-pix_fmt", "yuv420p", str(destino)],
        check=True,
    )
    return destino


def test_pastas_resolvem_por_nome(tmp_path: Path, monkeypatch) -> None:
    raiz = montar_projeto(tmp_path)
    monkeypatch.setenv("SPRITEFORGE_RAIZ", str(raiz))
    monkeypatch.chdir(raiz)
    assert [item.name for item in listar_personagens()] == ["heroi.sprite"]
    assert resolver_personagem("heroi").name == "heroi.sprite"
    assert resolver_personagem("Heroi.sprite").name == "heroi.sprite"
    with pytest.raises(SpriteForgeError, match="Disponíveis"):
        resolver_personagem("naoexiste")
    assert listar_fundos() == []


@precisa_ffmpeg
def test_fundo_mp4_anima_pelo_tempo_e_aceita_nome_da_pasta(tmp_path: Path, monkeypatch) -> None:
    raiz = montar_projeto(tmp_path)
    monkeypatch.setenv("SPRITEFORGE_RAIZ", str(raiz))
    monkeypatch.chdir(raiz)
    criar_video(raiz / "fundos" / "praia.mp4")
    assert resolver_fundo("praia").name == "praia.mp4"
    data = make_sequence_manifest(raiz / "personagens" / "heroi.sprite", [("Idle", 1), ("Idle", 1)],
                                  width=32, height=18, fps=4, background=resolver_fundo("praia"), base_dir=raiz)
    scene = scene_from_dict(data, raiz)
    assert scene.shots[0].background.layers[0].video is not None
    renderer = SceneRenderer(scene)
    assert renderer.render(0).tobytes() != renderer.render(5).tobytes()  # o fundo muda com o tempo


@precisa_ffmpeg
def test_resultado_guarda_tudo_e_volta_igual(tmp_path: Path, monkeypatch) -> None:
    raiz = montar_projeto(tmp_path)
    monkeypatch.setenv("SPRITEFORGE_RAIZ", str(raiz))
    monkeypatch.chdir(raiz)
    video = criar_video(raiz / "fundos" / "praia.mp4")
    data = make_sequence_manifest(raiz / "personagens" / "heroi.sprite", [("Idle", 1), ("Idle", 1)],
                                  width=32, height=18, fps=4, background=video, base_dir=raiz)
    renderer = SceneRenderer(scene_from_dict(data, raiz))
    saida = raiz / "dist" / "jornada.mp4"
    arquivos = export_scene(renderer, saida, "mp4", argumentos={"fps": 4})
    resultado = caminho_resultado(saida, "mp4")
    assert resultado in arquivos and resultado.name == "jornada.resultado"

    conteudo = read_resultado(resultado)
    assert conteudo["saida"]["quadros"] == 8
    assert conteudo["fundos"][0]["tipo"] == "video"
    assert conteudo["linha_do_tempo"][1]["quadro_inicial"] == 4
    ator = conteudo["cena"]["shots"][0]["actors"][0]
    assert {"x", "y", "scale", "anchor", "z", "move"} - set(ator) == {"move"}  # todos os valores explícitos

    cena, _ = load_resultado_scene(resultado)
    volta = SceneRenderer(cena)
    assert all(renderer.render(i).tobytes() == volta.render(i).tobytes() for i in range(renderer.count))

    conteudo["cena"]["shots"][0]["actors"][0]["x"] = 5
    resultado.write_text(json.dumps(conteudo), encoding="utf-8")
    assert load_resultado_scene(resultado)[0].shots[0].actors[0].x == 5


def test_scene_to_dict_e_resultado_invalido(tmp_path: Path) -> None:
    raiz = montar_projeto(tmp_path)
    data = make_sequence_manifest(raiz / "personagens" / "heroi.sprite", [("Idle", 1)], width=8, height=8, base_dir=raiz)
    cena = scene_from_dict(data, raiz)
    explicito = scene_to_dict(cena, raiz)
    assert explicito["cast"]["main"]["source"] == "personagens/heroi.sprite"
    assert scene_to_dict(scene_from_dict(explicito, raiz), raiz) == explicito

    ruim = tmp_path / "x.resultado"
    ruim.write_text(json.dumps({"format": "outra.coisa"}), encoding="utf-8")
    with pytest.raises(SceneError, match="não é um arquivo .resultado"):
        read_resultado(ruim)


def test_sequence_por_nome_grava_resultado_e_resultado_render(tmp_path: Path, monkeypatch) -> None:
    raiz = montar_projeto(tmp_path)
    monkeypatch.setenv("SPRITEFORGE_RAIZ", str(raiz))
    monkeypatch.chdir(raiz)
    saida = raiz / "dist" / "seq"
    resultado = runner.invoke(app, ["sequence", "heroi", "--movimentos", "Idle:0.5", "--fps", "2",
                                    "--largura", "4", "--altura", "4", "--saida", str(saida), "--formato", "frames"])
    assert resultado.exit_code == 0, resultado.output
    arquivo = saida / "cena.resultado"
    assert arquivo.is_file()

    inspecao = runner.invoke(app, ["resultado", "inspect", str(arquivo)])
    assert inspecao.exit_code == 0, inspecao.output
    assert "main" in inspecao.output

    novo = raiz / "dist" / "seq2"
    de_novo = runner.invoke(app, ["resultado", "render", str(arquivo), "--saida", str(novo), "--formato", "frames"])
    assert de_novo.exit_code == 0, de_novo.output
    assert (novo / "cena.resultado").is_file() and (novo / "frame_0001.png").is_file()


def test_render_simples_grava_resultado_e_repete(tmp_path: Path) -> None:
    projeto = make_project(tmp_path)
    saida = tmp_path / "out" / "boneco.apng"
    executado = runner.invoke(app, ["render", str(projeto), "--saida", str(saida), "--escala", "2"])
    assert executado.exit_code == 0, executado.output
    arquivo = saida.with_suffix(".resultado")
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    assert dados["tipo"] == "render" and dados["parametros"]["escala"] == 2
    de_novo = runner.invoke(app, ["resultado", "render", str(arquivo), "--saida", str(tmp_path / "out" / "outro.apng")])
    assert de_novo.exit_code == 0, de_novo.output
    assert Image.open(tmp_path / "out" / "outro.apng").size == (8, 8)
