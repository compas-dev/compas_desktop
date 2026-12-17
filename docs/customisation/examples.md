# Customisation Examples

Run these scripts from the COMPAS Desktop checkout after [installation](../getting-started/installation.md). Each script builds its own scene and opens a Viewer.

## Bare viewport

Pass `extensions=()` to show just the viewport. Mouse navigation, keyboard view presets, and picking remain available.

```sh {.example-code}
uv run python docs/examples/customisation/bare_viewport.py
```

```{.python .example-code}
--8<-- "docs/examples/customisation/bare_viewport.py"
```

## Scene-only sidebar

Register `scene_panel()` on its own to keep the Scene tree and Object Settings on the right. Select either box to inspect its properties. See [Sidebar Panels](sidebar-panels.md) for building your own panel.

```sh {.example-code}
uv run python docs/examples/customisation/scene_sidebar.py
```

```{.python .example-code}
--8<-- "docs/examples/customisation/scene_sidebar.py"
```

## Bottom console

Add a Qt dock below the viewport and use `setCorner()` to give the sidebar the full window height. The output and input share the Viewer palette's base color, and the input shows a muted hint until you type. Use the title bar icons to float, dock, or close the console. Enter `len(viewer.scene.objects)` to inspect the active scene, or `viewer.fit_scene()` to frame it. The console executes Python in the Viewer process, with `viewer` available in its namespace.

```sh {.example-code}
uv run python docs/examples/customisation/bottom_console.py
```

```{.python .example-code}
--8<-- "docs/examples/customisation/bottom_console.py"
```

## Floating action buttons

Place **Top View** and **Fit Scene** over the upper-right corner of a bare viewport. A Qt layout keeps the buttons in place when the window resizes. Clicking or dragging elsewhere still goes to the viewport.

```sh {.example-code}
uv run python docs/examples/customisation/floating_actions.py
```

```{.python .example-code}
--8<-- "docs/examples/customisation/floating_actions.py"
```

## Mesh colormap and color scale

Store a scalar on each vertex and pass its attribute name to `viewer.color_mesh_vertices()`. The mesh and the overlay share the same palette and fixed range of 20–80 °C. **Flat Color** displays the mapped colors without lighting, and mouse input passes through the legend. See [Mesh colormaps](../getting-started/display-settings.md#mesh-colormaps) to compute values with a callable.

```sh {.example-code}
uv run python docs/examples/customisation/mesh_colormap.py
```

![A mesh colored by temperature with a color scale in the lower-right corner](images/mesh-colormap.png)

```{.python .example-code}
--8<-- "docs/examples/customisation/mesh_colormap.py"
```

## Additional menu

Append an **Inspection** menu to the standard window with Qt. Its entries call the same registered commands as **View → Top** and **View → Fit Scene**. See [Actions](actions.md) to define a new command.

```sh {.example-code}
uv run python docs/examples/customisation/additional_menu.py
```

```{.python .example-code}
--8<-- "docs/examples/customisation/additional_menu.py"
```
