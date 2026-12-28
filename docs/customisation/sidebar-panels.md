# Sidebar Panels

A [Panel][compas_desktop.extensions.Panel] is a factory that receives the Viewer and returns a Qt widget. Register the factory once and let the Viewer call it when the layout mounts that panel. The window manages the resulting dock.

## Switch between sidebars

Set `left_sidebar_panels=("app.summary", "app.inventory")` on
[WindowLayout][compas_desktop.extensions.WindowLayout] to share one sidebar
position between registered panels. Give each [Panel][compas_desktop.extensions.Panel]
an `icon`, for example `icon_resource("geometry_graph")`. Desktop opens the
first panel and puts the switcher along the left edge. Clicking the active
icon collapses the sidebar.

An action can call `viewer.window.show_panel("app.inventory")` to reveal its
panel from a menu or shortcut.

## Follow the active selection

To display selected object names, read selection from the Viewer and resolve the GUIDs against the current Core scene.

```python
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from compas_desktop import Viewer


def selection_summary(viewer: Viewer) -> QLabel:
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)

    def update() -> None:
        names = [viewer.scene.object(guid).name for guid in viewer.selected_object_guids]
        label.setText("\n".join(names) if names else "Select an object in the scene.")

    viewer.selection_changed.connect(update)
    viewer.scene_refreshed.connect(update)
    update()
    return label
```

Inside `register(registry)`, add the panel.

```python
registry.add_panel(Panel("inspection.selection", "Selection Summary", selection_summary))
```

Set `left_panel="inspection.selection"` on the window layout to display it. Set `right_panel` for a dock on the other side. To show several custom views in one dock, return a container such as a `QTabWidget` from the factory.

## Keep the panel current

Call the update once when creating the widget. Connect `viewer.selection_changed` to update it when the selected objects change and `viewer.scene_refreshed` to update it after an edit or document replacement. Read `viewer.scene` inside the update callback to follow replacement. For a document item inspector, use `viewer.item_selection_changed` and `viewer.selected_item_guids`.

Use ordinary Qt widget palettes so the panel follows the active [appearance](appearance.md). Parent dialogs to `viewer.window` so they follow the active appearance, including file and color pickers. Route persistent edits through the [document editor](../reference/compas_desktop.editor.md) so the rest of the window updates and the changes can be undone.
