from __future__ import annotations

from dataclasses import dataclass, field
import time

from .geometry import BounceEmitter, Occluder, RGBColor, SurfaceSample, Vec3, clamp, segment_intersects_aabb
from .lights import BaseLight
from .scene import Scene


@dataclass
class LightingEngine:
    ambient_strength: float = 0.22
    bounce_scale: float = 0.65
    recompute_interval: float = 0.12
    bounce_emitters: list[BounceEmitter] = field(default_factory=list)
    _scene_revision: int = -1
    _last_compute: float = 0.0

    def ensure_bounce(self, scene: Scene) -> None:
        if scene.lighting_revision == self._scene_revision:
            return
        now = time.monotonic()
        if now - self._last_compute < self.recompute_interval and self.bounce_emitters:
            return
        self.bounce_emitters = self.compute_bounce_emitters(scene)
        self._scene_revision = scene.lighting_revision
        self._last_compute = now

    def occluded(self, start: Vec3, end: Vec3, occluders: list[Occluder], ignore_owner_id: str | None = None) -> bool:
        for occluder in occluders:
            if occluder.owner_id == ignore_owner_id:
                continue
            if segment_intersects_aabb(start, end, occluder.bounds):
                return True
        return False

    def direct_color(self, sample: SurfaceSample, lights: list[BaseLight], occluders: list[Occluder]) -> RGBColor:
        total = RGBColor.black()
        for light in lights:
            blocked = self.occluded(light.position, sample.position, occluders, sample.owner_id)
            total += light.compute_contribution(sample, blocked)
        return total

    def bounce_color(self, sample: SurfaceSample, occluders: list[Occluder]) -> RGBColor:
        total = RGBColor.black()
        for emitter in self.bounce_emitters:
            if emitter.source_id == sample.owner_id:
                continue
            light_sample = sample.position - emitter.position
            distance = max(light_sample.length(), 1e-5)
            if distance >= emitter.radius:
                continue
            if self.occluded(emitter.position, sample.position, occluders, sample.owner_id):
                continue
            attenuation = max(0.0, 1.0 - distance / emitter.radius) ** 1.65
            direction = (emitter.position - sample.position).normalized()
            normal_term = max(sample.normal.normalized().dot(direction), 0.0)
            if normal_term <= 0.0:
                continue
            total += emitter.color * (emitter.intensity * attenuation * normal_term * self.bounce_scale)
        return total

    def shade_sample(self, scene: Scene, sample: SurfaceSample) -> RGBColor:
        self.ensure_bounce(scene)
        occluders = scene.occluders()
        ambient = scene.ambient * (scene.ambient_strength + self.ambient_strength * sample.bounce)
        direct = self.direct_color(sample, scene.lights, occluders)
        bounce = self.bounce_color(sample, occluders)
        return (ambient + direct + bounce).clamped(0.0, 2.0)

    def compute_bounce_emitters(self, scene: Scene) -> list[BounceEmitter]:
        occluders = scene.occluders()
        emitters: list[BounceEmitter] = []
        for sample in scene.surface_samples():
            direct = self.direct_color(sample, scene.lights, occluders)
            brightness = direct.luminance()
            if brightness < 0.08:
                continue
            emitter_color = (direct * sample.albedo).clamped(0.0, 2.0)
            radius = 4.0 + sample.bounce * 5.0
            emitters.append(
                BounceEmitter(
                    source_id=sample.owner_id,
                    position=sample.position + sample.normal.normalized() * 0.08,
                    color=emitter_color,
                    intensity=brightness * sample.bounce,
                    radius=radius,
                )
            )
        emitters.sort(key=lambda item: item.intensity, reverse=True)
        return emitters[:40]
