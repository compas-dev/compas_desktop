# Changelog

## Unreleased

### Added

- Organize annotations in collapsible groups with group visibility and undoable membership changes when using a Core revision with annotation groups.

- Display saved text, arrows, and dimensions with an Annotations tab and an undoable fixed-distance dimension tool.

- MkDocs documentation, generated API reference pages, and an executable first-scene tutorial.
- CI checks for lint, typing, tests, strict documentation, and installed distributions.
- A `py.typed` marker for installed-package type checking.

### Changed

- Renamed the distribution and Python package to COMPAS Desktop. Launch it with `python -m compas_desktop`.

- Desktop discovers drawing handlers through the COMPAS scene-operation registry. Custom drawing handlers now register with `register_scene_operations()`.

- Package dependencies pin the exact Core initiative revision. The `uv` lock records the development and documentation environment.
- Runnable examples live alongside their guides under `docs/examples/`.
