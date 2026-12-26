# First Steps

From the Viewer checkout, start the standard profile or pass a scene file to open it at launch.

```sh
uv run python -m compas_desktop
uv run python -m compas_desktop path/to/model.compasscene
```

Use `uv run python -m compas_desktop --bare` for a viewport without the standard menus and sidebar.

## Run from Python

[Hello World](../examples/hello-world.md) adds one box to a Core scene, wraps the scene in a [SceneDocument][compas_desktop.SceneDocument], and opens it with a [Viewer][compas_desktop.Viewer].

```sh
uv run python docs/examples/hello_world.py
```

Follow [the example series](../examples/index.md) to work with scene objects, data, annotations, and documents. See [Customisation](../customisation/index.md) to build a window for your own workflow.

## Navigation and selection

| Input | Result |
| --- | --- |
| Right-drag | Orbit in Perspective |
| Shift-right-drag or middle-drag | Pan |
| Scroll | Zoom |
| 1, 2, 3, 4 | Perspective, Top, Front, Right |
| H | Fit Scene |
| F | Focus Selected |
| Click geometry or a Scene row | Select and highlight the object |
| Shift-click geometry | Add or remove that object |
| Left-button drag from left to right | Select objects fully inside the rectangle |
| Left-button drag from right to left | Select objects inside or crossing the rectangle |
| Shift with either drag direction | Add the matches to the current selection |

Keyboard navigation works while the viewport has focus. The X, Y, and Z indicator in the bottom-left corner follows the camera orientation. The standard profile adds a View menu, a navigation toolbar, and an editable Scene tree. Double-click an object name to rename it. Undo and Redo are in the Edit menu.

The viewport shows a dashed rectangle during a selection drag. Press Esc to cancel it. Window selection tests the drawn faces, strokes, and markers, including geometry behind other drawn objects. Hidden objects and objects outside the current isolation are excluded.

The viewport highlights selected geometry in bright yellow in both themes. Use **View → Viewport Colors** to change the selection highlight.

## Menus

| Menu | Actions |
| --- | --- |
| File | New Document, Open Document, Save Document, and Save Document As. New and Open prompt when the current document has unsaved changes. |
| Edit | Undo, Redo, Document History, Delete Selected, and object visibility. |
| View | Camera, saved views, rendering modes, Cutting Planes, framing, grid and axes, appearance, sidebar controls, and Python Console. |
| Select | Select by an object name substring, a base color from the scene, or an exact scene-object type. Invert Selection selects the remaining scene objects. |
| Data | Import, export, geometry creation, and placement of selected items. |
| Scene | Scene export, object insertion, hierarchy commands, object settings, and transformation edits. |
| Annotations | Open the tab, add text, arrows and dimensions, edit settings, select, show, hide, delete, and manage groups. |
| Analysis | Measure Distance, Add Fixed Distance Dimension, Measure Area, and Measure Volume. |
| Help | Browse and run the current Viewer's commands with All Actions. |

Choose **Help → All Actions…** to search the registered commands, including commands added by extensions. The overview shows where to find each action and any assigned shortcut. Actions that need a different selection or document state are marked **Unavailable**. Select a result and press **Enter** or choose **Run**. With the viewport focused, open the overview with **Ctrl+Shift+P** (**⌘⇧P** on macOS).

Choose **View → Python Console** to open or close the console below the viewport. The sidebar keeps its full height. Enter `len(viewer.scene.objects)` to inspect the scene or `viewer.fit_scene()` to frame it. Commands run in the current Viewer process and the console keeps its variables and output when hidden.

## Views and display modes

Focus Selected frames the visible selected geometry. Isolate Selected displays and frames just that geometry, including visible descendants of selected groups. End Isolation restores and fits the full visible scene. Isolation is a temporary view setting. Hide Selected and Show All edit the document and can be undone. Show All also ends active isolation and fits the whole scene. The right sidebar contains **Scene**, **Data**, **Annotations**, and **Cutting Planes**. The left toggle is enabled in layouts that place a panel on the left.

The **View** menu uses dividers between sections and groups plane commands under **Cutting Planes**. **Shaded** applies directional lighting to face colors and is the default. **Flat Color** uses the authored colors without lighting. **Wireframe** draws the original edges of visible mesh faces and keeps visible lines and markers pickable. **Ghosted** displays scene faces, strokes, and markers at 50% opacity. Change the mode from Python with `viewer.set_render_mode(RenderMode.GHOSTED)` or set `ViewportConfig(initial_render_mode=RenderMode.GHOSTED)` at startup.

## Position and save the camera

Choose **View → Set Camera Position…** to enter the camera position and the target it looks at. Both use world coordinates in scene units. Applying these coordinates sets a perspective view using the current field of view.

Choose **View → Saved Views…**, enter a name, and click **Save Current View**. Select a saved view and click **Restore** or double-click its name. Both perspective and orthographic views can be saved. Saving, replacing, and removing a saved view can be undone. **Save Document** writes the named views to the `.compasscene` archive so you can restore them after reopening.

## Window and viewport configuration

Pass a `ViewerConfig` to set the initial window size and appearance (`system`, `light`, or `dark`). `ViewportConfig` sets the initial view, optional background override, grid visibility and spacing, and multisampling count (four samples by default). Camera Settings shows the current view and lets you edit its target coordinates and zoom distance. In Perspective you can also edit yaw, pitch, and field of view. Grid Settings changes visibility, spacing, and interval count. The XY grid defaults to one-unit spacing and extends from −10 to +10 on each axis. Theme sets System, Light, or Dark appearance. Viewport Colors overrides the background, grid, axes, and selection highlight, with a reset per color. These are settings for the current window.

See the [scene guide](working-with-scenes.md) for editing, saving, and measuring, or [Appearance and Viewport](../customisation/appearance.md) for configuring these settings from Python.
