from __future__ import annotations

from typing import TypeVar

from .lights import AreaLight, BaseLight, PointLight, SpotLight
from .objects import BoxObject, PlaneObject, SceneObject, SphereObject, TargetMarkerObject, WallObject

ObjectType = TypeVar("ObjectType", bound=SceneObject)
LightType = TypeVar("LightType", bound=BaseLight)


class SceneRegistry:
    def __init__(self) -> None:
        self.object_types: dict[str, type[SceneObject]] = {}
        self.light_types: dict[str, type[BaseLight]] = {}

    def register_object(self, cls: type[ObjectType]) -> type[ObjectType]:
        self.object_types[cls.type_id] = cls
        return cls

    def register_light(self, cls: type[LightType]) -> type[LightType]:
        self.light_types[cls.type_id] = cls
        return cls

    def create_object_from_data(self, data: dict) -> SceneObject:
        type_id = data["type"]
        if type_id not in self.object_types:
            raise KeyError(type_id)
        return self.object_types[type_id].deserialize(data)

    def create_light_from_data(self, data: dict) -> BaseLight:
        type_id = data["type"]
        if type_id not in self.light_types:
            raise KeyError(type_id)
        return self.light_types[type_id].deserialize(data)

    def create_object(self, type_id: str, **kwargs: object) -> SceneObject:
        if type_id not in self.object_types:
            raise KeyError(type_id)
        return self.object_types[type_id](**kwargs)

    def create_light(self, type_id: str, **kwargs: object) -> BaseLight:
        if type_id not in self.light_types:
            raise KeyError(type_id)
        return self.light_types[type_id](**kwargs)


def create_default_registry() -> SceneRegistry:
    registry = SceneRegistry()
    for object_cls in (BoxObject, SphereObject, PlaneObject, WallObject, TargetMarkerObject):
        registry.register_object(object_cls)
    for light_cls in (PointLight, SpotLight, AreaLight):
        registry.register_light(light_cls)
    return registry
