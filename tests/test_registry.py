from __future__ import annotations

import unittest

from lightstudio.extensions import register_example_extensions
from lightstudio.registry import create_default_registry


class RegistryTests(unittest.TestCase):
    def test_default_registry_contains_builtin_types(self) -> None:
        registry = create_default_registry()
        self.assertIn("box", registry.object_types)
        self.assertIn("sphere", registry.object_types)
        self.assertIn("spot_light", registry.light_types)

    def test_extension_registration_adds_custom_object(self) -> None:
        registry = create_default_registry()
        register_example_extensions(registry)
        column = registry.create_object("column")
        self.assertEqual(column.type_id, "column")
        self.assertEqual(column.name, "Column")


if __name__ == "__main__":
    unittest.main()
