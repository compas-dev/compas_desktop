# Classic Meshes

Open three classic computer graphics models from the Viewer checkout. All three examples run offline. Each script adds a mesh to a scene and sets its occurrence to Z-up.

## Stanford Bunny

Open the full reconstruction with 69,451 triangles. Use **View → Wireframe** to inspect the triangulation, then switch back to **Shaded** to see the surface.

```sh {.example-code}
uv run python docs/examples/stanford_bunny.py
```

```{.python .example-code}
--8<-- "docs/examples/stanford_bunny.py"
```

## Stanford Dragon

Orbit the 47,794-triangle reconstruction to see the head, scales, and curled tail. This is the third resolution from the Stanford archive.

```sh {.example-code}
uv run python docs/examples/stanford_dragon.py
```

```{.python .example-code}
--8<-- "docs/examples/stanford_dragon.py"
```

The Bunny and Dragon come from the Stanford University Computer Graphics Laboratory. The bundled files preserve the original vertex attributes and faces in binary PLY. Stanford permits free redistribution with attribution and reserves commercial use for permission. [Stanford 3D Scanning Repository and data terms](https://aperture.stanford.edu/data/3Dscanrep/)

## Utah Teapot

Inspect the original teapot as a triangle mesh. In the Scene tab, select the teapot and toggle **Show edges** to compare the tessellation with the filled surface.

```sh {.example-code}
uv run python docs/examples/utah_teapot.py
```

```{.python .example-code}
--8<-- "docs/examples/utah_teapot.py"
```

The historic Utah Teapot was developed by Martin Newell at the University of Utah. The bundled OBJ uses the university's triangulation of the original Bézier model. The conversion joins coincident vertices and drops collapsed triangles. [Triangulation source](https://users.cs.utah.edu/~dejohnso/models/models.html) · [Utah Teapot and terms of use](https://graphics.cs.utah.edu/teapot/)
