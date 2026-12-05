from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ProjectError


@dataclass(slots=True)
class Vec2:
    x: float = 0.0
    y: float = 0.0

    @classmethod
    def from_dict(cls, value: Any, default: Vec2 | None = None) -> Vec2:
        if value is None:
            return cls(default.x if default else 0.0, default.y if default else 0.0)
        if not isinstance(value, dict):
            raise ProjectError("Vetores devem ser objetos com as chaves x e y.")
        fallback = default or cls()
        try:
            return cls(float(value.get("x", fallback.x)), float(value.get("y", fallback.y)))
        except (TypeError, ValueError) as exc:
            raise ProjectError("Valores de vetor inválidos.") from exc

    def to_dict(self) -> dict[str, float]:
        return {"x": self.x, "y": self.y}


@dataclass(slots=True)
class Pose:
    position: Vec2 = field(default_factory=Vec2)
    scale: Vec2 = field(default_factory=lambda: Vec2(1.0, 1.0))
    rotation: float = 0.0
    opacity: float = 1.0

    @classmethod
    def from_dict(cls, value: Any, default: Pose | None = None) -> Pose:
        value = value or {}
        if not isinstance(value, dict):
            raise ProjectError("A pose deve ser um objeto JSON.")
        fallback = default or cls()
        try:
            return cls(
                position=Vec2.from_dict(value.get("position"), fallback.position),
                scale=Vec2.from_dict(value.get("scale"), fallback.scale),
                rotation=float(value.get("rotation", fallback.rotation)),
                opacity=float(value.get("opacity", fallback.opacity)),
            )
        except (TypeError, ValueError) as exc:
            raise ProjectError("Valores de pose inválidos.") from exc

    def to_dict(self) -> dict[str, Any]:
        return {
            "position": self.position.to_dict(),
            "scale": self.scale.to_dict(),
            "rotation": self.rotation,
            "opacity": self.opacity,
        }


@dataclass(slots=True)
class Keyframe:
    frame: int = 0
    position: Vec2 = field(default_factory=Vec2)
    scale: Vec2 = field(default_factory=lambda: Vec2(1.0, 1.0))
    rotation: float = 0.0
    opacity: float = 1.0
    easing: str = "linear"

    @classmethod
    def from_dict(cls, value: Any, base: Pose | None = None) -> Keyframe:
        if not isinstance(value, dict) or "frame" not in value:
            raise ProjectError("Cada keyframe precisa de um frame inteiro.")
        pose = Pose.from_dict(value, base)
        try:
            frame = int(value["frame"])
        except (TypeError, ValueError) as exc:
            raise ProjectError("O frame do keyframe deve ser inteiro.") from exc
        easing = str(value.get("easing", "linear"))
        if easing not in {"linear", "ease_in", "ease_out", "ease_in_out"}:
            raise ProjectError(f"Easing desconhecido: {easing}")
        return cls(
            frame=frame,
            position=pose.position,
            scale=pose.scale,
            rotation=pose.rotation,
            opacity=pose.opacity,
            easing=easing,
        )

    def to_pose(self) -> Pose:
        return Pose(
            position=Vec2(self.position.x, self.position.y),
            scale=Vec2(self.scale.x, self.scale.y),
            rotation=self.rotation,
            opacity=self.opacity,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "frame": self.frame,
            **Pose(
                position=self.position,
                scale=self.scale,
                rotation=self.rotation,
                opacity=self.opacity,
            ).to_dict(),
            "easing": self.easing,
        }


@dataclass(slots=True)
class Sway:
    enabled: bool = False
    amplitude: float = 4.0
    frequency: float = 1.0
    phase: float = 0.0
    vertical_phase: float = 0.0

    @classmethod
    def from_dict(cls, value: Any) -> Sway:
        value = value or {}
        if not isinstance(value, dict):
            raise ProjectError("A configuração sway deve ser um objeto JSON.")
        try:
            return cls(
                enabled=bool(value.get("enabled", False)),
                amplitude=float(value.get("amplitude", 4.0)),
                frequency=float(value.get("frequency", 1.0)),
                phase=float(value.get("phase", 0.0)),
                vertical_phase=float(value.get("vertical_phase", 0.0)),
            )
        except (TypeError, ValueError) as exc:
            raise ProjectError("Valores de sway inválidos.") from exc

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "amplitude": self.amplitude,
            "frequency": self.frequency,
            "phase": self.phase,
            "vertical_phase": self.vertical_phase,
        }


