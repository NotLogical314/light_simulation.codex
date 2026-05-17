from __future__ import annotations

from dataclasses import dataclass, field

from .geometry import Occluder, RGBColor, SurfaceSample, Vec3
from .lights import BaseLight, create_preset_light
from .objects import BoxObject, PlaneObject, SceneObject, SphereObject, TargetMarkerObject, WallObject


@dataclass
class CameraState:
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 110.0

    def to_dict(self) -> dict[str, float]:
        return {"zoom": self.zoom, "pan_x": self.pan_x, "pan_y": self.pan_y}

    @classmethod
    def from_dict(cls, data: dict | None) -> "CameraState":
        data = data or {}
        return cls(float(data.get("zoom", 1.0)), float(data.get("pan_x", 0.0)), float(data.get("pan_y", 110.0)))


@dataclass
class UIState:
    save_path: str = "scene.json"
    status_message: str = "Ready"
    last_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"save_path": self.save_path}

    @classmethod
    def from_dict(cls, data: dict | None) -> "UIState":
        data = data or {}
        return cls(save_path=data.get("save_path", "scene.json"))


@dataclass
class Scene:
    title: str = "Studio Lighting Sandbox"
    world_extent: int = 12
    ambient: RGBColor = field(default_factory=lambda: RGBColor(0.09, 0.1, 0.12))
    ambient_strength: float = 0.22
    objects: list[SceneObject] = field(default_factory=list)
    lights: list[BaseLight] = field(default_factory=list)
    camera: CameraState = field(default_factory=CameraState)
    ui: UIState = field(default_factory=UIState)
    selected_id: str | None = None
    lighting_revision: int = 0

    def all_entities(self) -> list[SceneObject | BaseLight]:
        return [*self.objects, *self.lights]

    def get_entity(self, entity_id: str | None) -> SceneObject | BaseLight | None:
        if entity_id is None:
            return None
        for entity in self.all_entities():
            if entity.entity_id == entity_id:
                return entity
        return None

    def add_object(self, obj: SceneObject) -> None:
        self.objects.append(obj)
        self.selected_id = obj.entity_id
        self.mark_dirty()

    def add_light(self, light: BaseLight) -> None:
        self.lights.append(light)
        self.selected_id = light.entity_id
        self.mark_dirty()

    def remove_entity(self, entity_id: str) -> bool:
        for collection in (self.objects, self.lights):
            for index, entity in enumerate(collection):
                if entity.entity_id == entity_id:
                    del collection[index]
                    if self.selected_id == entity_id:
                        self.selected_id = None
                    self.mark_dirty()
                    return True
        return False

    def occluders(self) -> list[Occluder]:
        occluders: list[Occluder] = []
        for obj in self.objects:
            occluders.extend(obj.occluders())
        return occluders

    def surface_samples(self) -> list[SurfaceSample]:
        samples: list[SurfaceSample] = []
        for obj in self.objects:
            samples.extend(obj.sample_points())
        return samples

    def mark_dirty(self) -> None:
        self.lighting_revision += 1


def build_demo_scene() -> Scene:
    scene = Scene()
    scene.objects.extend(
        [
            PlaneObject(name="Stage", position=Vec3(0.0, 0.0, 0.0), width=10.0, depth=10.0, material=RGBColor(0.27, 0.31, 0.36), reflectivity=0.45),
            BoxObject(name="Hero Box", position=Vec3(-1.7, 0.2, 0.0), width=2.5, depth=1.7, height=2.2),
            SphereObject(name="Hero Sphere", position=Vec3(1.9, 0.8, 0.0), radius=1.05),
            WallObject(name="Back Wall", position=Vec3(0.0, -3.2, 0.0), length=8.5, thickness=0.35, height=3.5, yaw=0.0),
            TargetMarkerObject(name="Subject", position=Vec3(0.0, 1.6, 0.0)),
        ]
    )
    key = create_preset_light("key", Vec3(-4.0, -1.5, 4.5))
    key.yaw = 35.0
    fill = create_preset_light("fill", Vec3(3.2, -1.2, 3.8))
    fill.yaw = 155.0
    accent = create_preset_light("accent", Vec3(0.8, 4.2, 4.4))
    accent.yaw = -115.0
    back = create_preset_light("back", Vec3(-0.5, 3.8, 4.8))
    back.yaw = -145.0
    scene.lights.extend([key, fill, accent, back])
    scene.selected_id = scene.objects[1].entity_id
    return scene
