from __future__ import annotations

import math
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from .errors import ExportError, SpriteForgeError
from .webproject import WebAnimation, WebCharacter, load_image_source, resolve_world_transforms


@dataclass(slots=True)
class RenderOptions:
    scale: int = 1
    seconds: float | None = None
    fps: float | None = None
    background_path: Path | None = None
    background_vx: float = 0.0
    background_vy: float = 0.0
    background_loop: bool = False
    no_background: bool = False
    ignore_assets: set[str] = field(default_factory=set)
    assets_dir: Path = Path(".")
    flatten_color: str = "#000000"


def hex_to_rgba(value: str) -> tuple[int, int, int, int]:
    text = value.strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) == 6:
        text += "ff"
    if len(text) != 8:
        raise SpriteForgeError(f"Cor inválida: {value}")
    try:
        r, g, b, a = (int(text[i : i + 2], 16) for i in (0, 2, 4, 6))
    except ValueError as exc:
        raise SpriteForgeError(f"Cor inválida: {value}") from exc
    return (r, g, b, a)


class WebRenderer:
    """Renderiza um personagem + movimento do editor web, com cenário rolante opcional."""

    def __init__(self, character: WebCharacter, animation: WebAnimation, options: RenderOptions):
        self.character = character
        self.animation = animation
        self.options = options
        self.width = character.canvas_width * options.scale
        self.height = character.canvas_height * options.scale
        self.src_fps = animation.fps or 8
        self.out_fps = options.fps or self.src_fps
        duration = options.seconds if options.seconds else len(animation.frames) / self.src_fps
        self.count = max(1, round(duration * self.out_fps))
        self._images: dict[str, Image.Image] = {}
        self._scrolling_bg: Image.Image | None = None
        self._static_bg: Image.Image | None = None
        self._solid_bg: tuple[int, int, int, int] | None = None
        self._prepare_background()

    def _prepare_background(self) -> None:
        opt = self.options
        if opt.no_background:
            return
        if opt.background_path:
            source = load_image_source(str(opt.background_path), opt.assets_dir)
            self._scrolling_bg = source.resize(
                (max(1, source.width * opt.scale), max(1, source.height * opt.scale)),
                Image.Resampling.NEAREST,
            )
            return
        bg = self.character.background
        if not bg.get("showInExport"):
            return
        if bg.get("mode") == "solid" and bg.get("color"):
            self._solid_bg = hex_to_rgba(bg["color"])
        elif bg.get("mode") == "image" and bg.get("imageSrc"):
            source = load_image_source(bg["imageSrc"], opt.assets_dir)
            self._static_bg = source.resize((self.width, self.height), Image.Resampling.NEAREST)

    def _asset_image(self, asset_id: str, src: str) -> Image.Image:
        if asset_id not in self._images:
            self._images[asset_id] = load_image_source(src, self.options.assets_dir)
        return self._images[asset_id]

    def _draw_scrolling_bg(self, canvas: Image.Image, t: float) -> Image.Image:
        opt = self.options
        img = self._scrolling_bg
        assert img is not None
        ox = round(opt.background_vx * t * opt.scale)
        oy = round(opt.background_vy * t * opt.scale)
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        if opt.background_loop:
            base_x = ox % img.width
            if base_x > 0:
                base_x -= img.width
            base_y = oy % img.height
            if base_y > 0:
                base_y -= img.height
            for x in range(base_x, self.width, img.width):
                for y in range(base_y, self.height, img.height):
                    layer.paste(img, (x, y), img)
        else:
            layer.paste(img, (ox, oy), img)
        return Image.alpha_composite(canvas, layer)

    def render(self, index: int) -> Image.Image:
        opt = self.options
        t = index / self.out_fps
        canvas = Image.new("RGBA", (self.width, self.height), self._solid_bg or (0, 0, 0, 0))
        if self._static_bg is not None:
            canvas = Image.alpha_composite(canvas, self._static_bg)
        if self._scrolling_bg is not None:
            canvas = self._draw_scrolling_bg(canvas, t)

        frame_index = math.floor(t * self.src_fps)
        total = len(self.animation.frames)
        frame_index = frame_index % total if self.animation.loop else min(frame_index, total - 1)
        transforms = resolve_world_transforms(self.character, self.animation.frames[frame_index])

        for asset in self.character.assets:
            if asset.name.lower() in opt.ignore_assets:
                continue
            tr = transforms.get(asset.id)
            if not tr or not tr.get("visible", True):
                continue
            # variant 0 = imagem principal; n = asset.variants[n - 1] (inválido cai na principal)
            try:
                variant = int(tr.get("variant") or 0)
            except (TypeError, ValueError):
                variant = 0
            source = asset.variants[variant - 1] if 0 < variant <= len(asset.variants) else asset
            img = self._asset_image(f"{asset.id}#{variant}" if source is not asset else asset.id, source.src)
            base_w = source.width or img.width
            base_h = source.height or img.height
            w = max(1, round(base_w * float(tr.get("scaleX", 1)) * opt.scale))
            h = max(1, round(base_h * float(tr.get("scaleY", 1)) * opt.scale))
            sprite = img.resize((w, h), Image.Resampling.NEAREST)
            if tr.get("flipX"):
                sprite = sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            rotation = float(tr.get("rotation", 0))
            if rotation:
                sprite = sprite.rotate(-rotation, expand=True, resample=Image.Resampling.BICUBIC)
            opacity = float(tr.get("opacity", 1))
            if opacity < 1:
                sprite.putalpha(sprite.getchannel("A").point(lambda v: round(v * opacity)))
            cx = round(float(tr.get("x", 0)) * opt.scale)
            cy = round(float(tr.get("y", 0)) * opt.scale)
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            layer.paste(sprite, (cx - sprite.width // 2, cy - sprite.height // 2), sprite)
            canvas = Image.alpha_composite(canvas, layer)
        return canvas

    def frames(self):
        for index in range(self.count):
            yield self.render(index)


def find_ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise ExportError(
            "ffmpeg não encontrado. Instale o ffmpeg (ou o pacote imageio-ffmpeg), "
            "ou exporte com --formato frames, apng ou gif."
        ) from exc


def export_video(renderer: WebRenderer, output: Path, fmt: str) -> list[Path]:
    ffmpeg = find_ffmpeg()
    output.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "mp4":
        codec = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart"]
    else:
        codec = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30"]
    cmd = [
        ffmpeg, "-y",
        "-f", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{renderer.width}x{renderer.height}",
        "-r", f"{renderer.out_fps:g}",
        "-i", "-", "-an", *codec, str(output),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None and proc.stderr is not None
    try:
        for frame in renderer.frames():
            if fmt == "mp4":
                flat = Image.new("RGBA", frame.size, hex_to_rgba(renderer.options.flatten_color))
                frame = Image.alpha_composite(flat, frame)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace")
        code = proc.wait()
    except BrokenPipeError:
        stderr = proc.stderr.read().decode("utf-8", errors="replace")
        proc.wait()
        raise ExportError(f"ffmpeg falhou: {stderr[-800:]}")
    if code != 0:
        raise ExportError(f"ffmpeg falhou: {stderr[-800:]}")
    return [output]


def export_apng(renderer: WebRenderer, output: Path) -> list[Path]:
    output.parent.mkdir(parents=True, exist_ok=True)
    frames = list(renderer.frames())
    frames[0].save(
        output,
        save_all=True,
        append_images=frames[1:],
        duration=max(1, round(1000 / renderer.out_fps)),
        loop=0 if renderer.animation.loop else 1,
        disposal=0,
        blend=0,
    )
    return [output]


def export_gif(renderer: WebRenderer, output: Path) -> list[Path]:
    output.parent.mkdir(parents=True, exist_ok=True)
    paletted = []
    for frame in renderer.frames():
        rgba = frame.convert("RGBA")
        alpha = rgba.getchannel("A")
        image = rgba.convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        transparent = alpha.point(lambda v: 255 if v < 128 else 0)
        image.paste(255, transparent)
        image.info["transparency"] = 255
        paletted.append(image)
    options = {
        "save_all": True,
        "append_images": paletted[1:],
        "duration": max(1, round(1000 / renderer.out_fps)),
        "disposal": 2,
        "transparency": 255,
        "optimize": False,
    }
    if renderer.animation.loop:
        options["loop"] = 0
    paletted[0].save(output, **options)
    return [output]


def export_frame_sequence(renderer: WebRenderer, output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    files: list[Path] = []
    for index, frame in enumerate(renderer.frames()):
        path = output_dir / f"frame_{index + 1:04d}.png"
        frame.save(path)
        files.append(path)
    return files


def infer_format(output: Path) -> str:
    suffix = output.suffix.lower()
    mapping = {".mp4": "mp4", ".webm": "webm", ".apng": "apng", ".png": "apng", ".gif": "gif"}
    if suffix in mapping:
        return mapping[suffix]
    if not suffix:
        return "frames"
    raise SpriteForgeError(
        f"Extensão não reconhecida: {suffix}. Use --formato mp4, webm, apng, gif ou frames."
    )


def export_render(renderer: WebRenderer, output: Path, fmt: str) -> list[Path]:
    if fmt == "frames":
        return export_frame_sequence(renderer, output)
    if fmt in ("mp4", "webm"):
        return export_video(renderer, output, fmt)
    if fmt == "apng":
        return export_apng(renderer, output)
    if fmt == "gif":
        return export_gif(renderer, output)
    raise SpriteForgeError(f"Formato não suportado: {fmt}")
