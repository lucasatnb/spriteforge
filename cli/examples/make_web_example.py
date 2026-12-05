"""Gera um projeto de exemplo no formato do editor web + um cenário grande.

Uso: python examples/make_web_example.py [pasta_de_saida]
Depois: python -m spriteforge render <pasta>/hero.json --fundo <pasta>/cenario-grande.png \
    --fundo-vx -48 --fundo-loop --ignorar-assets Cenário --segundos 2 --escala 4 -o video.mp4
"""

import base64
import json
import sys
from pathlib import Path

from PIL import Image

ASSETS = Path(__file__).parent / "assets"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "dist-web"
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "assets").mkdir(exist_ok=True)


def to_data_url(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def tr(x, y):
    return {"x": x, "y": y, "scaleX": 1, "scaleY": 1, "rotation": 0, "opacity": 1, "visible": True, "flipX": False}


bg = Image.open(ASSETS / "background.png").convert("RGBA")
big = Image.new("RGBA", (bg.width * 4, bg.height))
for i in range(4):
    big.paste(bg, (i * bg.width, 0))
big.save(OUT / "cenario-grande.png")
bg.save(OUT / "assets" / "background.png")

assets = [
    {"id": "bg", "name": "Cenário", "src": "/assets/background.png", "width": 96, "height": 96},
    {"id": "shadow", "name": "Sombra", "src": to_data_url(ASSETS / "shadow.png"), "width": 42, "height": 12},
    {"id": "cape", "name": "Capa", "src": to_data_url(ASSETS / "cape.png"), "width": 28, "height": 34},
    {"id": "hero", "name": "Herói", "src": to_data_url(ASSETS / "hero.png"), "width": 32, "height": 40},
]

frames = []
for i, dy in enumerate([0, -2]):
    frames.append({
        "id": f"f{i}",
        "transforms": {
            "bg": tr(48, 48),
            "shadow": tr(48, 74),
            "cape": tr(44, 52 + dy),
            "hero": tr(48, 52 + dy),
        },
    })

project = {
    "version": 1,
    "characters": [{
        "id": "char1", "name": "Herói", "canvasWidth": 96, "canvasHeight": 96,
        "background": {"mode": "checker", "color": "#1c1c1c", "imageSrc": None, "showInExport": False},
        "assets": assets,
        "animations": [{"id": "an1", "name": "Idle", "fps": 8, "loop": True, "frames": frames}],
    }],
}
(OUT / "hero.json").write_text(json.dumps(project), encoding="utf-8")
print(f"Exemplo gerado em {OUT}")
