# COMPAS Viewer Prototype

A separate, small desktop project for trying an extensible Viewer architecture. The three examples use the same Core Scene and viewport APIs. The window layout comes from extensions.

See the [Viewer architecture diagrams](VIEWER_DIAGRAMS.md) for how one Viewer starts up, edits a scene, draws frames, and saves a document.

## Run it

Use Python 3.12 or newer and `uv`. From the Viewer checkout, sync the locked environment and start the Viewer. The lock includes the required Core revision.

```sh
uv sync --locked
uv run python -m compas_viewer_prototype
uv run python -m compas_viewer_prototype --bare
uv run python -m compas_viewer_prototype path/to/model.compasscene
uv run python examples/masonry_viewer.py
uv run pytest
```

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

Keyboard navigation works while the viewport has focus. The X, Y, and Z indicator in the bottom-left corner follows the camera orientation. The standard profile adds a View menu, a navigation toolbar, and an editable Scene tree. Double-click an object name to rename it. Undo and Redo are in the Edit menu. The masonry example supplies its own layout with a wall inventory and a Wall Elevation action and reuses the standard Fit Scene action. It uses sample blocks to demonstrate the UI extension API.

The viewport shows a dashed rectangle during a selection drag. Press Esc to cancel it. Window selection tests the drawn faces, strokes, and markers, including geometry behind other drawn objects. Hidden objects and objects outside the current isolation are excluded.

## Edit object settings

Select one or more objects in the Scene tree to edit their shared Core attributes in **Object Settings** below it. The settings are grouped into **Info**, **Visibility**, **Color**, and **Display**. Drag the divider beside the viewport to resize the sidebar. Drag the horizontal divider inside the sidebar to resize the settings area. The settings start at one-third of the sidebar height and scroll when needed. Use Shift-click in the viewport to add or remove objects from the selection. Selecting a group highlights its drawable children. When selected objects have different values, the panel shows a mixed value. A change applies to the selection in one Undo/Redo step.

### Scene menu

**Export** writes the whole scene. **Export Selected** writes the selected objects and includes the contents of selected groups. JSON is the default and preserves the Core scene hierarchy, authored settings, and bound data. USD (`.usda` or `.usd`) and glTF (`.gltf`) write visible scene geometry in world coordinates, with colors and opacity. The resulting files are self-contained. USD approximates viewport point and line sizes in world units. glTF uses the receiving application's point and line widths.

**Add Group** creates a group. **Add Item** imports a supported geometry item or a list of items from a file written by COMPAS `json_dump`. These actions add to a single selected group or to the scene's top level. Drag selected rows onto a group to move them inside it. Drop between top-level rows or in the empty tree area to move them out. Objects keep their local transformations and inherit their new ancestors' transformations. Reordering and regrouping can be undone from **Edit**.

From a script, call `viewer.export_scene(Path("detail.gltf"), selected=True)` or `viewer.add_items([Point(1, 2, 3)])`. Use `load_scene_json` from `compas_viewer_prototype.persistence` to read a lossless Scene JSON export with its items already bound.

Opening an older COMPAS scene archive or JSON export migrates its saved display settings through Core. Saving writes the current scene schema.

The viewport highlights selected geometry in bright yellow in both themes. Use **View → Viewport Colors** to change the selection highlight.

Select **Survey point** in the bundled example to edit the marker's **Point size**, **Base color**, and **Visible** settings. Point size is measured in logical pixels.

Select **Survey line** to edit **Stroke width**, **Base color**, and **Visible**. A one-pixel stroke can be picked by clicking within four logical pixels of its centerline.

Select **Survey circle** or **Survey ellipse** to edit the stroke and center marker independently. The stroke uses **Base color** and **Stroke width**. The optional center marker starts hidden and uses **Center color** and **Center size**.

Select **Survey arc** to edit **Visible**, **Base color**, and **Stroke width**. **Show endpoints** toggles the start and end markers. **Endpoint color** and **Endpoint size** style them. The example enables the markers. Coincident endpoints appear as a single marker. The saved scene retains the analytic arc, including its frame, radius, and endpoint angles.

Select **Survey parabola** or **Survey hyperbola** to edit the stroke and its displayed span. **Start parameter** and **End parameter** default to `-1` and `1`. They use local x-coordinates for a parabola and hyperbolic parameters for a hyperbola. **Show endpoints** displays the ends of that span. Each Core hyperbola represents one signed branch. To display both branches, add one occurrence for each sign.

Select **Survey polyline** to edit its ordered path's **Base color** and **Stroke width**. **Survey polygon** has independent **Show fill** and **Show boundary** controls, with **Base color** for the fill and **Boundary color** and **Boundary width** for the perimeter. Wireframe displays the original perimeter for a polygon with a visible fill.

