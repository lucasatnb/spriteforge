"""Monta o personagem a partir das peças fatiadas e gera as animações.

Cria demo/personagem.json no formato do editor (INICIAR.html), com as
animações "Idle" (respiração) e "Caminhada" (ciclo de 8 quadros).

Uso: python demo/build_demo.py
"""

import json
import math
from pathlib import Path

from PIL import Image

DEMO = Path(__file__).parent
ASSETS = DEMO / "assets"
CX = 350  # centro horizontal do personagem no canvas 700x1000

# nome -> (x_centro, y_centro) na pose de repouso
POSE = {
    "cabeca": (CX, 150),
    "tronco": (CX, 358),
    "braco_sup_e": (CX - 118, 320),
    "braco_sup_d": (CX + 118, 320),
    "antebraco_e": (CX - 128, 428),
    "antebraco_d": (CX + 128, 428),
    "mao_e": (CX - 132, 538),
    "mao_d": (CX + 132, 538),
    "coxa_e": (CX - 45, 550),
    "coxa_d": (CX + 45, 550),
    "canela_e": (CX - 45, 713),
    "canela_d": (CX + 45, 713),
    "sapato_e": (CX - 45, 848),
    "sapato_d": (CX + 45, 848),
}

# ordem de desenho: braço/perna de trás, pernas, tronco, cabeça, braço da frente
ORDER = [
    "braco_sup_d", "antebraco_d", "mao_d",
    "coxa_d", "canela_d", "sapato_d",
    "coxa_e", "canela_e", "sapato_e",
    "tronco", "cabeca",
    "braco_sup_e", "antebraco_e", "mao_e",
]

assets = []
for name in ORDER:
    with Image.open(ASSETS / f"{name}.png") as im:
        w, h = im.size
    x, y = POSE[name]
    assets.append({
        "id": name, "name": name, "src": f"assets/{name}.png",
        "x": x, "y": y, "width": w, "height": h,
        "rotation": 0, "opacity": 1, "visible": True,
    })

FRAMES = 8


def idle_frame(f):
    phase = 2 * math.pi * f / FRAMES
    bob = math.sin(phase) * 4
    frame = {}
    for name in ORDER:
        x, y = POSE[name]
        rot = 0.0
        if name == "cabeca":
            y += bob * 1.2
            rot = math.sin(phase) * 2
        elif name == "tronco":
            y += bob
        elif name.startswith(("braco", "antebraco", "mao")):
            y += bob
            side = 1 if name.endswith("_e") else -1
            rot = side * math.sin(phase) * 3
        frame[name] = {"x": round(x, 2), "y": round(y, 2), "rotation": round(rot, 2), "opacity": 1}
    return frame


def walk_frame(f):
    phase = 2 * math.pi * f / FRAMES
    bob = math.cos(2 * phase) * 5
    frame = {}
    for name in ORDER:
        x, y = POSE[name]
        rot = 0.0
        side = 1 if name.endswith("_e") else -1
        leg_phase = phase if side == 1 else phase + math.pi
        swing = math.sin(leg_phase)
        lift = max(0.0, swing)

        if name.startswith("coxa"):
            rot = 25 * swing
            x += 18 * swing
        elif name.startswith("canela"):
            rot = 20 * math.sin(leg_phase - 0.6)
            x += 38 * swing
            y -= 12 * lift
        elif name.startswith("sapato"):
            rot = 10 * swing
            x += 50 * swing
            y -= 20 * lift
        elif name.startswith("braco_sup"):
            arm = -swing
            rot = 20 * arm
            x += 12 * arm
            y += bob
        elif name.startswith("antebraco"):
            arm = -swing
            rot = 12 * arm
            x += 20 * arm
            y += bob
        elif name.startswith("mao"):
            arm = -swing
            rot = 8 * arm
            x += 26 * arm
            y += bob
        elif name == "tronco":
            y += bob
        elif name == "cabeca":
            y += bob * 1.1
            rot = math.sin(phase) * 2

        frame[name] = {"x": round(x, 2), "y": round(y, 2), "rotation": round(rot, 2), "opacity": 1}
    return frame


project = {
    "characters": [{
        "id": "cartunesco",
        "name": "Personagem Cartunesco",
        "canvasWidth": 700,
        "canvasHeight": 1000,
        "background": {"mode": "solid", "color": "#101018", "showInExport": False},
        "assets": assets,
        "animations": [
            {
                "id": "idle", "name": "Idle", "fps": 8, "loop": True,
                "frames": [{"transforms": idle_frame(f)} for f in range(FRAMES)],
            },
            {
                "id": "caminhada", "name": "Caminhada", "fps": 8, "loop": True,
                "frames": [{"transforms": walk_frame(f)} for f in range(FRAMES)],
            },
        ],
    }],
}

out = DEMO / "personagem.json"
out.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Projeto salvo em {out} ({len(assets)} peças, {len(project['characters'][0]['animations'])} animações)")
