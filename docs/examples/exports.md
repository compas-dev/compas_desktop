# Exports

Export a scene when the recipient needs its placements or visible geometry. Export the data inventory when they need the underlying items. The script writes three files and prints their directory.

```sh {.example-code}
uv run python docs/examples/exports.py
```

![Viewer with the exported left box selected and the right box beside it](images/exports.png)

| File | Contents |
| --- | --- |
| `survey.json` | Both scene placements and their bound box data. |
| `left-box.gltf` | The selected left box as renderable geometry. |
| `items.json` | The shared box and the unplaced spare point as COMPAS data. |

In the Viewer, the left box remains selected. Select the right box and try **Scene → Export Selected** to export the other placement.

```{.python .example-code}
--8<-- "docs/examples/exports.py"
```
