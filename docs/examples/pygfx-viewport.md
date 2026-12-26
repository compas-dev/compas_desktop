# PyGfx Trial Viewport

Install the optional extra and launch the example to orbit, pan, zoom, and select objects in Desktop's usual window. PyGfx renders the faces, strokes, markers, and grid through wgpu. Desktop supplies the camera, picking, and Qt overlays.

```sh {.example-code}
uv sync --locked --extra pygfx
uv run --extra pygfx python docs/examples/pygfx_viewport.py
```

Set `ViewportConfig(backend="pygfx")` in your own script to try it. The default backend is OpenGL.

The trial uses rendercanvas's bitmap presentation to compose the rendered frame with the Qt overlays. This includes a GPU readback per frame. During a resize, the last frame follows the camera's proportions until the GPU supplies a fresh frame. Placement edits rebuild the PyGfx scene, and Gaussian splats and arrowheads are outside the trial's rendering coverage. Lighting, edge depth, and transparency can differ from the OpenGL viewport. Clip PNG export still uses the existing OpenGL export path.

```{.python .example-code}
--8<-- "docs/examples/pygfx_viewport.py"
```
