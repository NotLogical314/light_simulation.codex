# LightStudio Simulator

Interactive pseudo-3D studio lighting sandbox built with Python and `pygame-ce`.

## Features

- Isometric editor with draggable objects and lights
- Built-in primitives: box, sphere, plane, wall, target marker
- Studio light presets: key, fill, accent, back, practical
- Real-time direct lighting with simple occlusion
- Approximate one-bounce indirect lighting
- JSON scene save/load
- Programmable registry for custom object and light subclasses

## Install

```powershell
python -m pip install pygame-ce
```

If you prefer to keep dependencies local to the project, install into `.deps`:

```powershell
python -m pip install pygame-ce --target .deps
```

## Run

```powershell
python main.py
```

## Controls

- Left click: select object or light
- Drag: move selected item on the X/Y plane
- Mouse wheel: zoom
- `R`: rotate selected item by 15 degrees
- `Shift+R`: rotate selected item by -15 degrees
- `PageUp` / `PageDown`: raise or lower selected item
- Arrow keys: nudge selected item on the floor plane
- `Delete`: remove selected item
- `Ctrl+S`: save scene JSON
- `Ctrl+O`: load scene JSON
- `Esc`: clear selection

## Extending

Register custom primitives or light types with `SceneRegistry`. An example custom object is included in `lightstudio/extensions.py`.
