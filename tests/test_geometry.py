from __future__ import annotations

import unittest

from lightstudio.geometry import IsoTransform, Vec3, iso_project, iso_unproject


class GeometryTests(unittest.TestCase):
    def test_iso_round_trip_preserves_world_position(self) -> None:
        transform = IsoTransform(zoom=1.35, origin_x=512.0, origin_y=304.0)
        original = Vec3(3.2, -1.4, 2.5)
        screen = iso_project(original, transform)
        restored = iso_unproject(screen[0], screen[1], transform, original.z)
        self.assertAlmostEqual(original.x, restored.x, places=5)
        self.assertAlmostEqual(original.y, restored.y, places=5)
        self.assertAlmostEqual(original.z, restored.z, places=5)


if __name__ == "__main__":
    unittest.main()
