# First Scene

The tutorial creates an analytic box in Core and places it twice with independent display settings. `SceneDocument` gives the Viewer the scene and its shared item store.

```sh
uv run python docs/examples/first_scene.py
```

1. Open **Scene** and select either box to inspect its own settings. The original placement displays its vertices.
2. Open **Data** and select **Shared box**. Both placements highlight because they use the same data item.
3. Save the scene with **File → Save Document As**. When you reopen the archive, both objects still use the same box data.

```{.python}
--8<-- "docs/examples/first_scene.py"
```
