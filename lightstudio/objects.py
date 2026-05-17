from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar
import uuid

from .editable import EditableField
from .geometry import AABB, Occluder, RGBColor, SurfaceSample, Vec3, make_aabb, rotate_xy, rotate_yaw


def _new_object_id() -> str:
    return f"obj-{uuid.uuid4().hex[:8]}"


@dataclass
class SceneObject:
    type_id: ClassVar[str] = "scene_object"
    display_name: ClassVar[str] = "Scene Object"

    entity_id: str = field(default_factory=_new_object_id)
    name: str = "Object"
    position: Vec3 = field(default_factory=Vec3)
    yaw: float = 0.0
    material: RGBColor = field(default_factory=lambda: RGBColor(0.72, 0.76, 0.82))
    reflectivity: float = 0.35

    def editable_fields(self) -> list[EditableField]:
        return [
            EditableField("position.x", "X", 0.25, -20.0, 20.0),
            EditableField("position.y", "Y", 0.25, -20.0, 20.0),
            EditableField("position.z", "Z", 0.25, 0.0, 10.0),
            EditableField("yaw", "Yaw", 15.0, -180.0, 180.0, 0),
            EditableField("reflectivity", "Bounce", 0.05, 0.0, 1.0),
            EditableField("material.r", "Red", 0.05, 0.0, 1.0),
            EditableField("material.g", "Green", 0.05, 0.0, 1.0),
            EditableField("material.b", "Blue", 0.05, 0.0, 1.0),
        ]

    def top_height(self) -> float:
        return self.position.z

    def footprint_radius(self) -> float:
        return 0.75

    def sample_points(self) -> list[SurfaceSample]:
        return []

    def occluders(self) -> list[Occluder]:
        return []

    def serialize(self) -> dict:
        return {
            "id": self.entity_id,
            "type": self.type_id,
            "name": self.name,
            "position": self.position.to_dict(),
            "yaw": self.yaw,
            "material": self.material.to_dict(),
            "reflectivity": self.reflectivity,
        }

    @classmethod
    def _common_kwargs(cls, data: dict) -> dict:
        return {
            "entity_id": data.get("id", _new_object_id()),
            "name": data.get("name", cls.display_name),
            "position": Vec3.from_dict(data.get("position")),
            "yaw": float(data.get("yaw", 0.0)),
            "material": RGBColor.from_dict(data.get("material"), RGBColor(0.72, 0.76, 0.82)),
            "reflectivity": float(data.get("reflectivity", 0.35)),
        }

    @classmethod
    def deserialize(cls, data: dict) -> "SceneObject":
        return cls(**cls._common_kwargs(data))


def rectangle_corners(center: Vec3, width: float, depth: float, yaw: float, z_height: float | None = None) -> list[Vec3]:
    z_value = center.z if z_height is None else z_height
    half_width = width * 0.5
    half_depth = depth * 0.5
    corners = [
        (-half_width, -half_depth),
        (half_width, -half_depth),
        (half_width, half_depth),
        (-half_width, half_depth),
    ]
    rotated: list[Vec3] = []
    for local_x, local_y in corners:
        world_x, world_y = rotate_xy(local_x, local_y, yaw)
        rotated.append(Vec3(center.x + world_x, center.y + world_y, z_value))
    return rotated


