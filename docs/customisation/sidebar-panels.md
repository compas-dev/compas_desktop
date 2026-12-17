# Sidebar Panels

A [Panel][compas_desktop.extensions.Panel] is a factory that receives the Viewer and returns a Qt widget. Register the factory once and let the Viewer call it when the layout mounts that panel. The window manages the resulting dock.

## Follow the active selection

The [inspection Viewer](window-layouts.md#run-the-inspection-viewer) uses a label to display selected object names. It reads selection from the Viewer and resolves the GUIDs against the current Core scene.

```{.python .example-code}
--8<-- "docs/examples/customisation/inspection_viewer.py:selection"
```

Inside `register(registry)`, add the panel.

```python
registry.add_panel(Panel("inspection.selection", "Selection Summary", selection_summary))
```

Set `left_panel="inspection.selection"` on the window layout to display it. Set `right_panel` for a dock on the other side. To show several custom views in one dock, return a container such as a `QTabWidget` from the factory.

## Keep the panel current

Call the update once when creating the widget. Connect `viewer.selection_changed` to update it when the selected objects change and `viewer.scene_refreshed` to update it after an edit or document replacement. Read `viewer.scene` inside the update callback to follow replacement. For a document item inspector, use `viewer.item_selection_changed` and `viewer.selected_item_guids`.

Use ordinary Qt widget palettes so the panel follows the active [appearance](appearance.md). Parent dialogs to `viewer.window`. Route persistent edits through the [document editor](../reference/compas_desktop.editor.md) so the rest of the window updates and the changes can be undone.
