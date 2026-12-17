# Window Layouts

Choose a profile when you construct a [Viewer][compas_desktop.Viewer].

| Construction | Window |
| --- | --- |
| `Viewer(document)` | The standard menus, navigation toolbar, and tabbed sidebar. |
| `Viewer(document, extensions=())` | The bare viewport with camera navigation and picking. |
| `Viewer(document, extensions=(InspectionUI(),))` | The controls registered and placed by the supplied extensions. |

Each extension implements `register(registry)`. Register actions and panels by ID. One extension supplies the [WindowLayout][compas_desktop.extensions.WindowLayout] using those IDs. Registration finishes before the Viewer resolves the layout, so one extension can place controls registered by another. Each Viewer has its own registry.

## Run the inspection Viewer

The example places a custom Selection Summary on the left, the standard Scene panel on the right, and two commands in the View menu and toolbar.

```sh {.example-code}
uv run python docs/examples/customisation/inspection_viewer.py
```

Choose **View → Elevation** to switch to the front view. Select a box in the viewport or the Scene tree to see its name on the left. [Complete Python script](../examples/customisation/inspection_viewer.py)

![Inspection Viewer with the selected object named in the custom left panel and highlighted in the standard Scene panel on the right](images/inspection-viewer.png)

## Place the controls

The layout below uses `Menu` for menu order and `toolbar` for toolbar order. Inside a menu, `None` inserts a divider and a nested `Menu` creates a submenu. Place one panel on each side with `left_panel` and `right_panel`. Leave a side unset to give its space to the viewport.

```{.python .example-code}
--8<-- "docs/examples/customisation/inspection_viewer.py:layout"
```

The [Actions](actions.md) and [Sidebar Panels](sidebar-panels.md) pages explain the callbacks used here.

## Reuse standard controls

Import the pieces you need from [`compas_desktop.standard`](../reference/compas_desktop.standard.md). For example, `register_view_actions(registry)` registers the camera presets, Fit Scene, and Toggle Grid. The inspection layout places Fit Scene by ID. `register_file_actions(registry)` returns the IDs for a File menu. `register_viewport_settings_actions(registry)` provides the camera, grid, theme, and viewport color dialogs.

Add `scene_panel()` with `registry.add_panel()` and mount it using the ID `viewer.scene`. Use `scene_panel(include_data=True)` for the standard tabbed sidebar. `register_sidebar_actions(registry)` supplies show and hide controls that follow the panels present in the layout.

For the stock layout with extra actions callable from Python, pass `extensions=(DefaultViewerUI(), MyActions())` and let `MyActions` register its actions. To mount new menu items or panels, supply your own `WindowLayout` and register the standard pieces it uses.
