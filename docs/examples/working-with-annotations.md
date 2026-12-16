# Working with Annotations

Use `scene.add_annotation()` to add a text label, an arrow, or a dimension. A fixed dimension measures world points. An associative dimension measures components of scene objects and follows them when they move.

```sh {.example-code}
uv run python docs/examples/annotations.py
```

![Top view of Panel A with an arrow and two dimensions beside the Annotations tree](images/working-with-annotations.png)

Select a row in **Annotations** to highlight the annotation and edit its settings. In **Scene**, move **Right corner** along X to see the associative width update. The fixed height uses its original world points. Core revisions with annotation-group support also show **Panel notes** and **Dimensions** groups.

```{.python .example-code}
--8<-- "docs/examples/annotations.py"
```
