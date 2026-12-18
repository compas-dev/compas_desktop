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

## Benchmark viewport performance

Run each workload in a separate process in a native desktop session. Keep the viewport and display settings comparable between runs. The stock Viewer opens with the sidebar visible and the grid hidden.

```sh
uv run python benchmarks/viewport.py mesh-faces > mesh-faces.json
uv run python benchmarks/viewport.py shared-faces > shared-faces.json
uv run python benchmarks/viewport.py shared-edges > shared-edges.json
uv run python benchmarks/viewport.py unique-edges > unique-edges.json
```

The mesh workload has 500,000 triangles. The collection workloads have 5,000 boxes and 60,000 triangles each. The shared cases place one Core Box repeatedly. The unique case gives each box a distinct width and its own Core item. Use `--help` for controls over workload size, window size, multisampling, and the number of trials.

Use `--window-fraction` to vary the selection size. The default of `0.1` extends the rectangle from its center by 10% of the viewport width and height in each direction. The report records how many occurrences each rectangle selects.

The report measures CPU time spent submitting frames during orbit and after placement edits. These measurements use the normal viewport paint path and exclude presentation and framebuffer readback. Placement edit, click, and rectangle-selection timings measure synchronous work in the Viewer, including sidebar updates. Rectangle timing starts at release. The report also records scene construction, CPU drawing preparation, upload submission, CPU selection queries, and draw calls in a separate diagnostic frame. Upload bytes count full and partial buffer transfers submitted through `glBufferData` and `glBufferSubData`. Peak process memory measures system RAM on macOS and Linux.

Each timed operation records its sample count, raw timings, p50, and p95. The p50 is the median. The p95 is the duration that about 95% of observations finish within. Compare both to see whether a change improves typical response, slow interactions, or both. Repeat startup measurements in fresh processes when comparing cold loads.

The initial Apple M1 Max baseline is in `benchmarks/baselines/macos-m1-max-948c066.json`. Reproduce its sample counts with `--trials 20 --edits 3` for each workload.

## Check distributions

```sh
uv build
uv run twine check --strict dist/*.whl dist/*.tar.gz
```

The quality jobs use the Python and desktop matrix in `.github/workflows/build.yml`. The distribution job builds a wheel and source archive, validates their structure with `compas-actions/package`, and installs each artifact in its own environment with the locked runtime dependencies. It checks that the installed package includes its Qt resources and typing marker, and that an external consumer can import and type-check it.

`.github/workflows/docs.yml` runs a strict MkDocs build on pull requests, on pushes to `main` or `c3-upgrade`, and on manual dispatch. Successful pushes to `main` and manual runs on `main` publish the site to [GitHub Pages](https://compas.dev/compas_desktop/).

Both workflows use published `compas-actions` v2 release tags, install from `uv.lock`, and provision Linux EGL and OpenGL explicitly.

Dependabot tracks dependency and action updates. To advance the locked Core initiative revision, run `uv lock --upgrade-package compas`, sync the environment with `uv sync --locked --group docs`, and verify the Viewer against that revision.
