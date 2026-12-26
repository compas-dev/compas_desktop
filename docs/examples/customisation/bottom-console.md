# Bottom console

Mount the standard Python console with `WindowLayout.bottom_panel` to place it below the viewport and keep the sidebar at full height. This example opens with the console visible. **View → Python Console** toggles it. Enter `len(viewer.scene.objects)` to inspect the active scene, or `viewer.fit_scene()` to frame it. The console executes Python in the Viewer process, with `viewer` available in its namespace.

```sh {.example-code}
uv run python docs/examples/customisation/bottom_console.py
```

```{.python .example-code}
--8<-- "docs/examples/customisation/bottom_console.py"
```
