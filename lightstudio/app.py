from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

import pygame

from .editable import EditableField, adjust_field_value, format_field_value
from .extensions import register_example_extensions
from .geometry import IsoTransform, Vec3, iso_unproject
from .lighting import LightingEngine
from .lights import BaseLight, create_preset_light
from .objects import BoxObject, PlaneObject, SceneObject, SphereObject, TargetMarkerObject, WallObject
from .persistence import load_scene, save_scene
from .registry import SceneRegistry, create_default_registry
from .render import SceneRenderer, ViewportRenderResult
from .scene import Scene, build_demo_scene


@dataclass
class Button:
    label: str
    action: str
    rect: pygame.Rect


@dataclass
class FieldButtons:
    field: EditableField
    minus_rect: pygame.Rect
    plus_rect: pygame.Rect


class LightStudioApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("LightStudio Simulator")
        self.screen = pygame.display.set_mode((1480, 900), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.registry = create_default_registry()
        register_example_extensions(self.registry)
        self.scene: Scene = build_demo_scene()
        self.scene.mark_dirty()
        self.lighting = LightingEngine()
        self.title_font = pygame.font.SysFont("Segoe UI", 24, bold=True)
        self.body_font = pygame.font.SysFont("Segoe UI", 18)
        self.tiny_font = pygame.font.SysFont("Consolas", 14)
        self.renderer = SceneRenderer(self.title_font, self.body_font, self.tiny_font)
        self.running = True
        self.dragging_id: str | None = None
        self.drag_offset = Vec3()
        self.viewport_result = ViewportRenderResult(IsoTransform())
        self.palette_buttons: list[Button] = []
        self.inspector_fields: list[FieldButtons] = []
        self.status_message = "Loaded demo scene."
        self.last_layout: tuple[pygame.Rect, pygame.Rect, pygame.Rect, pygame.Rect] | None = None

    def run(self) -> None:
        while self.running:
            self._handle_events()
            self._draw()
            pygame.display.flip()
            self.clock.tick(60)
        pygame.quit()

    def _draw(self) -> None:
        width, height = self.screen.get_size()
        left_rect = pygame.Rect(0, 0, 220, height)
        right_rect = pygame.Rect(width - 310, 0, 310, height)
        status_rect = pygame.Rect(left_rect.width, height - 36, width - left_rect.width - right_rect.width, 36)
        viewport_rect = pygame.Rect(left_rect.width, 0, width - left_rect.width - right_rect.width, height - status_rect.height)
        self.last_layout = (left_rect, right_rect, viewport_rect, status_rect)

        self.screen.fill((12, 14, 18))
        self._draw_palette(left_rect)
        self.viewport_result = self.renderer.draw(self.screen, viewport_rect, self.scene, self.lighting)
        self._draw_inspector(right_rect)
        self._draw_status(status_rect)

    def _draw_palette(self, rect: pygame.Rect) -> None:
        pygame.draw.rect(self.screen, (24, 27, 34), rect)
        pygame.draw.line(self.screen, (46, 52, 60), (rect.right - 1, rect.top), (rect.right - 1, rect.bottom), 1)
        title = self.title_font.render("Add To Scene", True, (240, 242, 246))
        self.screen.blit(title, (rect.x + 16, rect.y + 16))
        caption = self.tiny_font.render("Primitives and studio light presets", True, (155, 160, 168))
        self.screen.blit(caption, (rect.x + 16, rect.y + 50))

        entries = [
            ("Box", "add:box"),
            ("Sphere", "add:sphere"),
            ("Plane", "add:plane"),
            ("Wall", "add:wall"),
            ("Target", "add:target"),
            ("Column", "add:column"),
            ("Key Light", "light:key"),
            ("Fill Light", "light:fill"),
            ("Accent Light", "light:accent"),
            ("Back Light", "light:back"),
            ("Practical", "light:practical"),
        ]
        self.palette_buttons = []
        button_y = rect.y + 90
        for label, action in entries:
            button_rect = pygame.Rect(rect.x + 16, button_y, rect.width - 32, 36)
            self._draw_button(button_rect, label, (45, 51, 61), (219, 223, 230))
            self.palette_buttons.append(Button(label, action, button_rect))
            button_y += 44

        notes = [
            "Viewport controls:",
            "Drag selected item to place it anywhere.",
            "Mouse wheel zooms.",
            "R rotates. PageUp/PageDown change elevation.",
            "Ctrl+S and Ctrl+O save and load JSON scenes.",
        ]
        y_value = rect.bottom - 134
        for index, line in enumerate(notes):
            color = (214, 219, 226) if index == 0 else (156, 162, 170)
            font = self.body_font if index == 0 else self.tiny_font
            self.screen.blit(font.render(line, True, color), (rect.x + 16, y_value))
            y_value += 24

    def _draw_button(self, rect: pygame.Rect, label: str, fill_color: tuple[int, int, int], text_color: tuple[int, int, int]) -> None:
        pygame.draw.rect(self.screen, fill_color, rect, border_radius=8)
        pygame.draw.rect(self.screen, (68, 74, 84), rect, 1, border_radius=8)
        text = self.body_font.render(label, True, text_color)
        self.screen.blit(text, (rect.x + 12, rect.y + 8))

    def _draw_inspector(self, rect: pygame.Rect) -> None:
        pygame.draw.rect(self.screen, (23, 25, 31), rect)
        pygame.draw.line(self.screen, (46, 52, 60), (rect.x, rect.top), (rect.x, rect.bottom), 1)
        title = self.title_font.render("Inspector", True, (240, 242, 246))
        self.screen.blit(title, (rect.x + 16, rect.y + 16))
        self.inspector_fields = []
        entity = self.scene.get_entity(self.scene.selected_id)
        if entity is None:
            empty = self.body_font.render("Nothing selected", True, (162, 167, 174))
            self.screen.blit(empty, (rect.x + 16, rect.y + 62))
            return
        name_text = self.body_font.render(getattr(entity, "name", entity.__class__.__name__), True, (255, 214, 102))
        type_text = self.tiny_font.render(entity.__class__.__name__, True, (162, 167, 174))
        self.screen.blit(name_text, (rect.x + 16, rect.y + 62))
        self.screen.blit(type_text, (rect.x + 16, rect.y + 90))

        y_value = rect.y + 126
        for field in entity.editable_fields():
            if y_value + 28 > rect.bottom - 50:
                break
            label = self.tiny_font.render(field.label, True, (198, 202, 208))
            value = self.tiny_font.render(format_field_value(entity, field), True, (243, 245, 248))
            minus_rect = pygame.Rect(rect.x + rect.width - 92, y_value - 2, 28, 24)
            plus_rect = pygame.Rect(rect.x + rect.width - 44, y_value - 2, 28, 24)
            pygame.draw.rect(self.screen, (52, 58, 68), minus_rect, border_radius=6)
            pygame.draw.rect(self.screen, (52, 58, 68), plus_rect, border_radius=6)
            self.screen.blit(label, (rect.x + 16, y_value))
            self.screen.blit(value, (rect.x + 118, y_value))
            self.screen.blit(self.body_font.render("-", True, (235, 237, 240)), (minus_rect.x + 9, minus_rect.y - 2))
            self.screen.blit(self.body_font.render("+", True, (235, 237, 240)), (plus_rect.x + 7, plus_rect.y - 4))
            self.inspector_fields.append(FieldButtons(field, minus_rect, plus_rect))
            y_value += 28

    def _draw_status(self, rect: pygame.Rect) -> None:
        pygame.draw.rect(self.screen, (18, 20, 25), rect)
        pygame.draw.line(self.screen, (46, 52, 60), (rect.left, rect.top), (rect.right, rect.top), 1)
        status = self.tiny_font.render(self.status_message, True, (226, 230, 236))
        self.screen.blit(status, (rect.x + 12, rect.y + 10))
        if self.scene.ui.last_warnings:
            warn = self.tiny_font.render(self.scene.ui.last_warnings[-1], True, (255, 190, 111))
            self.screen.blit(warn, (rect.x + 520, rect.y + 10))

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.VIDEORESIZE:
                self.screen = pygame.display.set_mode(event.size, pygame.RESIZABLE)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                self._on_mouse_down(event)
            elif event.type == pygame.MOUSEBUTTONUP:
                self.dragging_id = None
            elif event.type == pygame.MOUSEMOTION and self.dragging_id:
                self._on_mouse_drag(event.pos)
            elif event.type == pygame.MOUSEWHEEL:
                self._on_mouse_wheel(event)
            elif event.type == pygame.KEYDOWN:
                self._on_key_down(event)

    def _on_mouse_down(self, event: pygame.event.Event) -> None:
        if self.last_layout is None:
            return
        left_rect, right_rect, viewport_rect, _ = self.last_layout
        point = event.pos
        if event.button == 1:
            for button in self.palette_buttons:
                if button.rect.collidepoint(point):
                    self._handle_palette_action(button.action)
                    return
            for field_buttons in self.inspector_fields:
                entity = self.scene.get_entity(self.scene.selected_id)
                if entity is None:
                    break
                if field_buttons.minus_rect.collidepoint(point):
                    adjust_field_value(entity, field_buttons.field, -1)
                    self.scene.mark_dirty()
                    self.status_message = f"Adjusted {field_buttons.field.label.lower()}."
                    return
                if field_buttons.plus_rect.collidepoint(point):
                    adjust_field_value(entity, field_buttons.field, 1)
                    self.scene.mark_dirty()
                    self.status_message = f"Adjusted {field_buttons.field.label.lower()}."
                    return
            if viewport_rect.collidepoint(point):
                hit = next((shape for shape in self.viewport_result.hits if shape.contains(point)), None)
                if hit is None:
                    self.scene.selected_id = None
                    return
                self.scene.selected_id = hit.entity_id
                self.dragging_id = hit.entity_id
                entity = self.scene.get_entity(hit.entity_id)
                if entity is not None:
                    drag_world = self._screen_to_world(point, entity.position.z)
                    self.drag_offset = entity.position - drag_world
                    self.status_message = f"Selected {entity.name}."
        elif event.button == 3 and viewport_rect.collidepoint(point):
            self.scene.selected_id = None

    def _on_mouse_drag(self, point: tuple[int, int]) -> None:
        entity = self.scene.get_entity(self.dragging_id)
        if entity is None:
            return
        world = self._screen_to_world(point, entity.position.z)
        entity.position.x = world.x + self.drag_offset.x
        entity.position.y = world.y + self.drag_offset.y
        self.scene.mark_dirty()
        self.status_message = f"Moved {entity.name}."

    def _on_mouse_wheel(self, event: pygame.event.Event) -> None:
        self.scene.camera.zoom = max(0.45, min(2.8, self.scene.camera.zoom + event.y * 0.08))
        self.status_message = f"Zoom {self.scene.camera.zoom:.2f}x"

    def _on_key_down(self, event: pygame.event.Event) -> None:
        mods = pygame.key.get_mods()
        ctrl = bool(mods & pygame.KMOD_CTRL)
        shift = bool(mods & pygame.KMOD_SHIFT)
        if ctrl and event.key == pygame.K_s:
            self._save_scene()
            return
        if ctrl and event.key == pygame.K_o:
            self._load_scene()
            return
        entity = self.scene.get_entity(self.scene.selected_id)
        if event.key == pygame.K_ESCAPE:
            self.scene.selected_id = None
            return
        if entity is None:
            return
        if event.key == pygame.K_DELETE:
            self.scene.remove_entity(entity.entity_id)
            self.status_message = "Deleted selected item."
            return
        if event.key == pygame.K_r:
            entity.yaw += -15.0 if shift else 15.0
            self.scene.mark_dirty()
            self.status_message = f"Rotated {entity.name}."
            return
        if event.key == pygame.K_PAGEUP:
            entity.position.z += 0.25
            self.scene.mark_dirty()
            self.status_message = f"Raised {entity.name}."
            return
        if event.key == pygame.K_PAGEDOWN:
            entity.position.z = max(0.0, entity.position.z - 0.25)
            self.scene.mark_dirty()
            self.status_message = f"Lowered {entity.name}."
            return
        step = 0.25
        if event.key == pygame.K_LEFT:
            entity.position.x -= step
            self.scene.mark_dirty()
        elif event.key == pygame.K_RIGHT:
            entity.position.x += step
            self.scene.mark_dirty()
        elif event.key == pygame.K_UP:
            entity.position.y -= step
            self.scene.mark_dirty()
        elif event.key == pygame.K_DOWN:
            entity.position.y += step
            self.scene.mark_dirty()

    def _screen_to_world(self, point: tuple[int, int], z_height: float) -> Vec3:
        return iso_unproject(point[0], point[1], self.viewport_result.transform, z_height)

    def _handle_palette_action(self, action: str) -> None:
        center = Vec3(0.0, 0.0, 0.0)
        if self.scene.selected_id:
            selected = self.scene.get_entity(self.scene.selected_id)
            if selected is not None:
                center = selected.position.copy()
                center.x += 1.0
                center.y += 0.7
        if action.startswith("add:"):
            object_type = action.split(":", 1)[1]
            obj = self._create_object(object_type, center)
            self.scene.add_object(obj)
            self.status_message = f"Added {obj.name}."
        elif action.startswith("light:"):
            preset = action.split(":", 1)[1]
            light = create_preset_light(preset, Vec3(center.x, center.y, 3.5))
            self.scene.add_light(light)
            self.status_message = f"Added {preset} light."

    def _create_object(self, type_name: str, position: Vec3) -> SceneObject:
        if type_name == "box":
            return BoxObject(position=position.copy())
        if type_name == "sphere":
            return SphereObject(position=position.copy())
        if type_name == "plane":
            return PlaneObject(position=position.copy(), width=5.0, depth=5.0)
        if type_name == "wall":
            return WallObject(position=position.copy())
        if type_name == "target":
            return TargetMarkerObject(position=position.copy())
        if type_name == "column":
            return self.registry.create_object("column", position=position.copy())
        raise KeyError(type_name)

    def _save_scene(self) -> None:
        path = self._choose_json_path(save=True) or self.scene.ui.save_path
        if not path:
            self.status_message = "Save cancelled."
            return
        save_scene(self.scene, path)
        self.scene.ui.save_path = path
        self.status_message = f"Saved scene to {Path(path).name}."

    def _load_scene(self) -> None:
        path = self._choose_json_path(save=False) or self.scene.ui.save_path
        if not path or not Path(path).exists():
            self.status_message = "Load cancelled."
            return
        result = load_scene(path, self.registry)
        self.scene = result.scene
        self.scene.ui.save_path = path
        self.status_message = f"Loaded {Path(path).name}."

    def _choose_json_path(self, save: bool) -> str | None:
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            initial_dir = os.getcwd()
            if save:
                path = filedialog.asksaveasfilename(
                    parent=root,
                    defaultextension=".json",
                    filetypes=[("JSON scene", "*.json")],
                    initialdir=initial_dir,
                    initialfile=Path(self.scene.ui.save_path).name,
                    title="Save scene",
                )
            else:
                path = filedialog.askopenfilename(
                    parent=root,
                    defaultextension=".json",
                    filetypes=[("JSON scene", "*.json")],
                    initialdir=initial_dir,
                    title="Load scene",
                )
            root.destroy()
            return path or None
        except Exception:
            fallback = os.path.join(os.getcwd(), "scene.json")
            return fallback if save else (fallback if os.path.exists(fallback) else None)


def main() -> None:
    LightStudioApp().run()
