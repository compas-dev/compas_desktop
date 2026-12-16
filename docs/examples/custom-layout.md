# Custom UI

Build a masonry Viewer with a **Wall** menu, toolbar, and inventory panel.

```sh {.example-code}
uv run python docs/examples/masonry_viewer.py
```

![Masonry Viewer in elevation with its custom toolbar and Wall Inventory panel](images/custom-layout.png)

Choose **Wall → Wall Elevation** or click its toolbar icon. Both controls run the same action and frame the wall from the front. The left panel shows the number of blocks.

`MasonryExtension` registers the **Wall Elevation** action and the inventory panel. `MasonryUI` places them and reuses the standard **Fit Scene** action. The script then builds a wall with shared block geometry and opens the Viewer. See [How an extension works](../background/architecture.md#how-an-extension-works) for the roles of the extension, registry, and layout.

```{.python .example-code}
--8<-- "docs/examples/masonry_viewer.py"
```
