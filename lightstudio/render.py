from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Iterable

import pygame

from .geometry import IsoTransform, RGBColor, SurfaceSample, Vec3, iso_project, point_in_polygon
from .lighting import LightingEngine
from .lights import AreaLight, BaseLight, SpotLight
from .objects import BoxObject, PlaneObject, SceneObject, SphereObject, TargetMarkerObject, WallObject
from .scene import Scene


CAMERA_VECTOR = Vec3(-1.0, -1.0, 1.0).normalized()


@dataclass
class HitShape:
    entity_id: str
    depth: float
    polygon: list[tuple[float, float]] | None = None
    center: tuple[float, float] | None = None
    radius: float = 0.0

    def contains(self, point: tuple[float, float]) -> bool:
        if self.polygon:
            return point_in_polygon(point, self.polygon)
        if self.center is None:
            return False
        dx = point[0] - self.center[0]
        dy = point[1] - self.center[1]
        return (dx * dx + dy * dy) <= self.radius * self.radius


@dataclass
class ViewportRenderResult:
    transform: IsoTransform
    hits: list[HitShape] = field(default_factory=list)


class SceneRenderer:
    def __init__(self, title_font: pygame.font.Font, body_font: pygame.font.Font, tiny_font: pygame.font.Font) -> None:
        self.title_font = title_font
        self.body_font = body_font
        self.tiny_font = tiny_font

    def draw(self, surface: pygame.Surface, rect: pygame.Rect, scene: Scene, lighting: LightingEngine) -> ViewportRenderResult:
        transform = IsoTransform(
            zoom=scene.camera.zoom,
            origin_x=rect.centerx + scene.camera.pan_x,
            origin_y=rect.centery + scene.camera.pan_y,
        )
        self._draw_background(surface, rect)
        hits: list[HitShape] = []
        self._draw_floor_grid(surface, rect, transform, scene, lighting)
        for obj in sorted(scene.objects, key=self._sort_key):
            self._draw_object(surface, transform, scene, lighting, obj, hits, scene.selected_id == obj.entity_id)
        for light in sorted(scene.lights, key=self._sort_key):
            self._draw_light(surface, transform, light, hits, scene.selected_id == light.entity_id)
        self._draw_overlay(surface, rect, scene)
        hits.sort(key=lambda item: item.depth, reverse=True)
        return ViewportRenderResult(transform=transform, hits=hits)

    def _sort_key(self, entity: SceneObject | BaseLight) -> tuple[float, float, float]:
        return (entity.position.x + entity.position.y + entity.position.z, entity.position.z, entity.position.y)

    def _draw_background(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        pygame.draw.rect(surface, (15, 18, 25), rect)
        top_band = pygame.Rect(rect.x, rect.y, rect.width, rect.height // 3)
        pygame.draw.rect(surface, (26, 31, 41), top_band)
        for step in range(6):
            alpha = 18 + step * 6
            color = (32 + step * 5, 38 + step * 5, 48 + step * 4)
            y_value = rect.y + step * 18
            pygame.draw.line(surface, color, (rect.x, y_value), (rect.right, y_value), 1)

    def _draw_overlay(self, surface: pygame.Surface, rect: pygame.Rect, scene: Scene) -> None:
        label = self.title_font.render(scene.title, True, (240, 242, 246))
        surface.blit(label, (rect.x + 14, rect.y + 12))
        hint = self.tiny_font.render("Drag items in the viewport. Mouse wheel zooms.", True, (172, 178, 188))
        surface.blit(hint, (rect.x + 14, rect.y + 42))

    def _draw_floor_grid(self, surface: pygame.Surface, rect: pygame.Rect, transform: IsoTransform, scene: Scene, lighting: LightingEngine) -> None:
        tile_count = scene.world_extent
        for x_value in range(-tile_count, tile_count):
            for y_value in range(-tile_count, tile_count):
                diamond = [
                    iso_project(Vec3(x_value, y_value, 0.0), transform),
                    iso_project(Vec3(x_value + 1.0, y_value, 0.0), transform),
                    iso_project(Vec3(x_value + 1.0, y_value + 1.0, 0.0), transform),
                    iso_project(Vec3(x_value, y_value + 1.0, 0.0), transform),
                ]
                if not self._polygon_visible(diamond, rect):
                    continue
                center = Vec3(x_value + 0.5, y_value + 0.5, 0.0)
                light_color = lighting.shade_sample(scene, SurfaceSample("floor", center, Vec3(0.0, 0.0, 1.0), RGBColor(0.18, 0.2, 0.22), 0.4))
                tile_color = (RGBColor(0.17, 0.18, 0.2) * light_color).blend(RGBColor(0.12, 0.14, 0.16), 0.25).clamped(0.0, 1.0)
                pygame.draw.polygon(surface, tile_color.to_pygame(1.4), diamond)
                pygame.draw.polygon(surface, (36, 42, 50), diamond, 1)

    def _draw_object(
        self,
        surface: pygame.Surface,
        transform: IsoTransform,
        scene: Scene,
        lighting: LightingEngine,
        obj: SceneObject,
        hits: list[HitShape],
        selected: bool,
    ) -> None:
        if isinstance(obj, BoxObject):
            self._draw_prism(surface, transform, scene, lighting, obj, obj.footprint(), obj.height, hits, selected)
        elif isinstance(obj, PlaneObject):
            self._draw_plane(surface, transform, scene, lighting, obj, hits, selected)
        elif isinstance(obj, WallObject):
            self._draw_prism(surface, transform, scene, lighting, obj, obj.footprint(), obj.height, hits, selected)
        elif isinstance(obj, SphereObject):
            self._draw_sphere(surface, transform, scene, lighting, obj, hits, selected)
        elif isinstance(obj, TargetMarkerObject):
            self._draw_target(surface, transform, obj, hits, selected)

    def _draw_plane(
        self,
        surface: pygame.Surface,
        transform: IsoTransform,
        scene: Scene,
        lighting: LightingEngine,
        obj: PlaneObject,
        hits: list[HitShape],
        selected: bool,
    ) -> None:
        polygon = [iso_project(corner, transform) for corner in obj.footprint()]
        light_color = lighting.shade_sample(scene, SurfaceSample(obj.entity_id, obj.position.copy(), Vec3(0.0, 0.0, 1.0), obj.material.copy(), obj.reflectivity))
        base_color = (obj.material * light_color).blend(RGBColor(0.12, 0.13, 0.16), 0.18).clamped(0.0, 1.1)
        pygame.draw.polygon(surface, base_color.to_pygame(1.4), polygon)
        pygame.draw.polygon(surface, (72, 78, 86), polygon, 1)
        if selected:
            pygame.draw.polygon(surface, (255, 214, 102), polygon, 3)
        hits.append(HitShape(obj.entity_id, self._poly_depth(polygon), polygon=polygon))

    def _draw_prism(
        self,
        surface: pygame.Surface,
        transform: IsoTransform,
        scene: Scene,
        lighting: LightingEngine,
        obj: BoxObject | WallObject,
        footprint: list[Vec3],
        height: float,
        hits: list[HitShape],
        selected: bool,
    ) -> None:
        bottom = footprint
        top = [Vec3(point.x, point.y, obj.position.z + height) for point in footprint]
        bottom_screen = [iso_project(point, transform) for point in bottom]
        top_screen = [iso_project(point, transform) for point in top]
        side_faces: list[tuple[list[tuple[float, float]], RGBColor, float]] = []
        for index in range(len(footprint)):
            next_index = (index + 1) % len(footprint)
            edge = footprint[next_index] - footprint[index]
            normal = Vec3(edge.y, -edge.x, 0.0).normalized()
            if normal.dot(CAMERA_VECTOR) <= 0.02:
                continue
            polygon = [
                bottom_screen[index],
                bottom_screen[next_index],
                top_screen[next_index],
                top_screen[index],
            ]
            center = average_vec3([bottom[index], bottom[next_index], top[next_index], top[index]])
            light_sample = SurfaceSample(obj.entity_id, center, normal, obj.material.copy(), obj.reflectivity)
            light_color = lighting.shade_sample(scene, light_sample)
            face_color = (obj.material * light_color).blend(RGBColor(0.06, 0.06, 0.08), 0.24).clamped(0.0, 1.2)
            side_faces.append((polygon, face_color, self._poly_depth(polygon)))
        side_faces.sort(key=lambda item: item[2])
        for polygon, face_color, depth in side_faces:
            pygame.draw.polygon(surface, face_color.to_pygame(1.45), polygon)
            pygame.draw.polygon(surface, (45, 50, 58), polygon, 1)
            hits.append(HitShape(obj.entity_id, depth, polygon=polygon))
        top_center = average_vec3(top)
        top_light = lighting.shade_sample(scene, SurfaceSample(obj.entity_id, top_center, Vec3(0.0, 0.0, 1.0), obj.material.copy(), obj.reflectivity))
        top_color = (obj.material * top_light).blend(RGBColor(0.17, 0.18, 0.2), 0.08).clamped(0.0, 1.4)
        pygame.draw.polygon(surface, top_color.to_pygame(1.6), top_screen)
        pygame.draw.polygon(surface, (58, 62, 70), top_screen, 1)
        if selected:
            pygame.draw.polygon(surface, (255, 214, 102), top_screen, 3)
        hits.append(HitShape(obj.entity_id, self._poly_depth(top_screen) + 0.2, polygon=top_screen))

    def _draw_sphere(
        self,
        surface: pygame.Surface,
        transform: IsoTransform,
        scene: Scene,
        lighting: LightingEngine,
        obj: SphereObject,
        hits: list[HitShape],
        selected: bool,
    ) -> None:
        center = obj.center()
        center_screen = iso_project(center, transform)
        radius = max(10, int(obj.radius * transform.tile_width * transform.zoom * 0.65))
        light_colors = [lighting.shade_sample(scene, sample) for sample in obj.sample_points()]
        average_light = average_color(light_colors)
        fill_color = (obj.material * average_light).clamped(0.0, 1.4)
        pygame.draw.circle(surface, fill_color.to_pygame(1.45), (int(center_screen[0]), int(center_screen[1])), radius)
        pygame.draw.circle(surface, (245, 248, 252), (int(center_screen[0] - radius * 0.25), int(center_screen[1] - radius * 0.28)), max(2, int(radius * 0.16)))
        pygame.draw.circle(surface, (34, 38, 46), (int(center_screen[0]), int(center_screen[1])), radius, 2)
        if selected:
            pygame.draw.circle(surface, (255, 214, 102), (int(center_screen[0]), int(center_screen[1])), radius + 3, 2)
        hits.append(HitShape(obj.entity_id, center_screen[1], center=center_screen, radius=radius))

    def _draw_target(
        self,
        surface: pygame.Surface,
        transform: IsoTransform,
        obj: TargetMarkerObject,
        hits: list[HitShape],
        selected: bool,
    ) -> None:
        base = iso_project(obj.position, transform)
        top = iso_project(Vec3(obj.position.x, obj.position.y, obj.position.z + obj.pole_height), transform)
        pygame.draw.line(surface, obj.material.to_pygame(1.0), base, top, 2)
        diamond = [
            (top[0], top[1] - 12),
            (top[0] + 10, top[1]),
            (top[0], top[1] + 12),
            (top[0] - 10, top[1]),
        ]
        pygame.draw.polygon(surface, obj.material.to_pygame(1.0), diamond)
        pygame.draw.polygon(surface, (30, 30, 36), diamond, 1)
        if selected:
            pygame.draw.circle(surface, (255, 214, 102), (int(top[0]), int(top[1])), 15, 2)
        hits.append(HitShape(obj.entity_id, top[1], polygon=diamond))

    def _draw_light(
        self,
        surface: pygame.Surface,
        transform: IsoTransform,
        light: BaseLight,
        hits: list[HitShape],
        selected: bool,
    ) -> None:
        screen = iso_project(light.position, transform)
        core_color = light.effective_color().clamped()
        halo_radius = int(8 + light.intensity * 4)
        pygame.draw.circle(surface, core_color.to_pygame(0.35), (int(screen[0]), int(screen[1])), halo_radius + 6)
        pygame.draw.circle(surface, core_color.to_pygame(1.0), (int(screen[0]), int(screen[1])), halo_radius)
        pygame.draw.circle(surface, (255, 255, 255), (int(screen[0]), int(screen[1])), 3)
        if isinstance(light, SpotLight):
            self._draw_spot_cone(surface, transform, light, core_color)
        if isinstance(light, AreaLight):
            self._draw_area_frame(surface, transform, light, core_color)
        if selected:
            pygame.draw.circle(surface, (255, 214, 102), (int(screen[0]), int(screen[1])), halo_radius + 4, 2)
        label = self.tiny_font.render(light.preset.upper(), True, core_color.to_pygame(1.0))
        surface.blit(label, (screen[0] + 10, screen[1] - 14))
        hits.append(HitShape(light.entity_id, screen[1] + 40, center=screen, radius=halo_radius + 8))

    def _draw_spot_cone(self, surface: pygame.Surface, transform: IsoTransform, light: SpotLight, color: RGBColor) -> None:
        forward = light.forward_vector()
        reach = min(light.range * 0.7, 8.0)
        tip = light.position + forward * reach
        side = Vec3(-forward.y, forward.x, 0.0).normalized()
        spread = max(0.5, math.tan(math.radians(light.outer_angle)) * reach * 0.45)
        left = tip + side * spread
        right = tip - side * spread
        start = iso_project(light.position, transform)
        left_screen = iso_project(left, transform)
        right_screen = iso_project(right, transform)
        tip_screen = iso_project(tip, transform)
        pygame.draw.line(surface, color.to_pygame(0.95), start, tip_screen, 2)
        pygame.draw.line(surface, color.to_pygame(0.6), start, left_screen, 1)
        pygame.draw.line(surface, color.to_pygame(0.6), start, right_screen, 1)

    def _draw_area_frame(self, surface: pygame.Surface, transform: IsoTransform, light: AreaLight, color: RGBColor) -> None:
        half_w = light.width * 0.4
        half_h = light.height * 0.4
        corners = [
            Vec3(light.position.x - half_w, light.position.y - half_h, light.position.z),
            Vec3(light.position.x + half_w, light.position.y - half_h, light.position.z),
            Vec3(light.position.x + half_w, light.position.y + half_h, light.position.z),
            Vec3(light.position.x - half_w, light.position.y + half_h, light.position.z),
        ]
        projected = [iso_project(point, transform) for point in corners]
        pygame.draw.polygon(surface, color.to_pygame(0.22), projected, 0)
        pygame.draw.polygon(surface, color.to_pygame(0.85), projected, 1)

    def _polygon_visible(self, polygon: Iterable[tuple[float, float]], rect: pygame.Rect) -> bool:
        xs = [point[0] for point in polygon]
        ys = [point[1] for point in polygon]
        return not (max(xs) < rect.left or min(xs) > rect.right or max(ys) < rect.top or min(ys) > rect.bottom)

    def _poly_depth(self, polygon: list[tuple[float, float]]) -> float:
        return sum(point[1] for point in polygon) / max(len(polygon), 1)


def average_vec3(points: list[Vec3]) -> Vec3:
    total = Vec3()
    for point in points:
        total += point
    count = max(len(points), 1)
    return total / count


def average_color(colors: list[RGBColor]) -> RGBColor:
    if not colors:
        return RGBColor.black()
    total = RGBColor.black()
    for color in colors:
        total += color
    return total * (1.0 / len(colors))
