"""Fundos em vídeo: decodifica o mp4 uma vez, no tamanho final e no FPS da cena, e serve o quadro pelo tempo."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .errors import SpriteForgeError
from .webrender import find_ffmpeg

# Limite de memória para os quadros decodificados de um fundo. Acima disso o FPS de leitura cai.
MAX_BYTES = 768 * 1024 * 1024
MAX_FPS_LEITURA = 60.0


@dataclass(slots=True)
class VideoInfo:
    width: int
    height: int
    fps: float
    duration: float


def probe_video(path: Path) -> VideoInfo:
    """Lê largura, altura, FPS e duração do vídeo pelo texto que o ffmpeg imprime."""
    proc = subprocess.run(
        [find_ffmpeg(), "-hide_banner", "-i", str(path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=False,
    )
    text = proc.stderr.decode("utf-8", errors="replace")
    stream = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", text)
    if not stream:
        raise SpriteForgeError(f"Não consegui ler o vídeo de fundo {path.name}: {text.strip()[-300:]}")
    width, height = int(stream.group(1)), int(stream.group(2))
    fps_match = re.search(r"(\d+(?:\.\d+)?)\s*fps", text)
    fps = float(fps_match.group(1)) if fps_match else 24.0
    duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    duration = (
        int(duration_match.group(1)) * 3600 + int(duration_match.group(2)) * 60 + float(duration_match.group(3))
        if duration_match
        else 0.0
    )
    if duration <= 0:
        raise SpriteForgeError(f"O vídeo de fundo {path.name} não informa a duração.")
    return VideoInfo(width=width, height=height, fps=fps, duration=duration)


class VideoClip:
    """Quadros de um vídeo prontos para uso. ``frame_at(segundos)`` volta ao início quando ``loop`` é verdadeiro."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.info = probe_video(self.path)
        self._cache: dict[tuple[int, int, float], tuple[np.ndarray, float]] = {}

    @property
    def size(self) -> tuple[int, int]:
        return self.info.width, self.info.height

    def _decode(self, size: tuple[int, int], fps: float) -> tuple[np.ndarray, float]:
        width, height = size
        total = max(1.0, self.info.duration * fps)
        read_fps = min(fps, MAX_FPS_LEITURA)
        frame_bytes = width * height * 4
        if total * frame_bytes > MAX_BYTES:
            read_fps = max(1.0, MAX_BYTES / (frame_bytes * self.info.duration))
        cmd = [
            find_ffmpeg(), "-v", "error", "-i", str(self.path), "-an",
            "-vf", f"fps={read_fps:g},scale={width}:{height}:flags=lanczos",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if proc.returncode != 0 or len(proc.stdout) < frame_bytes:
            raise SpriteForgeError(
                f"ffmpeg não conseguiu ler o fundo {self.path.name}: {proc.stderr.decode('utf-8', errors='replace')[-400:]}"
            )
        count = len(proc.stdout) // frame_bytes
        frames = np.frombuffer(proc.stdout, dtype=np.uint8, count=count * frame_bytes).reshape(count, height, width, 4)
        return frames, read_fps

    def frames(self, size: tuple[int, int], fps: float) -> tuple[np.ndarray, float]:
        key = (size[0], size[1], round(fps, 3))
        if key not in self._cache:
            self._cache.clear()  # um tamanho por vez: evita acumular vários conjuntos de quadros na memória
            self._cache[key] = self._decode(size, fps)
        return self._cache[key]

    def frame_at(self, seconds: float, size: tuple[int, int], fps: float, loop: bool = True) -> Image.Image:
        frames, read_fps = self.frames(size, fps)
        duration = len(frames) / read_fps
        t = seconds % duration if loop else min(max(seconds, 0.0), duration - 1e-6)
        index = min(len(frames) - 1, max(0, int(t * read_fps)))
        return Image.fromarray(frames[index])


_clips: dict[str, VideoClip] = {}


def open_clip(path: Path) -> VideoClip:
    """Um VideoClip por arquivo, compartilhado entre os shots (o ffmpeg só roda uma vez)."""
    key = str(Path(path).resolve())
    if key not in _clips:
        if len(_clips) >= 4:
            _clips.pop(next(iter(_clips)))
        _clips[key] = VideoClip(Path(key))
    return _clips[key]
