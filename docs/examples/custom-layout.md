# Custom Layout

The masonry example uses shared block geometry, a custom inventory panel, and a **Wall Elevation** action. Its extension registers the menu, toolbar, and sidebar layout and reuses the standard **Fit Scene** action.

```sh
uv run python docs/examples/masonry_viewer.py
```

Read [How an extension works](../background/architecture.md#how-an-extension-works) for the roles of the extension, registry, and layout.

```{.python}
--8<-- "docs/examples/masonry_viewer.py"
```
