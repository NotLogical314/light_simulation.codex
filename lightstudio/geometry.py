from __future__ import annotations

from dataclasses import dataclass, field
import math


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(edge0: float, edge1: float, value: float) -> float:
    if edge0 == edge1:
        return 1.0 if value >= edge1 else 0.0
    t = clamp((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


@dataclass
class Vec3:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def copy(self) -> "Vec3":
        return Vec3(self.x, self.y, self.z)

    def __add__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __mul__(self, scalar: float) -> "Vec3":
        return Vec3(self.x * scalar, self.y * scalar, self.z * scalar)

    def __truediv__(self, scalar: float) -> "Vec3":
        return Vec3(self.x / scalar, self.y / scalar, self.z / scalar)

    def dot(self, other: "Vec3") -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def cross(self, other: "Vec3") -> "Vec3":
        return Vec3(
            self.y * other.z - self.z * other.y,
            self.z * other.x - self.x * other.z,
            self.x * other.y - self.y * other.x,
        )

    def length(self) -> float:
        return math.sqrt(self.dot(self))

    def normalized(self) -> "Vec3":
        magnitude = self.length()
        if magnitude <= 1e-8:
            return Vec3()
        return self / magnitude

    def to_dict(self) -> dict[str, float]:
        return {"x": self.x, "y": self.y, "z": self.z}

    @classmethod
    def from_dict(cls, data: dict[str, float] | None) -> "Vec3":
        data = data or {}
        return cls(float(data.get("x", 0.0)), float(data.get("y", 0.0)), float(data.get("z", 0.0)))


@dataclass
class RGBColor:
    r: float = 1.0
    g: float = 1.0
    b: float = 1.0

    def copy(self) -> "RGBColor":
        return RGBColor(self.r, self.g, self.b)

    def __add__(self, other: "RGBColor") -> "RGBColor":
        return RGBColor(self.r + other.r, self.g + other.g, self.b + other.b)

    def __mul__(self, other: float | "RGBColor") -> "RGBColor":
        if isinstance(other, RGBColor):
            return RGBColor(self.r * other.r, self.g * other.g, self.b * other.b)
        return RGBColor(self.r * other, self.g * other, self.b * other)

    __rmul__ = __mul__

    def blend(self, other: "RGBColor", amount: float) -> "RGBColor":
        return RGBColor(
            lerp(self.r, other.r, amount),
            lerp(self.g, other.g, amount),
            lerp(self.b, other.b, amount),
        )

    def luminance(self) -> float:
        return 0.2126 * self.r + 0.7152 * self.g + 0.0722 * self.b

    def clamped(self, minimum: float = 0.0, maximum: float = 1.0) -> "RGBColor":
        return RGBColor(clamp(self.r, minimum, maximum), clamp(self.g, minimum, maximum), clamp(self.b, minimum, maximum))

    def to_dict(self) -> dict[str, float]:
        return {"r": self.r, "g": self.g, "b": self.b}

    def to_pygame(self, intensity_scale: float = 1.0) -> tuple[int, int, int]:
        color = (self * intensity_scale).clamped()
        return (int(color.r * 255), int(color.g * 255), int(color.b * 255))

    @classmethod
    def from_dict(cls, data: dict[str, float] | None, default: "RGBColor" | None = None) -> "RGBColor":
        base = default or cls(1.0, 1.0, 1.0)
        data = data or {}
        return cls(
            float(data.get("r", base.r)),
            float(data.get("g", base.g)),
            float(data.get("b", base.b)),
        )

    @classmethod
    def black(cls) -> "RGBColor":
        return cls(0.0, 0.0, 0.0)

    @classmethod
    def white(cls) -> "RGBColor":
        return cls(1.0, 1.0, 1.0)


@dataclass
class AABB:
    minimum: Vec3
    maximum: Vec3


@dataclass
class Occluder:
    bounds: AABB
    owner_id: str


@dataclass
class SurfaceSample:
    owner_id: str
    position: Vec3
    normal: Vec3
    albedo: RGBColor
    bounce: float = 0.35
    weight: float = 1.0


@dataclass
class BounceEmitter:
    source_id: str
    position: Vec3
    color: RGBColor
    intensity: float
    radius: float


@dataclass
class IsoTransform:
    tile_width: float = 46.0
    tile_height: float = 23.0
    elevation_scale: float = 42.0
    zoom: float = 1.0
    origin_x: float = 0.0
    origin_y: float = 0.0


def rotate_xy(x: float, y: float, yaw_degrees: float) -> tuple[float, float]:
    radians = math.radians(yaw_degrees)
    cosine = math.cos(radians)
    sine = math.sin(radians)
    return x * cosine - y * sine, x * sine + y * cosine


def rotate_yaw(vector: Vec3, yaw_degrees: float) -> Vec3:
    x_value, y_value = rotate_xy(vector.x, vector.y, yaw_degrees)
    return Vec3(x_value, y_value, vector.z)


def iso_project(position: Vec3, transform: IsoTransform) -> tuple[float, float]:
    screen_x = transform.origin_x + (position.x - position.y) * transform.tile_width * transform.zoom
    screen_y = transform.origin_y + (position.x + position.y) * transform.tile_height * transform.zoom - position.z * transform.elevation_scale * transform.zoom
    return (screen_x, screen_y)


def iso_unproject(screen_x: float, screen_y: float, transform: IsoTransform, z_height: float = 0.0) -> Vec3:
    adjusted_x = (screen_x - transform.origin_x) / (transform.tile_width * transform.zoom)
    adjusted_y = (screen_y - transform.origin_y + z_height * transform.elevation_scale * transform.zoom) / (transform.tile_height * transform.zoom)
    world_x = (adjusted_x + adjusted_y) * 0.5
    world_y = (adjusted_y - adjusted_x) * 0.5
    return Vec3(world_x, world_y, z_height)


def make_aabb(points: list[Vec3]) -> AABB:
    return AABB(
        Vec3(min(point.x for point in points), min(point.y for point in points), min(point.z for point in points)),
        Vec3(max(point.x for point in points), max(point.y for point in points), max(point.z for point in points)),
    )


def segment_intersects_aabb(start: Vec3, end: Vec3, box: AABB) -> bool:
    direction = end - start
    t_min = 0.0
    t_max = 1.0
    for axis_name in ("x", "y", "z"):
        start_value = getattr(start, axis_name)
        direction_value = getattr(direction, axis_name)
        minimum = getattr(box.minimum, axis_name)
        maximum = getattr(box.maximum, axis_name)
        if abs(direction_value) < 1e-8:
            if start_value < minimum or start_value > maximum:
                return False
            continue
        inv = 1.0 / direction_value
        t1 = (minimum - start_value) * inv
        t2 = (maximum - start_value) * inv
        near = min(t1, t2)
        far = max(t1, t2)
        t_min = max(t_min, near)
        t_max = min(t_max, far)
        if t_min > t_max:
            return False
    return True


def point_in_polygon(point: tuple[float, float], polygon: list[tuple[float, float]]) -> bool:
    x_value, y_value = point
    inside = False
    for index in range(len(polygon)):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % len(polygon)]
        intersects = ((y1 > y_value) != (y2 > y_value)) and (x_value < (x2 - x1) * (y_value - y1) / ((y2 - y1) or 1e-8) + x1)
        if intersects:
            inside = not inside
    return inside


def temperature_to_rgb(temperature_kelvin: float) -> RGBColor:
    temperature = clamp(temperature_kelvin, 1000.0, 40000.0) / 100.0
    if temperature <= 66:
        red = 255
        green = 99.4708025861 * math.log(temperature) - 161.1195681661
        if temperature <= 19:
            blue = 0
        else:
            blue = 138.5177312231 * math.log(temperature - 10.0) - 305.0447927307
    else:
        red = 329.698727446 * ((temperature - 60.0) ** -0.1332047592)
        green = 288.1221695283 * ((temperature - 60.0) ** -0.0755148492)
        blue = 255
    return RGBColor(red / 255.0, green / 255.0, blue / 255.0).clamped()


def color_average(colors: list[RGBColor]) -> RGBColor:
    if not colors:
        return RGBColor.black()
    total = RGBColor.black()
    for color in colors:
        total += color
    count = float(len(colors))
    return RGBColor(total.r / count, total.g / count, total.b / count)