@dataclass(slots=True)
class Layer:
    id: str
    name: str
    path: str
    visible: bool = True
    z_index: int = 0
    preview_only: bool = False
    anchor: Vec2 = field(default_factory=lambda: Vec2(0.5, 0.5))
    position: Vec2 = field(default_factory=Vec2)
    scale: Vec2 = field(default_factory=lambda: Vec2(1.0, 1.0))
    rotation: float = 0.0
    opacity: float = 1.0
    sway: Sway = field(default_factory=Sway)
    keyframes: list[Keyframe] = field(default_factory=list)

    @classmethod
    def from_dict(cls, value: Any) -> Layer:
        if not isinstance(value, dict):
            raise ProjectError("Cada camada deve ser um objeto JSON.")
        try:
            layer_id = str(value["id"])
            name = str(value.get("name", layer_id))
            path = str(value["path"])
        except KeyError as exc:
            raise ProjectError("Camada sem id ou path.") from exc
        base = Pose.from_dict(value)
        try:
            return cls(
                id=layer_id,
                name=name,
                path=path,
                visible=bool(value.get("visible", True)),
                z_index=int(value.get("z_index", 0)),
                preview_only=bool(value.get("preview_only", False)),
                anchor=Vec2.from_dict(value.get("anchor"), Vec2(0.5, 0.5)),
                position=base.position,
                scale=base.scale,
                rotation=base.rotation,
                opacity=base.opacity,
                sway=Sway.from_dict(value.get("sway")),
                keyframes=[Keyframe.from_dict(item, base) for item in value.get("keyframes", [])],
            )
        except (TypeError, ValueError) as exc:
            raise ProjectError(f"Valores inválidos na camada {layer_id}.") from exc

    def base_pose(self) -> Pose:
        return Pose(
            position=Vec2(self.position.x, self.position.y),
            scale=Vec2(self.scale.x, self.scale.y),
            rotation=self.rotation,
            opacity=self.opacity,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "visible": self.visible,
            "z_index": self.z_index,
            "preview_only": self.preview_only,
            "anchor": self.anchor.to_dict(),
            **self.base_pose().to_dict(),
            "sway": self.sway.to_dict(),
            "keyframes": [keyframe.to_dict() for keyframe in sorted(self.keyframes, key=lambda k: k.frame)],
        }


@dataclass(slots=True)
class Background:
    mode: str = "checker"
    color: str = "#252a34"
    image: str | None = None
    include_in_export: bool = False
    checker_size: int = 16
    fit: str = "cover"

    @classmethod
    def from_dict(cls, value: Any) -> Background:
        value = value or {}
        if not isinstance(value, dict):
            raise ProjectError("A configuração background deve ser um objeto JSON.")
        mode = str(value.get("mode", "checker"))
        fit = str(value.get("fit", "cover"))
        if mode not in {"checker", "solid", "image"}:
            raise ProjectError(f"Modo de fundo desconhecido: {mode}")
        if fit not in {"cover", "contain", "stretch"}:
            raise ProjectError(f"Ajuste de fundo desconhecido: {fit}")
        try:
            return cls(
                mode=mode,
                color=str(value.get("color", "#252a34")),
                image=value.get("image"),
                include_in_export=bool(value.get("include_in_export", False)),
                checker_size=int(value.get("checker_size", 16)),
                fit=fit,
            )
        except (TypeError, ValueError) as exc:
            raise ProjectError("Valores de background inválidos.") from exc

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "color": self.color,
            "image": self.image,
            "include_in_export": self.include_in_export,
            "checker_size": self.checker_size,
            "fit": self.fit,
        }


@dataclass(slots=True)
class ExportSettings:
    format: str = "sheet"
    output_dir: str = "dist"
    name: str = "sprite"
    padding: int = 2
    max_atlas_width: int = 2048
    max_atlas_height: int = 2048
    columns: int = 0

    @classmethod
    def from_dict(cls, value: Any) -> ExportSettings:
        value = value or {}
        if not isinstance(value, dict):
            raise ProjectError("A configuração export deve ser um objeto JSON.")
        aliases = {"sprite_sheet": "sheet", "png_sequence": "frames"}
        format_name = aliases.get(str(value.get("format", "sheet")), str(value.get("format", "sheet")))
        if format_name not in {"sheet", "gif", "frames"}:
            raise ProjectError(f"Formato de exportação desconhecido: {format_name}")
        try:
            return cls(
                format=format_name,
                output_dir=str(value.get("output_dir", "dist")),
                name=str(value.get("name", "sprite")),
                padding=int(value.get("padding", 2)),
                max_atlas_width=int(value.get("max_atlas_width", 2048)),
                max_atlas_height=int(value.get("max_atlas_height", 2048)),
                columns=int(value.get("columns", 0)),
            )
        except (TypeError, ValueError) as exc:
            raise ProjectError("Valores de exportação inválidos.") from exc

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": self.format,
            "output_dir": self.output_dir,
            "name": self.name,
            "padding": self.padding,
            "max_atlas_width": self.max_atlas_width,
            "max_atlas_height": self.max_atlas_height,
            "columns": self.columns,
        }


