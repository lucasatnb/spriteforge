from __future__ import annotations

import math
from collections.abc import Callable

from .models import Keyframe, Layer, Pose, Vec2


EASINGS: dict[str, Callable[[float], float]] = {
    "linear": lambda t: t,
    "ease_in": lambda t: t * t,
    "ease_out": lambda t: 1 - (1 - t) * (1 - t),
    "ease_in_out": lambda t: 3 * t * t - 2 * t * t * t,
}


def _lerp(start: float, end: float, amount: float) -> float:
    return start + (end - start) * amount


def interpolate_pose(layer: Layer, frame: int) -> Pose:
    if not layer.keyframes:
        return layer.base_pose()
    keyframes = sorted(layer.keyframes, key=lambda item: item.frame)
    if frame <= keyframes[0].frame:
        return keyframes[0].to_pose()
    if frame >= keyframes[-1].frame:
        return keyframes[-1].to_pose()
    start = keyframes[0]
    end = keyframes[-1]
    for index in range(len(keyframes) - 1):
        if keyframes[index].frame <= frame <= keyframes[index + 1].frame:
            start, end = keyframes[index], keyframes[index + 1]
            break
    span = end.frame - start.frame
    amount = 0.0 if span == 0 else (frame - start.frame) / span
    amount = EASINGS.get(start.easing, EASINGS["linear"])(amount)
    return Pose(
        position=Vec2(
            _lerp(start.position.x, end.position.x, amount),
            _lerp(start.position.y, end.position.y, amount),
        ),
        scale=Vec2(
            _lerp(start.scale.x, end.scale.x, amount),
            _lerp(start.scale.y, end.scale.y, amount),
        ),
        rotation=_lerp(start.rotation, end.rotation, amount),
        opacity=max(0.0, min(1.0, _lerp(start.opacity, end.opacity, amount))),
    )


def keyframe_from_pose(frame: int, pose: Pose, easing: str = "linear") -> Keyframe:
    return Keyframe(
        frame=frame,
        position=Vec2(pose.position.x, pose.position.y),
        scale=Vec2(pose.scale.x, pose.scale.y),
        rotation=pose.rotation,
        opacity=pose.opacity,
        easing=easing,
    )


def add_or_update_keyframe(layer: Layer, frame: int, pose: Pose, easing: str = "linear") -> None:
    keyframe = keyframe_from_pose(frame, pose, easing)
    for index, existing in enumerate(layer.keyframes):
        if existing.frame == frame:
            layer.keyframes[index] = keyframe
            break
    else:
        layer.keyframes.append(keyframe)
    layer.keyframes.sort(key=lambda item: item.frame)


def apply_preset(layer: Layer, preset: str, frame_count: int) -> None:
    if frame_count < 1:
        raise ValueError("frame_count deve ser positivo.")
    base = layer.base_pose()
    sample_frames = sorted({0, frame_count // 4, frame_count // 2, (3 * frame_count) // 4, frame_count - 1})
    generated: list[Keyframe] = []
    for frame in sample_frames:
        progress = 0.0 if frame_count == 1 else frame / (frame_count - 1)
        wave = math.sin(progress * math.tau)
        pose = layer.base_pose()
        if preset == "breathe":
            pose.scale = Vec2(base.scale.x * (1 - 0.06 * wave), base.scale.y * (1 + 0.06 * wave))
            pose.position = Vec2(base.position.x, base.position.y - 1.5 * wave)
        elif preset == "float":
            pose.position = Vec2(base.position.x, base.position.y - 10 * wave)
            pose.rotation = base.rotation + 2.5 * wave
        elif preset == "jump":
            height = 32 * 4 * progress * (1 - progress)
            stretch = 0.12 * math.sin(progress * math.tau)
            pose.position = Vec2(base.position.x, base.position.y - height)
            pose.scale = Vec2(base.scale.x * (1 - stretch), base.scale.y * (1 + stretch))
        elif preset == "rotate":
            pose.rotation = base.rotation + 12 * wave
        elif preset == "pulse":
            pulse = 0.08 * wave
            pose.scale = Vec2(base.scale.x * (1 + pulse), base.scale.y * (1 + pulse))
        elif preset == "sway":
            pose.rotation = base.rotation + 8 * wave
            layer.sway.enabled = True
        else:
            raise ValueError(f"Preset desconhecido: {preset}")
        generated.append(keyframe_from_pose(frame, pose, "ease_in_out"))
    layer.keyframes = generated
