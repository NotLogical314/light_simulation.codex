from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar
import math
import uuid

from .editable import EditableField
from .geometry import AABB, RGBColor, SurfaceSample, Vec3, clamp, smoothstep, temperature_to_rgb


def _new_light_id() -> str:
    return f"light-{uuid.uuid4().hex[:8]}"


@dataclass
class BaseLight:
    type_id: ClassVar[str] = "base_light"
    display_name: ClassVar[str] = "Light"

    entity_id: str = field(default_factory=_new_light_id)
    name: str = "Light"
    position: Vec3 = field(default_factory=lambda: Vec3(0.0, 0.0, 3.0))
    yaw: float = 120.0
    pitch: float = -35.0
    tint: RGBColor = field(default_factory=RGBColor.white)
    intensity: float = 1.8
    range: float = 10.0
    falloff: float = 2.0
    softness: float = 0.15
    bounce_influence: float = 0.4
    temperature: int = 5600
    enabled: bool = True
    preset: str = "custom"

    def editable_fields(self) -> list[EditableField]:
        return [
            EditableField("position.x", "X", 0.25, -20.0, 20.0),
            EditableField("position.y", "Y", 0.25, -20.0, 20.0),
            EditableField("position.z", "Z", 0.25, 0.25, 20.0),
            EditableField("yaw", "Yaw", 15.0, -180.0, 180.0, 0),
            EditableField("pitch", "Pitch", 5.0, -89.0, 20.0, 0),
            EditableField("intensity", "Power", 0.1, 0.0, 8.0),
            EditableField("range", "Range", 0.5, 1.0, 30.0),
            EditableField("falloff", "Falloff", 0.1, 0.5, 6.0),
            EditableField("softness", "Soft", 0.05, 0.0, 1.0),
            EditableField("bounce_influence", "Bounce", 0.05, 0.0, 2.0),
            EditableField("temperature", "Temp", 100.0, 1000.0, 12000.0, 0),
            EditableField("tint.r", "Red", 0.05, 0.0, 1.0),
            EditableField("tint.g", "Green", 0.05, 0.0, 1.0),
            EditableField("tint.b", "Blue", 0.05, 0.0, 1.0),
        ]

    def effective_color(self) -> RGBColor:
        return temperature_to_rgb(self.temperature) * self.tint

    def forward_vector(self) -> Vec3:
        yaw_radians = math.radians(self.yaw)
        pitch_radians = math.radians(self.pitch)
        horizontal = math.cos(pitch_radians)
        return Vec3(
            math.cos(yaw_radians) * horizontal,
            math.sin(yaw_radians) * horizontal,
            math.sin(pitch_radians),
        ).normalized()

    def emitter_points(self) -> list[Vec3]:
        return [self.position.copy()]

    def base_attenuation(self, distance: float) -> float:
        if distance >= self.range:
            return 0.0
        distance_ratio = clamp(distance / max(self.range, 1e-5), 0.0, 1.0)
        return (1.0 - distance_ratio) ** self.falloff

    def direction_attenuation(self, _to_sample: Vec3) -> float:
        return 1.0

    def shadow_modifier(self, occluded: bool) -> float:
        if not occluded:
            return 1.0
        return clamp(self.softness * 0.25, 0.0, 0.35)

    def compute_contribution(self, sample: SurfaceSample, occluded: bool = False) -> RGBColor:
        if not self.enabled:
            return RGBColor.black()
        total = RGBColor.black()
        points = self.emitter_points()
        for emitter in points:
            sample_vector = sample.position - emitter
            distance = max(sample_vector.length(), 1e-5)
            attenuation = self.base_attenuation(distance)
            if attenuation <= 0.0:
                continue
            light_dir = (emitter - sample.position).normalized()
            normal_term = max(sample.normal.normalized().dot(light_dir), 0.0)
            if normal_term <= 0.0:
                continue
            direction_term = self.direction_attenuation(sample_vector.normalized())
            if direction_term <= 0.0:
                continue
            shadow_term = self.shadow_modifier(occluded)
            light_color = self.effective_color() * (self.intensity * attenuation * normal_term * direction_term * shadow_term)
            total += light_color
        divisor = float(len(points)) if points else 1.0
        return total * (1.0 / divisor)

    def serialize(self) -> dict:
        return {
            "id": self.entity_id,
            "type": self.type_id,
            "name": self.name,
            "position": self.position.to_dict(),
            "yaw": self.yaw,
            "pitch": self.pitch,
            "tint": self.tint.to_dict(),
            "intensity": self.intensity,
            "range": self.range,
            "falloff": self.falloff,
            "softness": self.softness,
            "bounce_influence": self.bounce_influence,
            "temperature": self.temperature,
            "enabled": self.enabled,
            "preset": self.preset,
        }

    @classmethod
    def _common_kwargs(cls, data: dict) -> dict:
        return {
            "entity_id": data.get("id", _new_light_id()),
            "name": data.get("name", cls.display_name),
            "position": Vec3.from_dict(data.get("position")),
            "yaw": float(data.get("yaw", 120.0)),
            "pitch": float(data.get("pitch", -35.0)),
            "tint": RGBColor.from_dict(data.get("tint"), RGBColor.white()),
            "intensity": float(data.get("intensity", 1.8)),
            "range": float(data.get("range", 10.0)),
            "falloff": float(data.get("falloff", 2.0)),
            "softness": float(data.get("softness", 0.15)),
            "bounce_influence": float(data.get("bounce_influence", 0.4)),
            "temperature": int(data.get("temperature", 5600)),
            "enabled": bool(data.get("enabled", True)),
            "preset": data.get("preset", "custom"),
        }

    @classmethod
    def deserialize(cls, data: dict) -> "BaseLight":
        return cls(**cls._common_kwargs(data))