@dataclass
class BoxObject(SceneObject):
    type_id: ClassVar[str] = "box"
    display_name: ClassVar[str] = "Box"

    width: float = 2.0
    depth: float = 2.0
    height: float = 2.0
    name: str = "Box"
    material: RGBColor = field(default_factory=lambda: RGBColor(0.82, 0.58, 0.36))

    def editable_fields(self) -> list[EditableField]:
        return super().editable_fields() + [
            EditableField("width", "Width", 0.25, 0.5, 10.0),
            EditableField("depth", "Depth", 0.25, 0.5, 10.0),
            EditableField("height", "Height", 0.25, 0.5, 10.0),
        ]

    def top_height(self) -> float:
        return self.position.z + self.height

    def footprint_radius(self) -> float:
        return max(self.width, self.depth) * 0.65

    def footprint(self) -> list[Vec3]:
        return rectangle_corners(self.position, self.width, self.depth, self.yaw)

    def sample_points(self) -> list[SurfaceSample]:
        top_center = Vec3(self.position.x, self.position.y, self.position.z + self.height)
        samples = [SurfaceSample(self.entity_id, top_center, Vec3(0.0, 0.0, 1.0), self.material.copy(), self.reflectivity)]
        side_normals = [Vec3(1.0, 0.0, 0.0), Vec3(-1.0, 0.0, 0.0), Vec3(0.0, 1.0, 0.0), Vec3(0.0, -1.0, 0.0)]
        side_offsets = [
            Vec3(self.width * 0.5, 0.0, self.height * 0.5),
            Vec3(-self.width * 0.5, 0.0, self.height * 0.5),
            Vec3(0.0, self.depth * 0.5, self.height * 0.5),
            Vec3(0.0, -self.depth * 0.5, self.height * 0.5),
        ]
        for normal, offset in zip(side_normals, side_offsets):
            rotated_normal = rotate_yaw(normal, self.yaw).normalized()
            rotated_offset = rotate_yaw(offset, self.yaw)
            samples.append(
                SurfaceSample(
                    self.entity_id,
                    self.position + rotated_offset,
                    rotated_normal,
                    self.material.copy(),
                    self.reflectivity,
                )
            )
        return samples

    def occluders(self) -> list[Occluder]:
        bottom = self.footprint()
        top = [Vec3(point.x, point.y, self.position.z + self.height) for point in bottom]
        return [Occluder(make_aabb(bottom + top), self.entity_id)]

    def serialize(self) -> dict:
        data = super().serialize()
        data.update({"width": self.width, "depth": self.depth, "height": self.height})
        return data

    @classmethod
    def deserialize(cls, data: dict) -> "BoxObject":
        kwargs = cls._common_kwargs(data)
        kwargs.update(
            {
                "width": float(data.get("width", 2.0)),
                "depth": float(data.get("depth", 2.0)),
                "height": float(data.get("height", 2.0)),
            }
        )
        return cls(**kwargs)


@dataclass
class SphereObject(SceneObject):
    type_id: ClassVar[str] = "sphere"
    display_name: ClassVar[str] = "Sphere"

    radius: float = 1.1
    name: str = "Sphere"
    material: RGBColor = field(default_factory=lambda: RGBColor(0.45, 0.7, 0.92))

    def editable_fields(self) -> list[EditableField]:
        return super().editable_fields() + [EditableField("radius", "Radius", 0.15, 0.25, 6.0)]

    def center(self) -> Vec3:
        return Vec3(self.position.x, self.position.y, self.position.z + self.radius)

    def top_height(self) -> float:
        return self.position.z + self.radius * 2.0

    def footprint_radius(self) -> float:
        return self.radius

    def sample_points(self) -> list[SurfaceSample]:
        center = self.center()
        offsets = [
            Vec3(0.0, 0.0, self.radius),
            Vec3(self.radius, 0.0, 0.0),
            Vec3(-self.radius, 0.0, 0.0),
            Vec3(0.0, self.radius, 0.0),
            Vec3(0.0, -self.radius, 0.0),
        ]
        samples: list[SurfaceSample] = []
        for offset in offsets:
            samples.append(
                SurfaceSample(
                    self.entity_id,
                    center + offset,
                    offset.normalized(),
                    self.material.copy(),
                    self.reflectivity,
                )
            )
        return samples

    def occluders(self) -> list[Occluder]:
        center = self.center()
        radius = self.radius
        return [
            Occluder(
                AABB(
                    Vec3(center.x - radius, center.y - radius, center.z - radius),
                    Vec3(center.x + radius, center.y + radius, center.z + radius),
                ),
                self.entity_id,
            )
        ]

    def serialize(self) -> dict:
        data = super().serialize()
        data.update({"radius": self.radius})
        return data

    @classmethod
    def deserialize(cls, data: dict) -> "SphereObject":
        kwargs = cls._common_kwargs(data)
        kwargs.update({"radius": float(data.get("radius", 1.1))})
        return cls(**kwargs)


@dataclass
class PlaneObject(SceneObject):
    type_id: ClassVar[str] = "plane"
    display_name: ClassVar[str] = "Plane"

    width: float = 6.0
    depth: float = 6.0
    name: str = "Plane"
    material: RGBColor = field(default_factory=lambda: RGBColor(0.32, 0.36, 0.4))

    def editable_fields(self) -> list[EditableField]:
        return super().editable_fields() + [
            EditableField("width", "Width", 0.5, 1.0, 20.0),
            EditableField("depth", "Depth", 0.5, 1.0, 20.0),
        ]

    def footprint_radius(self) -> float:
        return max(self.width, self.depth) * 0.6

    def footprint(self) -> list[Vec3]:
        return rectangle_corners(self.position, self.width, self.depth, self.yaw)

    def sample_points(self) -> list[SurfaceSample]:
        samples = [SurfaceSample(self.entity_id, self.position.copy(), Vec3(0.0, 0.0, 1.0), self.material.copy(), self.reflectivity)]
        for corner in self.footprint():
            samples.append(SurfaceSample(self.entity_id, corner, Vec3(0.0, 0.0, 1.0), self.material.copy(), self.reflectivity, 0.5))
        return samples

    def serialize(self) -> dict:
        data = super().serialize()
        data.update({"width": self.width, "depth": self.depth})
        return data

    @classmethod
    def deserialize(cls, data: dict) -> "PlaneObject":
        kwargs = cls._common_kwargs(data)
        kwargs.update({"width": float(data.get("width", 6.0)), "depth": float(data.get("depth", 6.0))})
        return cls(**kwargs)


