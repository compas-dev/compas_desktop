# Actions

An [Action][compas_desktop.extensions.Action] pairs an ID with a callback that receives the current Viewer. Reuse the ID in menus, on the toolbar, and in calls to `viewer.run_action()`. Use a namespace such as `inspection.` for your own IDs.

## Add a camera command

The [inspection Viewer](window-layouts.md#run-the-inspection-viewer) uses public camera operations to switch views and frame the scene.

```{.python .example-code}
--8<-- "docs/examples/customisation/inspection_viewer.py:elevation"
```

Register the callback inside your extension's `register(registry)` method.

```{.python .example-code}
--8<-- "docs/examples/customisation/inspection_viewer.py:action"
```

The layout mounts the same action as **View → Elevation** and as a toolbar button. With the viewport focused, **Shift+E** invokes it. Shortcut strings use Qt's portable key sequence format. A mounted action's shortcut also appears beside its menu label.

## Reflect Viewer state

Use `enabled` to make a control available only when its operation applies. The elevation action uses it to check whether the document contains objects. Supply `checked` for a toggle, and return the current state from the Viewer each time the callback runs.

Put any essential preconditions in the operation itself. `viewer.run_action()` invokes the callback directly, including for actions that have no menu or toolbar item. To discover registered actions and their shortcuts in a window that includes the standard UI, open **Help → All Actions…**.

Use public Viewer operations for changes to the camera, selection, and other presentation settings. For a scene edit, send the appropriate command through `viewer.editor.execute()` so the change participates in Undo and Redo. See [Document edits and presentation](../background/architecture.md#document-edits-and-presentation) for the edit flow.

## Choose an icon

Use `icon_resource("front")` or another [bundled icon][compas_desktop.assets.icon_resource]. For your own packaged SVG, pass its resource to `Action.icon`. Use `currentColor` for a symbolic icon that follows the toolbar or menu foreground. Fixed-color artwork keeps its authored colors.
