# COMPAS Desktop

An extensible desktop Viewer for inspecting, editing, and saving COMPAS scenes. The standard interface provides scene and data inspectors, object settings, and a viewport. Python extensions can supply their own layouts, actions, panels, and renderers.

## Run the Viewer

Use Python 3.12 or newer and `uv`. From the Viewer checkout, sync the locked environment and start the Viewer. The lock uses COMPAS 3 from Core's `initiative/scene-viewer-prototype` branch for the Scene APIs the Viewer needs.

```sh
uv sync --locked
uv run python -m compas_desktop
```

See [Installation](docs/getting-started/installation.md), [First Steps](docs/getting-started/first-steps.md), and the [example scripts](docs/examples/index.md).

## Documentation

Read the [user guide and API reference](docs/index.md), the [Customisation guide](docs/customisation/index.md), or the [architecture guide](docs/background/architecture.md) and [diagrams](docs/background/viewer-diagrams.md).

```sh
uv sync --locked --group docs
uv run --group docs mkdocs build --strict
uv run --group docs mkdocs serve
```

See [Development and Documentation](docs/background/documentation.md) for the code checks and documentation conventions.
