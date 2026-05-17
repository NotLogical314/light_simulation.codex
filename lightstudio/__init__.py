"""Core package for the LightStudio simulator."""

from .lights import AreaLight, BaseLight, PointLight, SpotLight, create_preset_light
from .objects import BoxObject, PlaneObject, SceneObject, SphereObject, TargetMarkerObject, WallObject
from .registry import SceneRegistry, create_default_registry
from .scene import Scene, build_demo_scene

__all__ = [
    "AreaLight",
    "BaseLight",
    "BoxObject",
    "PointLight",
    "PlaneObject",
    "Scene",
    "SceneObject",
    "SceneRegistry",
    "SphereObject",
    "SpotLight",
    "TargetMarkerObject",
    "WallObject",
    "build_demo_scene",
    "create_default_registry",
    "create_preset_light",
]