@dataclass
class PointLight(BaseLight):
    type_id: ClassVar[str] = "point_light"
    display_name: ClassVar[str] = "Point Light"
    name: str = "Point Light"


@dataclass
class SpotLight(BaseLight):
    type_id: ClassVar[str] = "spot_light"
    display_name: ClassVar[str] = "Spot Light"

    inner_angle: float = 18.0
    outer_angle: float = 36.0
    name: str = "Spot Light"

    def editable_fields(self) -> list[EditableField]:
        return super().editable_fields() + [
            EditableField("inner_angle", "Inner", 2.0, 4.0, 80.0, 0),
            EditableField("outer_angle", "Outer", 2.0, 6.0, 89.0, 0),
        ]

    def direction_attenuation(self, to_sample: Vec3) -> float:
        forward = self.forward_vector()
        sample_dir = to_sample.normalized()
        cosine = forward.dot(sample_dir)
        inner = math.cos(math.radians(self.inner_angle))
        outer = math.cos(math.radians(self.outer_angle))
        if cosine <= outer:
            return 0.0
        if cosine >= inner:
            return 1.0
        return smoothstep(outer, inner, cosine)

    def serialize(self) -> dict:
        data = super().serialize()
        data.update({"inner_angle": self.inner_angle, "outer_angle": self.outer_angle})
        return data

    @classmethod
    def deserialize(cls, data: dict) -> "SpotLight":
        kwargs = cls._common_kwargs(data)
        kwargs.update({"inner_angle": float(data.get("inner_angle", 18.0)), "outer_angle": float(data.get("outer_angle", 36.0))})
        return cls(**kwargs)


