# Mesh colormap and color scale

Store a scalar on each vertex and pass its attribute name to `viewer.color_mesh_vertices()`. The mesh and the overlay share the same palette and fixed range of 20–80 °C. **Flat Color** displays the mapped colors without lighting, and mouse input passes through the legend. See [Mesh colormaps](../../getting-started/display-settings.md#mesh-colormaps) to compute values with a callable.

```sh {.example-code}
uv run python docs/examples/customisation/mesh_colormap.py
```

![A mesh colored by temperature with a color scale in the lower-right corner](../../customisation/images/mesh-colormap.png)

```{.python .example-code}
--8<-- "docs/examples/customisation/mesh_colormap.py"
```
