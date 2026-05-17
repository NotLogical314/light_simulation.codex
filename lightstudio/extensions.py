from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

from .editable import EditableField
from .geometry import RGBColor
from .objects import BoxObject
from .registry import SceneRegistry


@dataclass
class ColumnObject(BoxObject):
    type_id: ClassVar[str] = "column"
    display_name: ClassVar[str] = "Column"

    width: float = 1.1
    depth: float = 1.1
    height: float = 3.8
    name: str = "Column"
    material: RGBColor = field(default_factory=lambda: RGBColor(0.72, 0.71, 0.68))

    def editable_fields(self) -> list[EditableField]:
        fields = super().editable_fields()
        return [field for field in fields if field.path != "depth"]


def register_example_extensions(registry: SceneRegistry) -> None:
    registry.register_object(ColumnObject)
