from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from spriteforge.core.animation import apply_preset
from spriteforge.core.models import Background, ExportSettings, Layer, Project, Vec2
from spriteforge.core.project import save_project


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"


def make_hero() -> Image.Image:
    image = Image.new("RGBA", (32, 40), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((8, 1, 24, 17), fill="#f2b38b", outline="#30253a", width=2)
    draw.rectangle((10, 7, 22, 12), fill="#49345f")
    draw.rectangle((12, 9, 14, 10), fill="#ffffff")
    draw.rectangle((18, 9, 20, 10), fill="#ffffff")
    draw.rounded_rectangle((5, 15, 27, 32), radius=4, fill="#3d83c5", outline="#202b49", width=2)
    draw.rectangle((8, 30, 14, 38), fill="#293452")
    draw.rectangle((18, 30, 24, 38), fill="#293452")
    draw.rectangle((2, 18, 7, 27), fill="#f2b38b", outline="#30253a", width=1)
    draw.rectangle((25, 18, 30, 27), fill="#f2b38b", outline="#30253a", width=1)
    draw.line((12, 20, 20, 20), fill="#9fd9ff", width=2)
    return image


def make_cape() -> Image.Image:
    image = Image.new("RGBA", (28, 34), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.polygon([(13, 1), (23, 5), (27, 29), (17, 25), (10, 32), (3, 27), (7, 5)], fill="#a94d76", outline="#422746")
    draw.line((9, 7, 20, 24), fill="#e27b9b", width=2)
    return image


def make_shadow() -> Image.Image:
    image = Image.new("RGBA", (42, 12), (0, 0, 0, 0))
    ImageDraw.Draw(image).ellipse((1, 1, 40, 10), fill=(10, 14, 25, 130))
    return image


def make_background() -> Image.Image:
    image = Image.new("RGBA", (96, 96), "#182b46")
    draw = ImageDraw.Draw(image)
    for y in range(96):
        color = (24 + y // 5, 43 + y // 4, 70 + y // 3, 255)
        draw.line((0, y, 95, y), fill=color)
    draw.ellipse((61, 10, 78, 27), fill="#f7d98a")
    draw.polygon([(0, 67), (18, 48), (35, 67), (54, 43), (78, 67), (96, 51), (96, 96), (0, 96)], fill="#1d3c4a")
    draw.rectangle((0, 76, 95, 95), fill="#162d35")
    for x in range(4, 96, 13):
        draw.line((x, 76, x + 4, 68), fill="#2c5b56", width=2)
    return image


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    for filename, image in {
        "hero.png": make_hero(),
        "cape.png": make_cape(),
        "shadow.png": make_shadow(),
        "background.png": make_background(),
    }.items():
        image.save(ASSETS / filename)
    project = Project(
        name="Herói — idle e flutuação",
        canvas_width=96,
        canvas_height=96,
        fps=12,
        frame_count=12,
        loop=True,
        background=Background(mode="image", image="assets/background.png", include_in_export=False),
        export=ExportSettings(format="sheet", output_dir="dist", name="hero", padding=2, max_atlas_width=512, max_atlas_height=512, columns=4),
        base_dir=ROOT,
    )
    cape = Layer(id="cape", name="Capa", path="assets/cape.png", z_index=0, position=Vec2(43, 52), anchor=Vec2(0.5, 0.15))
    hero = Layer(id="hero", name="Herói", path="assets/hero.png", z_index=1, position=Vec2(48, 53), anchor=Vec2(0.5, 0.5))
    shadow = Layer(id="shadow", name="Sombra (preview)", path="assets/shadow.png", z_index=-1, preview_only=True, position=Vec2(48, 78), opacity=0.8)
    apply_preset(cape, "sway", project.frame_count)
    apply_preset(hero, "float", project.frame_count)
    project.layers = [shadow, cape, hero]
    save_project(project, ROOT / "hero.sforge")
    print(f"Exemplo criado em {ROOT / 'hero.sforge'}")


if __name__ == "__main__":
    main()