@dataclass(slots=True)
class Project:
    name: str = "Novo projeto"
    canvas_width: int = 320
    canvas_height: int = 240
    fps: int = 12
    frame_count: int = 12
    loop: bool = True
    layers: list[Layer] = field(default_factory=list)
    background: Background = field(default_factory=Background)
    export: ExportSettings = field(default_factory=ExportSettings)
    version: int = 1
    base_dir: Path = field(default_factory=Path.cwd, repr=False, compare=False)

    @classmethod
    def default(cls) -> Project:
        return cls()

    @classmethod
    def from_dict(cls, value: Any) -> Project:
        if not isinstance(value, dict):
            raise ProjectError("O arquivo .sforge deve conter um objeto JSON.")
        version = int(value.get("version", 1))
        if version != 1:
            raise ProjectError(f"Versão de projeto não suportada: {version}")
        canvas = value.get("canvas", {})
        if not isinstance(canvas, dict):
            raise ProjectError("canvas deve ser um objeto JSON.")
        try:
            project = cls(
                name=str(value.get("name", "Novo projeto")),
                canvas_width=int(canvas.get("width", 320)),
                canvas_height=int(canvas.get("height", 240)),
                fps=int(value.get("fps", 12)),
                frame_count=int(value.get("frame_count", 12)),
                loop=bool(value.get("loop", True)),
                layers=[Layer.from_dict(item) for item in value.get("layers", [])],
                background=Background.from_dict(value.get("background")),
                export=ExportSettings.from_dict(value.get("export")),
                version=version,
            )
        except (TypeError, ValueError) as exc:
            raise ProjectError("Configuração principal inválida.") from exc
        project.validate()
        return project

    def validate(self) -> None:
        if self.canvas_width < 1 or self.canvas_height < 1:
            raise ProjectError("O canvas precisa ter largura e altura positivas.")
        if not 1 <= self.fps <= 240:
            raise ProjectError("FPS deve estar entre 1 e 240.")
        if self.frame_count < 1:
            raise ProjectError("frame_count deve ser pelo menos 1.")
        if self.background.checker_size < 1:
            raise ProjectError("checker_size deve ser positivo.")
        if self.export.padding < 0:
            raise ProjectError("padding não pode ser negativo.")
        if self.export.max_atlas_width < 1 or self.export.max_atlas_height < 1:
            raise ProjectError("As dimensões máximas do atlas devem ser positivas.")
        if self.export.columns < 0:
            raise ProjectError("columns não pode ser negativo.")
        if self.export.format not in {"sheet", "gif", "frames"}:
            raise ProjectError(f"Formato de exportação desconhecido: {self.export.format}")
        if not self.export.name.strip() or not self.export.output_dir.strip():
            raise ProjectError("Nome e pasta de saída não podem ser vazios.")
        ids = [layer.id for layer in self.layers]
        if len(ids) != len(set(ids)):
            raise ProjectError("Os ids das camadas precisam ser únicos.")
        for layer in self.layers:
            if not layer.path:
                raise ProjectError(f"A camada {layer.id} não possui imagem.")
            if not 0 <= layer.anchor.x <= 1 or not 0 <= layer.anchor.y <= 1:
                raise ProjectError(f"O anchor da camada {layer.id} deve estar entre 0 e 1.")
            if not 0 <= layer.opacity <= 1:
                raise ProjectError(f"A opacidade da camada {layer.id} deve estar entre 0 e 1.")
            if layer.scale.x == 0 or layer.scale.y == 0:
                raise ProjectError(f"A escala da camada {layer.id} não pode ser zero.")
            if layer.sway.amplitude < 0 or layer.sway.frequency < 0:
                raise ProjectError(f"Amplitude e frequência de sway da camada {layer.id} não podem ser negativas.")
            for keyframe in layer.keyframes:
                if keyframe.frame < 0:
                    raise ProjectError("Keyframes não podem usar frames negativos.")
                if not 0 <= keyframe.opacity <= 1:
                    raise ProjectError("A opacidade dos keyframes deve estar entre 0 e 1.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "name": self.name,
            "canvas": {"width": self.canvas_width, "height": self.canvas_height},
            "fps": self.fps,
            "frame_count": self.frame_count,
            "loop": self.loop,
            "background": self.background.to_dict(),
            "layers": [layer.to_dict() for layer in self.layers],
            "export": self.export.to_dict(),
        }