@dataclass
class AreaLight(BaseLight):
    type_id: ClassVar[str] = "area_light"
    display_name: ClassVar[str] = "Area Light"

    width: float = 2.5
    height: float = 1.5
    name: str = "Area Light"

    def editable_fields(self) -> list[EditableField]:
        return super().editable_fields() + [
            EditableField("width", "Width", 0.25, 0.5, 10.0),
            EditableField("height", "Height", 0.25, 0.5, 10.0),
        ]

    def emitter_points(self) -> list[Vec3]:
        half_width = self.width * 0.5
        half_height = self.height * 0.5
        offsets = [Vec3(0.0, 0.0, 0.0), Vec3(half_width, 0.0, 0.0), Vec3(-half_width, 0.0, 0.0), Vec3(0.0, half_height, 0.0)]
        points: list[Vec3] = []
        for offset in offsets:
            rotated = Vec3(*rotate_area_offset(offset.x, offset.y, self.yaw), offset.z)
            points.append(self.position + rotated)
        return points

    def serialize(self) -> dict:
        data = super().serialize()
        data.update({"width": self.width, "height": self.height})
        return data

    @classmethod
    def deserialize(cls, data: dict) -> "AreaLight":
        kwargs = cls._common_kwargs(data)
        kwargs.update({"width": float(data.get("width", 2.5)), "height": float(data.get("height", 1.5))})
        return cls(**kwargs)


def rotate_area_offset(x_value: float, y_value: float, yaw: float) -> tuple[float, float]:
    radians = math.radians(yaw)
    cosine = math.cos(radians)
    sine = math.sin(radians)
    return x_value * cosine - y_value * sine, x_value * sine + y_value * cosine


PRESET_LIBRARY: dict[str, dict[str, float | int | str]] = {
    "key": {
        "light_type": "spot_light",
        "intensity": 2.4,
        "range": 12.0,
        "falloff": 1.9,
        "softness": 0.18,
        "bounce_influence": 0.55,
        "temperature": 5600,
        "pitch": -38.0,
        "inner_angle": 18.0,
        "outer_angle": 34.0,
    },
    "fill": {
        "light_type": "area_light",
        "intensity": 1.2,
        "range": 11.0,
        "falloff": 1.4,
        "softness": 0.35,
        "bounce_influence": 0.85,
        "temperature": 4800,
        "pitch": -25.0,
        "width": 3.5,
        "height": 2.2,
    },
    "accent": {
        "light_type": "spot_light",
        "intensity": 1.6,
        "range": 10.0,
        "falloff": 2.2,
        "softness": 0.1,
        "bounce_influence": 0.25,
        "temperature": 6200,
        "pitch": -28.0,
        "inner_angle": 12.0,
        "outer_angle": 24.0,
    },
    "back": {
        "light_type": "spot_light",
        "intensity": 1.4,
        "range": 12.0,
        "falloff": 2.1,
        "softness": 0.2,
        "bounce_influence": 0.2,
        "temperature": 6400,
        "pitch": -45.0,
        "inner_angle": 16.0,
        "outer_angle": 30.0,
    },
    "practical": {
        "light_type": "point_light",
        "intensity": 1.0,
        "range": 8.0,
        "falloff": 1.7,
        "softness": 0.4,
        "bounce_influence": 1.0,
        "temperature": 2900,
        "pitch": -10.0,
    },
}


def apply_preset(light: BaseLight, preset_name: str) -> BaseLight:
    preset = PRESET_LIBRARY[preset_name]
    light.preset = preset_name
    light.name = f"{preset_name.title()} {light.display_name}"
    for key, value in preset.items():
        if key == "light_type":
            continue
        setattr(light, key, value)
    if preset_name == "fill":
        light.tint = RGBColor(0.92, 0.98, 1.0)
    elif preset_name == "practical":
        light.tint = RGBColor(1.0, 0.95, 0.85)
    else:
        light.tint = RGBColor.white()
    return light


def create_preset_light(preset_name: str, position: Vec3 | None = None) -> BaseLight:
    if preset_name not in PRESET_LIBRARY:
        raise KeyError(preset_name)
    light_type = PRESET_LIBRARY[preset_name]["light_type"]
    if light_type == "spot_light":
        light: BaseLight = SpotLight()
    elif light_type == "area_light":
        light = AreaLight()
    else:
        light = PointLight()
    if position is not None:
        light.position = position.copy()
    return apply_preset(light, preset_name)
