from __future__ import annotations

import unittest

from lightstudio.geometry import RGBColor, SurfaceSample, Vec3
from lightstudio.lighting import LightingEngine
from lightstudio.lights import PointLight, SpotLight, create_preset_light
from lightstudio.objects import BoxObject, PlaneObject
from lightstudio.scene import Scene


class LightingTests(unittest.TestCase):
    def test_point_light_falloff_is_stronger_when_close(self) -> None:
        light = PointLight(position=Vec3(0.0, 0.0, 4.0), intensity=2.0, range=10.0)
        near_sample = SurfaceSample("near", Vec3(0.0, 0.0, 0.0), Vec3(0.0, 0.0, 1.0), RGBColor.white(), 0.3)
        far_sample = SurfaceSample("far", Vec3(3.0, 0.0, 0.0), Vec3(0.0, 0.0, 1.0), RGBColor.white(), 0.3)
        near_value = light.compute_contribution(near_sample).luminance()
        far_value = light.compute_contribution(far_sample).luminance()
        self.assertGreater(near_value, far_value)

    def test_spot_light_cone_rejects_points_outside_outer_angle(self) -> None:
        light = SpotLight(position=Vec3(0.0, 0.0, 4.0), yaw=0.0, pitch=-45.0, inner_angle=12.0, outer_angle=22.0)
        inside = SurfaceSample("inside", Vec3(2.8, 0.0, 1.2), Vec3(0.0, 0.0, 1.0), RGBColor.white(), 0.3)
        outside = SurfaceSample("outside", Vec3(0.0, 3.0, 0.0), Vec3(0.0, 0.0, 1.0), RGBColor.white(), 0.3)
        self.assertGreater(light.compute_contribution(inside).luminance(), 0.0)
        self.assertAlmostEqual(light.compute_contribution(outside).luminance(), 0.0, places=5)

    def test_box_occludes_direct_light(self) -> None:
        scene = Scene(objects=[BoxObject(position=Vec3(0.0, 0.0, 0.0), width=1.5, depth=1.5, height=3.0)], lights=[PointLight(position=Vec3(0.0, 0.0, 4.5), intensity=2.5, range=10.0)])
        engine = LightingEngine()
        sample = SurfaceSample("ground", Vec3(0.0, 0.0, 0.0), Vec3(0.0, 0.0, 1.0), RGBColor.white(), 0.3)
        direct = engine.direct_color(sample, scene.lights, scene.occluders()).luminance()
        self.assertLess(direct, 0.25)

    def test_bounce_emitters_change_when_light_moves(self) -> None:
        scene = Scene(
            objects=[
                PlaneObject(position=Vec3(0.0, 0.0, 0.0), width=6.0, depth=6.0, material=RGBColor(0.5, 0.5, 0.5), reflectivity=0.7),
                BoxObject(position=Vec3(0.0, 0.0, 0.0), width=2.0, depth=2.0, height=2.0),
            ],
            lights=[PointLight(position=Vec3(-2.5, -2.0, 4.0), intensity=2.5, range=10.0)],
        )
        engine = LightingEngine(recompute_interval=0.0)
        engine.ensure_bounce(scene)
        first_total = sum(emitter.intensity for emitter in engine.bounce_emitters)
        scene.lights[0].position.x = 3.0
        scene.lights[0].position.y = 1.5
        scene.mark_dirty()
        engine.ensure_bounce(scene)
        second_total = sum(emitter.intensity for emitter in engine.bounce_emitters)
        self.assertNotAlmostEqual(first_total, second_total, places=4)

    def test_preset_defaults_attach_expected_physical_types(self) -> None:
        self.assertEqual(create_preset_light("key").type_id, "spot_light")
        self.assertEqual(create_preset_light("fill").type_id, "area_light")
        self.assertEqual(create_preset_light("practical").type_id, "point_light")


if __name__ == "__main__":
    unittest.main()
