# Development and Documentation

Use the Python environment described in [Installation](../getting-started/installation.md). From the Viewer checkout, sync the development and documentation groups from `uv.lock`.

```sh
uv sync --locked --group docs
```

## Build and preview

Build the site strictly from the repository root. Use the local server to preview changes while editing.

```sh
uv run --group docs mkdocs build --strict
uv run --group docs mkdocs serve
```

The documentation uses Markdown and MkDocs Material. The reference pages use mkdocstrings to render public API docstrings. Follow the repository's [docstring and API guidelines](https://github.com/compas-dev/compas_desktop/blob/main/AGENTS.md#python-and-documentation). Include working examples in NumPy-style docstrings and update the navigation in `mkdocs.yml` when adding or moving pages. Include runnable scripts from `docs/examples/` using MkDocs snippets.

## Check code and examples

Run the checks from the Viewer checkout.

```sh
uv lock --check
uv run ruff check .
uv run ruff format --check .
uv run ruff check --select D src docs/examples
uv run pyright
uv run pytest
git diff --check
```

The tests use Qt's offscreen platform by default. On a macOS desktop, run `QT_QPA_PLATFORM=cocoa uv run pytest` to verify the visible OpenGL window. GUI-only statements in docstring examples use `# doctest: +SKIP` and describe the context in which to run them.

## Check distributions

```sh
uv build
uv run twine check --strict dist/*.whl dist/*.tar.gz
```

The quality jobs use the Python and desktop matrix in `.github/workflows/build.yml`. The distribution job builds a wheel and source archive, validates their structure with `compas-actions/package`, and installs each artifact in its own environment with the locked runtime dependencies. It checks that the installed package includes its Qt resources and typing marker, and that an external consumer can import and type-check it.

`.github/workflows/docs.yml` runs a strict MkDocs build on pull requests, on pushes to `main` or `c3-upgrade`, and on manual dispatch. Successful pushes to `main` and manual runs on `main` publish the site to [GitHub Pages](https://compas.dev/compas_desktop/).

Both workflows use published `compas-actions` v2 release tags, install from `uv.lock`, and provision Linux EGL and OpenGL explicitly.

Dependabot tracks dependency and action updates. To advance the locked Core initiative revision, run `uv lock --upgrade-package compas`, sync the environment with `uv sync --locked --group docs`, and verify the Viewer against that revision.
