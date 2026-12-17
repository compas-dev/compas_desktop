---
name: create-compas-viewer-ui
description: Build or extend a COMPAS Desktop Viewer UI using its public extension API. Use when adding custom actions, menus, toolbars, Qt sidebar panels, or an application-owned window layout.
---

# Create a custom COMPAS Desktop UI

Read the repository [agent guide](../../../AGENTS.md) and the [Viewer extension architecture](../../../docs/background/architecture.md#how-an-extension-works). Use the [Customisation guide](../../../docs/customisation/index.md) and its [inspection example](../../../docs/examples/customisation/inspection_viewer.py) as references for app-owned actions, panels, and layouts.

## Choose the layout

- `Viewer(document)` installs the stock UI. `extensions=()` opens a bare viewport. An explicit collection supplies the contributions and layout for that Viewer.
- Let one extension supply the `WindowLayout`. For an app-owned layout, reuse stock contributions such as `register_view_actions()` and `scene_panel()` wherever they fit the request. Register the contributions referenced by the layout. The Viewer resolves their IDs after all extensions run `register(registry)`.

## Add controls

- Give actions and panels unique, namespaced IDs. Expose user-facing actions in the menu and reuse the same IDs for any toolbar buttons and calls to `viewer.run_action()`. Use the action's `enabled` and `checked` callbacks when the control reflects Viewer state.
- Build each sidebar panel through a `Panel` factory that receives the Viewer and returns a Qt widget. Read the active scene, document, and selection through the Viewer. Connect to signals such as `scene_refreshed` and `selection_changed` when the panel needs to follow changes.
- Route undoable scene edits through `viewer.editor` and the existing editor commands. Use the Viewer's public operations for presentation controls such as camera, selection, and appearance.
- In runnable examples, keep scene setup, Viewer construction, and `show()` at the top level. Define functions for needed callbacks, factories, and registration methods. Tests can execute the same script with Viewer startup intercepted, as in [the example test fixture](../../../tests/conftest.py).

## Verify the result

- Check that the layout resolves its action and panel IDs. Exercise a user-facing entry point and verify the resulting Viewer or document state. Use [the extension tests](../../../tests/test_extensions.py) and [the desktop tests](../../../tests/test_desktop.py) as references.
- Use [verify-compas-viewer](../verify-compas-viewer/SKILL.md) for native checks of visible controls. Check the menu, toolbar, and sidebar surfaces affected by the change and exercise undo and redo when an action edits the scene.
