"""Pastas padrão do projeto: ``personagens/`` (arquivos .sprite) e ``fundos/`` (vídeos mp4).

A CLI aceita o nome curto dentro dessas pastas (``--fundo praia``) além de um caminho completo.
A raiz do projeto é procurada a partir da pasta atual, do próprio pacote e da variável de ambiente
``SPRITEFORGE_RAIZ``.
"""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

from .errors import SpriteForgeError

PASTA_PERSONAGENS = "personagens"
PASTA_FUNDOS = "fundos"
EXT_PERSONAGEM = ".sprite"
EXT_VIDEO = (".mp4", ".webm", ".mov", ".mkv", ".m4v")


def _chave(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sem_acento.lower())


def _candidatas() -> list[Path]:
    pontos: list[Path] = []
    env = os.environ.get("SPRITEFORGE_RAIZ")
    if env:
        pontos.append(Path(env).expanduser())
    pontos.append(Path.cwd())
    pontos.append(Path(__file__).resolve().parent)
    visitadas: list[Path] = []
    for ponto in pontos:
        for pasta in (ponto, *ponto.parents):
            if pasta not in visitadas:
                visitadas.append(pasta)
    return visitadas


def raiz_projeto() -> Path | None:
    """Pasta que contém ``personagens/`` ou ``fundos/`` (ou o par package.json + cli/)."""
    for pasta in _candidatas():
        if (pasta / PASTA_PERSONAGENS).is_dir() or (pasta / PASTA_FUNDOS).is_dir():
            return pasta
        if (pasta / "package.json").is_file() and (pasta / "cli").is_dir():
            return pasta
    return None


def pasta_personagens() -> Path | None:
    raiz = raiz_projeto()
    return raiz / PASTA_PERSONAGENS if raiz else None


def pasta_fundos() -> Path | None:
    raiz = raiz_projeto()
    return raiz / PASTA_FUNDOS if raiz else None


def _listar(pasta: Path | None, extensoes: tuple[str, ...]) -> list[Path]:
    if pasta is None or not pasta.is_dir():
        return []
    return sorted(
        (item for item in pasta.iterdir() if item.is_file() and item.suffix.lower() in extensoes),
        key=lambda item: item.name.lower(),
    )


def listar_personagens() -> list[Path]:
    return _listar(pasta_personagens(), (EXT_PERSONAGEM,))


def listar_fundos() -> list[Path]:
    return _listar(pasta_fundos(), EXT_VIDEO)


def _resolver(ref: str | Path, pasta: Path | None, extensoes: tuple[str, ...], tipo: str) -> Path:
    texto = str(ref).strip()
    if not texto:
        raise SpriteForgeError(f"Informe um {tipo}.")
    caminho = Path(texto).expanduser()
    if caminho.is_file():
        return caminho.resolve()
    itens = _listar(pasta, extensoes)
    alvo = _chave(Path(texto).stem if Path(texto).suffix.lower() in extensoes else texto)
    for item in itens:
        if item.name.lower() == texto.lower() or _chave(item.stem) == alvo:
            return item.resolve()
    onde = f" Procurei também em {pasta}." if pasta else ""
    disponiveis = ", ".join(item.stem for item in itens) or "nenhum arquivo na pasta"
    raise SpriteForgeError(f"{tipo.capitalize()} não encontrado: {texto}.{onde} Disponíveis: {disponiveis}.")


def resolver_personagem(ref: str | Path) -> Path:
    """Caminho de um .sprite/JSON, ou o nome de um arquivo dentro de ``personagens/``."""
    return _resolver(ref, pasta_personagens(), (EXT_PERSONAGEM, ".json"), "personagem")


def resolver_fundo(ref: str | Path) -> Path:
    """Caminho de um vídeo/imagem, ou o nome de um mp4 dentro de ``fundos/``."""
    texto = str(ref).strip()
    caminho = Path(texto).expanduser()
    if caminho.is_file():
        return caminho.resolve()
    return _resolver(ref, pasta_fundos(), EXT_VIDEO, "fundo")


def achar_fundo_por_nome(src: str) -> Path | None:
    """Usado pelo carregador de cenas: ``src`` que não existe no disco pode ser um nome da pasta fundos/."""
    try:
        return resolver_fundo(src)
    except SpriteForgeError:
        return None
