from __future__ import annotations

from dataclasses import dataclass, field
import json

from .geometry import RGBColor
from .registry import SceneRegistry
from .scene import CameraState, Scene, UIState


@dataclass
class SceneLoadResult:
    scene: Scene
    warnings: list[str] = field(default_factory=list)


def scene_to_data(scene: Scene) -> dict:
    return {
        "scene": {
            "version": 1,
            "title": scene.title,
            "world_extent": scene.world_extent,
            "ambient": scene.ambient.to_dict(),
            "ambient_strength": scene.ambient_strength,
        },
        "objects": [obj.serialize() for obj in scene.objects],
        "lights": [light.serialize() for light in scene.lights],
        "camera": scene.camera.to_dict(),
        "ui": scene.ui.to_dict(),
    }


def save_scene(scene: Scene, path: str) -> None:
    data = scene_to_data(scene)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)


def load_scene(path: str, registry: SceneRegistry) -> SceneLoadResult:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    scene_data = data.get("scene", {})
    scene = Scene(
        title=scene_data.get("title", "Studio Lighting Sandbox"),
        world_extent=int(scene_data.get("world_extent", 12)),
        ambient=RGBColor.from_dict(scene_data.get("ambient"), RGBColor(0.09, 0.1, 0.12)),
        ambient_strength=float(scene_data.get("ambient_strength", 0.22)),
        camera=CameraState.from_dict(data.get("camera")),
        ui=UIState.from_dict(data.get("ui")),
    )
    warnings: list[str] = []
    for obj_data in data.get("objects", []):
        try:
            scene.objects.append(registry.create_object_from_data(obj_data))
        except KeyError:
            warnings.append(f"Skipped unknown object type '{obj_data.get('type', 'unknown')}'.")
    for light_data in data.get("lights", []):
        try:
            scene.lights.append(registry.create_light_from_data(light_data))
        except KeyError:
            warnings.append(f"Skipped unknown light type '{light_data.get('type', 'unknown')}'.")
    scene.ui.last_warnings = warnings
    scene.mark_dirty()
    return SceneLoadResult(scene=scene, warnings=warnings)
