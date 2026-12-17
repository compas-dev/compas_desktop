# Bottom console

Add a Qt dock below the viewport and use `setCorner()` to give the sidebar the full window height. The output and input share the Viewer palette's base color, and the input shows a muted hint until you type. Use the title bar icons to float, dock, or close the console. Enter `len(viewer.scene.objects)` to inspect the active scene, or `viewer.fit_scene()` to frame it. The console executes Python in the Viewer process, with `viewer` available in its namespace.

```sh {.example-code}
uv run python docs/examples/customisation/bottom_console.py
```

```{.python .example-code}
--8<-- "docs/examples/customisation/bottom_console.py"
```