Select **Survey polygonal surface** to edit its vertex, edge, and face visibility and key sets. The two quads share one real edge. Wireframe shows that edge and their perimeters. Shaded modes triangulate the visible faces for drawing, and scene files retain the original face loops.

Open **Parametric curves** to try a Bézier and a LineCurve. **Resolution** sets the number of stroke segments over the native parameter domain. The stroke and endpoint markers can be shown independently. The Viewer also draws NURBS curves through the active Core NURBS backend. Saved scenes retain the analytic curves.

Open **Parametric surfaces** to try a planar patch and a smoothly lit cylindrical surface. **Show fill**, **Show boundary**, and **Show isocurves** control their drawing independently. **Show boundary** includes geometric edges and periodic seams, using the **Boundary color** and **Boundary width** for both. **U resolution** and **V resolution** set the sampling along the native parameter directions. Surfaces with a periodic axis use at least three intervals around each loop and at least two along a nonperiodic axis to span possible poles. Wireframe outlines filled surfaces with their boundaries and seams and also shows any enabled interior isocurves. Conical, spherical, toroidal, and NURBS surfaces use the same settings. NURBS evaluation uses the active Core backend. Saved scenes retain the analytic surfaces. To display polygon faces and edges, add the result of `surface.to_polygonal_surface()` to the scene.

Run `examples/shapes.py` to try a box, cylinder, cone, sphere, capsule, and torus. The curved portions use smooth lighting and the planar faces and caps stay flat. **Show edges** shows box creases, cap rims, and one seam per periodic direction, with the same strokes used for Wireframe. Boxes have an independent **Show vertices** toggle, with **Vertex size** and **Vertex color** for the corner markers. Saved scenes retain the analytic solids. Add `shape.to_polygonal_surface()` to the scene to work with its sampled faces and edges.

With COMPAS OCC installed, run `examples/breps.py` to try a capped cylinder and a trimmed face with a hole. **Show edges** draws outer and inner trims, shared edges, and seams. **Show vertices** marks the topological vertices. Both overlays are off by default, and picking either selects the BRep. Wireframe outlines a visible fill with the topological edges. Save uses the model units declared by the BRep. The example configures the OCC reader for **Open Document**. From a terminal, use `python -m compas_viewer_prototype --brep-backend occ scene.compasscene` to reopen the same archive.

Run `examples/graphs.py` to view a spatial graph. Use Object Settings to control node and edge visibility and styling. Click a displayed node or edge to select the graph.

Run `examples/volmeshes.py` to compare a volumetric grid with its middle slice. Shared cell faces draw once, and each edge appears once even when its key is supplied in both directions. **Show cells** draws the faces of the selected cells, while **Show faces** adds explicitly selected faces and takes precedence for their color. **Show edges** and **Show vertices** control their own sets. Wireframe includes enabled vertex markers and edge strokes along with the face perimeters.

Open the **Reference geometry** group to try a Frame, Plane, and Vector. Frame **Axis length** sets the length of its red X, green Y, and blue Z axes. **Show origin** displays the frame origin. Plane **Base size** sets the side length of its square display patch. **Show base** controls the fill, perimeter, and base point together. **Show normal** draws an independent arrow from that point. A Vector starts at its **Anchor**, entered as `[x, y, z]` in item coordinates. **Show anchor** displays a marker at that point. Vector and normal arrowheads are viewport overlays with a consistent screen size.

Click a color square to open the color picker. A split square indicates mixed colors in the selection. For meshes, **Show vertices**, **Show edges**, and **Show faces** switch their respective sets on or off. Enter `All` in a key field for the whole channel, `[1, 3]` to select vertices or faces, or `[[1, 2], [4, 5]]` to select edges by their endpoint keys. Turning a channel off preserves its set. Channel color squares edit the default display colors and preserve per-component overrides.

**PlanarRegion** has separate **Show fill** and **Show boundary** settings. The boundaries include the perimeter and every hole loop. **Polyhedron** exposes the indexed face, edge, and vertex controls used by polygonal surfaces. **Pointcloud** uses **Show points**, **Point size**, and the base color, with selection at the occurrence level.

## Menus

| Menu | Actions |
| --- | --- |
| File | New Document, Open Document, Save Document, and Save Document As. New and Open prompt when the current document has unsaved changes. |
| Edit | Undo, Redo, Document History, Delete Selected, Hide Selected, and Show All. |
| View | Camera, rendering modes, framing, grid and axes, appearance, and sidebar controls. |
| Select | Select by an object name substring, a base color from the scene, or an exact scene-object type. Invert Selection selects the remaining scene objects. |
| Analysis | Measure Distance, Measure Area, and Measure Volume. |

