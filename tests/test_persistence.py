from __future__ import annotations

import json
from pathlib import Path
import unittest

from lightstudio.persistence import load_scene, save_scene, scene_to_data
from lightstudio.registry import create_default_registry
from lightstudio.scene import build_demo_scene


class PersistenceTests(unittest.TestCase):
    def test_scene_round_trip_preserves_counts(self) -> None:
        scene = build_demo_scene()
        registry = create_default_registry()
        path = Path("test_scene_roundtrip.json")
        try:
            save_scene(scene, str(path))
            result = load_scene(str(path), registry)
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(len(scene.objects), len(result.scene.objects))
        self.assertEqual(len(scene.lights), len(result.scene.lights))
        self.assertFalse(result.warnings)

    def test_unknown_types_produce_warnings_without_crashing(self) -> None:
        registry = create_default_registry()
        payload = scene_to_data(build_demo_scene())
        payload["objects"].append({"type": "mystery_prop", "id": "unknown-1"})
        payload["lights"].append({"type": "laser", "id": "unknown-2"})
        path = Path("test_scene_unknown.json")
        try:
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = load_scene(str(path), registry)
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(2, len(result.warnings))
        self.assertEqual(len(build_demo_scene().objects), len(result.scene.objects))
        self.assertEqual(len(build_demo_scene().lights), len(result.scene.lights))


if __name__ == "__main__":
    unittest.main()
