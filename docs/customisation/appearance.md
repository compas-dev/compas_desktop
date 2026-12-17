# Appearance and Viewport

Pass a [ViewerConfig][compas_desktop.ViewerConfig] to set the starting appearance, window size, and viewport. These settings work with the standard UI, a bare viewport, and custom layouts.

```python
from compas_desktop import View
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig
from compas_desktop import WindowConfig

config = ViewerConfig(
    appearance="light",
    window=WindowConfig(width=1100, height=720),
    viewport=ViewportConfig(initial_view=View.TOP, show_grid=False),
)
viewer = Viewer(document, config=config)
viewer.show()
```

Use an existing [SceneDocument][compas_desktop.SceneDocument] as `document`. Change the appearance of an open window with `viewer.set_appearance("dark")`. Pass `"system"` to follow the Qt system color scheme.

## Position and save the camera

Specify the camera's position and target in world coordinates to set a perspective view. Save that camera under a name and restore it while working in the document.

```pycon
>>> viewer.set_camera_position((6, -8, 4), (0, 0, 1))  # doctest: +SKIP
>>> viewer.save_view("Overview")  # doctest: +SKIP
True
>>> viewer.restore_view("Overview")  # doctest: +SKIP
```

`viewer.camera_settings.position` returns the camera position. Use `viewer.saved_views` to inspect the active document's named settings and `viewer.remove_saved_view(name)` to remove one. Saving a document preserves its named views. For the desktop controls, see [Position and save the camera](../getting-started/first-steps.md#position-and-save-the-camera).

## Override viewport colors

Use [ViewportColors][compas_desktop.ViewportColors] for the background, grid, X axis, Y axis, or selection highlight. Values are RGB triples with channels from zero to one. Every unspecified role inherits the active theme.

```python
from compas_desktop import ViewportColors

viewer.set_viewport_colors(ViewportColors(background=(0.13, 0.17, 0.23), selection=(0.35, 0.78, 1.0)))
```

Explicit overrides stay in effect when you switch themes. Each call replaces the viewport overrides, so include any overrides you want to keep. Pass `ViewportColors()` to restore theme colors for all roles. These are per-window settings. Object and annotation colors remain in the Core scene and travel with the document.

## Keep custom controls consistent

Use Qt's inherited palette for panel text, fields, and buttons. Symbolic action icons use the foreground color of their menu or toolbar. See [Theme colors](../getting-started/display-settings.md#theme-colors) for the stock colors and their roles. If your layout should let users change appearance or viewport colors, mount the actions returned by `register_viewport_settings_actions(registry)`.
