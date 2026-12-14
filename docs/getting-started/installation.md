# Installation

Use Python 3.12 or newer, `uv`, and a working desktop OpenGL driver. From the Viewer checkout, install the locked environment. `pyproject.toml` uses Core's `initiative/scene-viewer-prototype` branch for its additional Scene APIs. `uv.lock` records the exact COMPAS 3 revision and the resolved packages.

```sh
uv sync --locked
```

To check the Core import, load one of the required scene-object classes and print the Core version and source path.

```sh
uv run --locked python -c 'import compas; from compas.scene import BoxObject; print(compas.__version__, compas.__file__)'
```

Continue with [First Steps](first-steps.md) to start the Viewer. To work on the Viewer and build these pages, see [Development and Documentation](../background/documentation.md).

## Work on Core and the Viewer together

To try uncommitted Core changes from a sibling checkout, put that checkout's `src` directory on the Python import path for one run. Substitute its path if you keep the Core checkout elsewhere.

```sh
PYTHONPATH=../compas/src uv run --no-sync python -m compas_desktop
```
