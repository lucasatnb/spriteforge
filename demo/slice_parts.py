"""Fatia a folha de peças do personagem em PNGs individuais com transparência.

Detecta as peças por componentes conectados e remove apenas o branco EXTERNO
(assim o branco dos olhos e das solas dos tênis é preservado).

Uso: python demo/slice_parts.py
"""

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

SRC = Path(__file__).parent / "assets-src" / "parts.png"
OUT = Path(__file__).parent / "assets"
OUT.mkdir(exist_ok=True)
SCALE = 0.5

img = Image.open(SRC).convert("RGBA")
arr = np.asarray(img)
print(f"Folha: {img.width}x{img.height}")

mask = arr[:, :, 3] > 128
mask = ndimage.binary_closing(mask, iterations=2)
labels, count = ndimage.label(mask)
print(f"Componentes brutos: {count}")

pieces = []
for index, slices in enumerate(ndimage.find_objects(labels), start=1):
    if slices is None:
        continue
    ys, xs = slices
    area = int((labels[slices] == index).sum())
    if area < 3000:
        continue
    cy = (ys.start + ys.stop) / 2
    cx = (xs.start + xs.stop) / 2
    pieces.append({"index": index, "bbox": (xs.start, ys.start, xs.stop, ys.stop), "cx": cx, "cy": cy, "area": area})

print(f"Peças detectadas: {len(pieces)}")
for p in pieces:
    print(f"  #{p['index']} bbox={p['bbox']} centro=({p['cx']:.0f},{p['cy']:.0f}) area={p['area']}")


def classify(p):
    cx, cy = p["cx"], p["cy"]
    if cx < 520 and cy < 470:
        return "cabeca"
    if cx < 560 and cy >= 470:
        return "tronco"
    if cx < 960:
        if cy < 380:
            return "braco_sup"
        if cy < 690:
            return "antebraco"
        return "mao"
    if cy < 400:
        return "coxa"
    if cy < 790:
        return "canela"
    return "sapato"


groups = {}
for p in pieces:
    groups.setdefault(classify(p), []).append(p)

named = []
for base, group in groups.items():
    group.sort(key=lambda p: p["cx"])
    if base in ("cabeca", "tronco"):
        named.append((base, group[0]))
    else:
        assert len(group) == 2, f"{base}: esperava 2 peças, veio {len(group)}"
        named.append((f"{base}_e", group[0]))
        named.append((f"{base}_d", group[1]))

rgba = np.asarray(Image.open(SRC).convert("RGBA"))
thumbs = []
for name, p in named:
    x0, y0, x1, y1 = p["bbox"]
    pad = 6
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(img.width, x1 + pad), min(img.height, y1 + pad)
    crop = rgba[y0:y1, x0:x1].copy()
    crop[crop[:, :, 3] < 10] = (0, 0, 0, 0)

    piece = Image.fromarray(crop)
    piece = piece.resize((round(piece.width * SCALE), round(piece.height * SCALE)), Image.Resampling.LANCZOS)
    piece.save(OUT / f"{name}.png")
    print(f"  {name}.png -> {piece.width}x{piece.height}")
    thumbs.append((name, piece))

cols = 5
cell_w = max(t.width for _, t in thumbs) + 20
cell_h = max(t.height for _, t in thumbs) + 20
rows = (len(thumbs) + cols - 1) // cols
sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (60, 60, 70, 255))
for i, (name, piece) in enumerate(thumbs):
    x = (i % cols) * cell_w + (cell_w - piece.width) // 2
    y = (i // cols) * cell_h + (cell_h - piece.height) // 2
    sheet.paste(piece, (x, y), piece)
sheet.save("/tmp/slices_contact.png")
print("Contact sheet: /tmp/slices_contact.png")
