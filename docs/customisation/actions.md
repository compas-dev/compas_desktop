# Actions

An [Action][compas_desktop.extensions.Action] pairs an ID with a callback that receives the current Viewer. Reuse the ID in menus, on the toolbar, and in calls to `viewer.run_action()`. Use a namespace such as `inspection.` for your own IDs.

## Add a camera command

Use the Viewer's camera operations to switch to the front view and frame the scene.

```python
from compas_desktop import View
from compas_desktop import Viewer


def show_elevation(viewer: Viewer) -> None:
    viewer.set_view(View.FRONT)
    viewer.fit_scene()
```

Register the callback inside your extension's `register(registry)` method.

```python
from compas_desktop.assets import icon_resource
from compas_desktop.extensions import Action

registry.add_action(
    Action(
        "inspection.elevation",
        "Elevation",
        show_elevation,
        icon=icon_resource("front"),
        enabled=lambda viewer: bool(viewer.scene.objects),
        shortcut="Shift+E",
    )
)
```

Use `inspection.elevation` in a [window layout](window-layouts.md#place-the-controls) to add it to a menu or toolbar. With the viewport focused, **Shift+E** invokes the mounted action. Shortcut strings use Qt's portable key sequence format. A mounted action's shortcut also appears beside its menu label.

## Reflect Viewer state

Use `enabled` to make a control available only when its operation applies. The elevation action uses it to check whether the document contains objects. Supply `checked` for a toggle, and return the current state from the Viewer each time the callback runs.

Put any essential preconditions in the operation itself. `viewer.run_action()` invokes the callback directly, including for actions that have no menu or toolbar item. To discover registered actions and their shortcuts in a window that includes the standard UI, open **Help → All Actions…**.

Use public Viewer operations for changes to the camera, selection, and other presentation settings. For a scene edit, send the appropriate command through `viewer.editor.execute()` so the change participates in Undo and Redo. See [Document edits and presentation](../background/architecture.md#document-edits-and-presentation) for the edit flow.

## Choose an icon

Use `icon_resource("front")` or another [bundled icon][compas_desktop.assets.icon_resource]. For your own packaged SVG, pass its resource to `Action.icon`. Use `currentColor` for a symbolic icon that follows the toolbar or menu foreground. Fixed-color artwork keeps its authored colors.
