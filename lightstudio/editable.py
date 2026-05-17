from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EditableField:
    path: str
    label: str
    step: float
    minimum: float | None = None
    maximum: float | None = None
    precision: int = 2


def _resolve_target(obj: object, path: str) -> tuple[object, str]:
    current = obj
    parts = path.split(".")
    for part in parts[:-1]:
        current = getattr(current, part)
    return current, parts[-1]


def get_field_value(obj: object, path: str) -> float | int:
    current = obj
    for part in path.split("."):
        current = getattr(current, part)
    if isinstance(current, bool):
        return int(current)
    return current


def set_field_value(obj: object, path: str, value: float | int) -> None:
    target, attr = _resolve_target(obj, path)
    current = getattr(target, attr)
    if isinstance(current, int) and not isinstance(current, bool):
        setattr(target, attr, int(round(value)))
    else:
        setattr(target, attr, value)


def adjust_field_value(obj: object, field: EditableField, direction: int) -> None:
    current = float(get_field_value(obj, field.path))
    updated = current + field.step * direction
    if field.minimum is not None:
        updated = max(field.minimum, updated)
    if field.maximum is not None:
        updated = min(field.maximum, updated)
    set_field_value(obj, field.path, updated)


def format_field_value(obj: object, field: EditableField) -> str:
    value = get_field_value(obj, field.path)
    if isinstance(value, int):
        return str(value)
    return f"{float(value):.{field.precision}f}"
