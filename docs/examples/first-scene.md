# Working with Scene Objects

Each call to `scene.add()` creates a scene object with its own name, placement, and display settings. This example adds the same analytic box twice and moves the second placement along X.

```sh {.example-code}
uv run python docs/examples/first_scene.py
```

![Two box placements with the original selected and its scene settings open](images/first-scene.png)

In **Scene**, select either box to inspect its settings. The original placement displays its vertices. Edit its **Translation** or **Base color** in the settings below the tree to see how placement and presentation apply to one scene object.

```{.python .example-code}
--8<-- "docs/examples/first_scene.py"
```
