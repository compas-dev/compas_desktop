# Window Layouts

Choose a profile when you construct a [Viewer][compas_desktop.Viewer].

| Construction | Window |
| --- | --- |
| `Viewer(document)` | The standard menus, navigation toolbar, and tabbed sidebar. |
| `Viewer(document, extensions=())` | The bare viewport with camera navigation and picking. |
| `Viewer(document, extensions=(MyUI(),))` | The controls registered and placed by the supplied extensions. |

Each extension implements `register(registry)`. Register actions and panels by ID. One extension supplies the [WindowLayout][compas_desktop.extensions.WindowLayout] using those IDs. Registration finishes before the Viewer resolves the layout, so one extension can place controls registered by another. Each Viewer has its own registry.

## Place the controls

The layout below uses `Menu` for menu order and `toolbar` for toolbar order. Inside a menu, `None` inserts a divider and a nested `Menu` creates a submenu. Place one panel on each side with `left_panel` and `right_panel`. Use `bottom_panel` for a dock below the viewport between the full-height sidebars.

```python
from compas_desktop.extensions import Menu
from compas_desktop.extensions import WindowLayout

registry.set_layout(
    WindowLayout(
        menus=(Menu("View", ("viewer.top", None, "viewer.fit")),),
        toolbar=("viewer.top", "viewer.fit"),
        right_panel="viewer.scene",
    )
)
```

The [Actions](actions.md) and [Sidebar Panels](sidebar-panels.md) pages show how to register your own controls.

## Reuse standard controls

Import the pieces you need from [`compas_desktop.standard`](../reference/compas_desktop.standard.md). Call `register_view_actions(registry)` before placing the camera presets, Fit Scene, or Toggle Grid by ID. `register_file_actions(registry)` returns the IDs for a File menu. `register_viewport_settings_actions(registry)` provides the camera, grid, theme, and viewport color dialogs.

Add `scene_panel()` with `registry.add_panel()` and mount it using the ID `viewer.scene`. Use `scene_panel(include_data=True)` for the standard tabbed sidebar. `register_sidebar_actions(registry)` supplies show and hide controls that follow the panels present in the layout.

`register_console(registry)` registers a Python console panel and returns its panel ID and toggle action ID. Use `bottom_panel_visible=False` to start with the console hidden. See the [bottom console example](../examples/customisation/bottom-console.md).

For the stock layout with extra actions callable from Python, pass `extensions=(DefaultViewerUI(), MyActions())` and let `MyActions` register its actions. To mount new menu items or panels, supply your own `WindowLayout` and register the standard pieces it uses.
