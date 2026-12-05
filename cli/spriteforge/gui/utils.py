from __future__ import annotations

from PIL import Image
from PySide6.QtGui import QImage, QPixmap


def pil_to_qimage(image: Image.Image) -> QImage:
    rgba = image.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    return QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888).copy()


def pil_to_pixmap(image: Image.Image) -> QPixmap:
    return QPixmap.fromImage(pil_to_qimage(image))


def thumbnail(image: Image.Image, size: tuple[int, int] = (104, 76)) -> Image.Image:
    preview = image.convert("RGBA").copy()
    preview.thumbnail(size, Image.Resampling.LANCZOS)
    result = Image.new("RGBA", size, (25, 30, 39, 255))
    result.alpha_composite(preview, ((size[0] - preview.width) // 2, (size[1] - preview.height) // 2))
    return result