Choose **Analysis → Measure Distance** and hover near a target to see its snap marker. Click to set the first point, then follow the temporary line as you move the cursor to the second. Targets include visible XY grid intersections, displayed point markers, and original vertices of lines, polylines, polygons, boxes, meshes, polygonal surfaces, VolMeshes, and BReps. The line and distance stay anchored to the two points. Press Escape or turn off **Measure Distance** to clear them.

Select one object for **Measure Area** or **Measure Volume**. Results use the object's full scene placement and are reported in scene units, squared or cubed as appropriate. VolMesh area follows the exterior boundary. Volume requires an enclosed solid. Area sampled from curved geometry is labeled as estimated. Measurements are temporary and leave the document unchanged.

Focus Selected frames the visible selected geometry. Isolate Selected displays and frames just that geometry, including visible descendants of selected groups. End Isolation restores and fits the full visible scene. Isolation is a temporary view setting. Hide Selected and Show All edit the document and can be undone. Show All also ends active isolation and fits the whole scene. The stock Scene panel occupies the right sidebar. The left toggle is enabled in layouts that place a panel on the left.

The flat **View** menu uses dividers between sections. **Lit** applies directional lighting to face colors and is the default. **Flat Color** uses the authored colors without lighting. **Wireframe** draws the original edges of visible mesh faces and keeps visible lines and markers pickable. **Ghosted** displays scene faces, strokes, and markers at 50% opacity. Change the mode from Python with `viewer.set_render_mode(RenderMode.GHOSTED)` or set `ViewportConfig(initial_render_mode=RenderMode.GHOSTED)` at startup.

When converting a solid such as a box into a mesh for the Viewer, use `box.to_polygonal_surface().to_mesh()` to preserve its original face boundaries. Wireframe follows the topology of the mesh supplied to the scene.

## Inspect document data

The right sidebar's **Data** tab lists all document items, including unplaced items. Select one or more rows to see their GUIDs, scene occurrence counts, and available topology counts in the lower pane. Drag the divider to resize it. The Viewer selects all scene objects that use the selected items and highlights the visible ones. Selecting only unplaced items clears the scene selection. Click an empty part of the viewport to clear both selections and the item details.

Click **Add to Scene** to create one scene object at scene level for each selected item. Each object shares its original data and has its own placement and display settings. The Viewer selects the new objects and records the whole insertion as one undoable edit.

## Rewind or fast-forward document edits

Open **Edit → Document History**, select a state, and click **Go to State**. **Start of history** is the state before the first recorded edit. The timeline marks the current state and, when available, the state saved to disk. Undo and Redo move one step on the same timeline. Making a new edit after rewinding replaces the edits ahead of that position.

From Python, read `viewer.editor.history` and `viewer.editor.history_position`. Call `viewer.editor.seek(0)` to move to the start or `viewer.editor.seek(len(viewer.editor.history))` to move to the end. Extensions can name an edit with `editor.execute(command, label="Move supports")`.

History belongs to the current editing session. Opening or creating a document starts a new timeline. Calling `viewer.refresh_scene()` after editing Core directly also resets the timeline. A `.compasscene` archive saves the scene and all document items at the current position, including items with no occurrence in the scene.

## Configure and save

Pass a `ViewerConfig` to set the initial window size and appearance (`system`, `light`, or `dark`). `ViewportConfig` sets the initial view, optional background override, grid visibility and spacing, and multisampling count (four samples by default). Camera Settings shows the current view and lets you edit its target coordinates and zoom distance. In Perspective you can also edit yaw, pitch, and field of view. Grid Settings changes visibility, spacing, and interval count. The XY grid defaults to one-unit spacing and extends from −10 to +10 on each axis. Theme sets System, Light, or Dark appearance. Viewport Colors overrides the background, grid, axes, and selection highlight, with a reset per color. These are settings for the current window. The File menu opens and saves `.compasscene` files. Each file contains the Core scene and the document's item store, available in Python as `viewer.editor.document.item_store`. A missing referenced item produces an error when saving or opening the document. Custom apps can supply their own `DocumentStore` to the Viewer constructor.

## Verify the baseline

Run `ruff check .` and `ruff format --check .` from the repository root. The Viewer uses the COMPAS single-import convention, Python 3.12 target, 179-character line length, and NumPy-style documentation. Run `ruff check --select D src examples` for the docstring style checks.

`python -m pytest --doctest-modules src tests` checks executable docstring examples, document editing and undo, scene-object renderer dispatch, menu and toolbar bindings, and replaceable layouts. Tests use Qt's offscreen platform by default. On a macOS desktop, run `QT_QPA_PLATFORM=cocoa python -m pytest` to also verify the visible OpenGL window in all three profiles.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the design decisions, package map, and review point for the next slice.
