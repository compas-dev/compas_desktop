# COMPAS Viewer Prototype Agent Guide

## Scope

- Follow the shared Python, typing, naming, class organization, and documentation conventions in the sibling Core checkout's [COMPAS Agent Guide](../compas/AGENTS.md). Apply the Viewer-specific guidance below to this repository. Use Core's workflow for changes made in Core.
- Use the [architecture guide](docs/background/architecture.md) as the Viewer design reference. Core Scene owns items, bindings, hierarchy, and authored visualization settings. The Viewer reads those settings, generates the relevant controls, and presents the scene. Camera, picking, selection, and window layout belong to the Viewer.
- Keep the primary usage path callable from Python scripts in VS Code. Put command-line argument parsing in a separate entry point that calls the same API.

## Python and documentation

- Follow the project's Python 3.12+ and Ruff settings in [pyproject.toml](pyproject.toml), including single-name imports and import ordering. Use `snake_case` for modules, functions, and attributes, `PascalCase` for classes, and the Qt-defined spelling for framework overrides. Name modules after their primary class or responsibility. Maintain explicit `__all__` in package initializers.
- Use precise modern type annotations, `TYPE_CHECKING` for type-only imports, and simple code that preserves existing behavior. Fix a contract at its source when that makes downstream code simpler.
- Document every new or changed function and class in the package and runnable examples, including private helpers. Use NumPy-style Markdown docstrings with a short description, `Parameters` for inputs, `Returns` for returned values, and one or more `Examples` showing meaningful use. Omit parameter types already in the signature and empty sections, including `Returns` for functions that return `None`. Document properties on the getter and leave a blank line before the closing quotes of multiline docstrings.
- Write Python examples with interactive interpreter prompts (`>>>` and `...`). Make examples self-contained doctests wherever practical. For examples that depend on a running GUI, a Qt callback, or an OpenGL context, explain the setup or trigger and use `# doctest: +SKIP` on statements that require that context. Use fenced `sh` blocks for shell commands.

## Checks and skills

- Run focused tests first. Use the locked development environment from `uv sync --locked --group docs`. For Python changes, run `uv run ruff check .`, `uv run ruff format --check .`, `uv run ruff check --select D src docs/examples`, `uv run pyright`, and `uv run pytest`. Run `git diff --check` for every patch. Fix findings instead of bypassing import sorting or relaxing the Ruff configuration.
- Read Core's [docstring skill](../compas/.agents/skills/update-docstrings/SKILL.md) for docstring work and [typing skill](../compas/.agents/skills/update-type-hints/SKILL.md) for annotation work when the sibling checkout is available. The rules above also apply in a standalone Viewer checkout.
- Build the [documentation](docs/background/documentation.md) with `uv run --group docs mkdocs build --strict`. Keep runnable examples under `docs/examples/` and update `mkdocs.yml` navigation when adding or moving pages.
- Use the [Viewer verification skill](.agents/skills/verify-compas-viewer/SKILL.md) when a change affects the Core/Viewer boundary or visible desktop behavior. Report which Core revision and test modes were used, along with any checks that remain unverified.