@dataclass
class WallObject(SceneObject):
    type_id: ClassVar[str] = "wall"
    display_name: ClassVar[str] = "Wall"

    length: float = 5.0
    thickness: float = 0.45
    height: float = 3.0
    name: str = "Wall"
    material: RGBColor = field(default_factory=lambda: RGBColor(0.75, 0.78, 0.8))

    def editable_fields(self) -> list[EditableField]:
        return super().editable_fields() + [
            EditableField("length", "Length", 0.25, 1.0, 20.0),
            EditableField("thickness", "Thick", 0.1, 0.15, 4.0),
            EditableField("height", "Height", 0.25, 0.5, 10.0),
        ]

    def top_height(self) -> float:
        return self.position.z + self.height

    def footprint_radius(self) -> float:
        return self.length * 0.55

    def footprint(self) -> list[Vec3]:
        return rectangle_corners(self.position, self.length, self.thickness, self.yaw)

    def sample_points(self) -> list[SurfaceSample]:
        half_length = self.length * 0.5
        front_normal = rotate_yaw(Vec3(0.0, 1.0, 0.0), self.yaw).normalized()
        back_normal = rotate_yaw(Vec3(0.0, -1.0, 0.0), self.yaw).normalized()
        samples = [
            SurfaceSample(self.entity_id, self.position + Vec3(0.0, 0.0, self.height), Vec3(0.0, 0.0, 1.0), self.material.copy(), self.reflectivity)
        ]
        for along in (-half_length * 0.5, half_length * 0.5):
            offset = rotate_yaw(Vec3(along, self.thickness * 0.5, self.height * 0.5), self.yaw)
            samples.append(SurfaceSample(self.entity_id, self.position + offset, front_normal, self.material.copy(), self.reflectivity))
            offset = rotate_yaw(Vec3(along, -self.thickness * 0.5, self.height * 0.5), self.yaw)
            samples.append(SurfaceSample(self.entity_id, self.position + offset, back_normal, self.material.copy(), self.reflectivity))
        return samples

    def occluders(self) -> list[Occluder]:
        bottom = self.footprint()
        top = [Vec3(point.x, point.y, self.position.z + self.height) for point in bottom]
        return [Occluder(make_aabb(bottom + top), self.entity_id)]

    def serialize(self) -> dict:
        data = super().serialize()
        data.update({"length": self.length, "thickness": self.thickness, "height": self.height})
        return data

    @classmethod
    def deserialize(cls, data: dict) -> "WallObject":
        kwargs = cls._common_kwargs(data)
        kwargs.update(
            {
                "length": float(data.get("length", 5.0)),
                "thickness": float(data.get("thickness", 0.45)),
                "height": float(data.get("height", 3.0)),
            }
        )
        return cls(**kwargs)


@dataclass
class TargetMarkerObject(SceneObject):
    type_id: ClassVar[str] = "target_marker"
    display_name: ClassVar[str] = "Target Marker"

    radius: float = 0.7
    pole_height: float = 2.0
    name: str = "Target"
    material: RGBColor = field(default_factory=lambda: RGBColor(0.95, 0.25, 0.2))

    def editable_fields(self) -> list[EditableField]:
        return super().editable_fields() + [
            EditableField("radius", "Radius", 0.1, 0.25, 4.0),
            EditableField("pole_height", "Pole", 0.1, 0.5, 6.0),
        ]

    def top_height(self) -> float:
        return self.position.z + self.pole_height

    def footprint_radius(self) -> float:
        return self.radius

    def sample_points(self) -> list[SurfaceSample]:
        return [
            SurfaceSample(
                self.entity_id,
                Vec3(self.position.x, self.position.y, self.position.z + self.pole_height),
                Vec3(0.0, 0.0, 1.0),
                self.material.copy(),
                self.reflectivity,
            )
        ]

    def serialize(self) -> dict:
        data = super().serialize()
        data.update({"radius": self.radius, "pole_height": self.pole_height})
        return data

    @classmethod
    def deserialize(cls, data: dict) -> "TargetMarkerObject":
        kwargs = cls._common_kwargs(data)
        kwargs.update({"radius": float(data.get("radius", 0.7)), "pole_height": float(data.get("pole_height", 2.0))})
        return cls(**kwargs)
