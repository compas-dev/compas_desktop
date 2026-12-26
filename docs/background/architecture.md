# Prototype architecture

The [Viewer architecture diagrams](viewer-diagrams.md) trace startup, document state, editing, rendering, selection, and file operations through a single Viewer instance.

## Decisions

1. Develop this in a separate local project so the new design can be read from top to bottom. When a boundary starts accumulating special cases, revisit the underlying design before adding features. Renaming, moving, or deleting prototype code is part of the work.
2. The base Viewer displays a COMPAS Core Scene and provides camera navigation. An application chooses the controls and their placement.
3. The bundled standard UI is an extension. It uses the same registration and layout API as [application layouts](../customisation/window-layouts.md). Passing no extension argument loads the standard UI. Passing an empty collection builds the bare viewport. Supplying a collection builds from those contributions.
4. The Core Scene is context-agnostic and authoritative for authored visualization settings. Each context supplies a scene renderer. A context that keeps a live view can also use a presenter to synchronize it with the scene.
5. Add packages when they have work to do. Each package has a role in the running Viewer. Keep the first implementation of each boundary small, then extend it in place.

The Viewer builds controls and labels from the editable attribute names declared by Core. The naming convention for each type group is documented in the [Core visualisation guide](https://github.com/compas-dev/compas/blob/initiative/scene-viewer-prototype/docs/getting-started/basics.visualisation.md#naming-convention-for-display-settings).

## What lives where

| Code | Responsibility |
| --- | --- |
| `viewer.py` | Public Viewer and assembly point. Collects extensions and connects the document editor and scene presenter to the Qt host. |
| `config.py` | Startup configuration for the window and viewport and the value object for grid settings. |
| `assets/` | Runtime resources packaged with Viewer, including the built-in GLSL shaders and action icons. |
| `editor/` | Working document, reversible commands, undo and redo, and document change notifications. |
| `persistence/` | File adapter for opening and saving working scene documents. |
| `extensions/` | Public UI contributions, setup-time registry, and layout definitions. One UI registry and one layout per Viewer. |
| `desktop/` | Qt window and viewport. The window turns action and panel definitions into Qt controls. The viewport translates input and owns the OpenGL context. |
| `interaction/` | Camera state, projection, and navigation math. |
| `rendering/` | Holds the scene presenter, scene-object renderer pairings, CPU drawing data, and the OpenGL backend. |
| `standard/` | Stock action registration, popup dialogs, Scene and Data tabs, and standard placement. |

## How an extension works

An extension implements `register(registry)`. Actions and panels have namespaced IDs. An action receives the Viewer facade. Menus, toolbars, and Python all call it through `viewer.run_action(id)`. An action can be available to scripts without appearing in a layout. A panel factory receives the same facade and returns a Qt widget. A layout places action and panel IDs around the centrally hosted viewport. Menus can group actions into submenus using the same layout definitions.

A mounted action can declare a viewport shortcut. Qt displays the shortcut beside the menu label and activates it while the viewport has keyboard focus.

**Help → All Actions** reads the active Viewer's registry and layout, so the list includes extension actions registered alongside the stock UI and shows their current availability. It invokes the chosen action through `viewer.run_action(id)`.

Features and placement can be separate extensions. Viewer resolves IDs after all registrations and checks the layout before building the Qt window. Closing a window releases its GPU resources.

Layouts can reuse the stock `scene_panel()` and `register_view_actions()` independently of `DefaultViewerUI`. Custom layouts can also register the stock file, selection, object editing, settings, and sidebar actions independently. Sidebar actions are enabled according to the panels supplied by the layout. UI extensions are explicit Python objects supplied at setup time. This keeps the set of contributions and the window composition together at the application entry point.

## Document edits and presentation

`SceneDocument` owns the working Core Scene and its item store. `DocumentEditor` applies reversible commands and notifies its subscribers after changes commit. The standard Scene panel submits `RenameObject` from its tree and `SetObjectAttribute` from its Object Settings section. A vertical splitter starts with two-thirds of the sidebar for the tree and one-third for the scrollable settings. The Qt dock divider controls sidebar width independently of the settings contents. The settings section intersects the attributes declared editable by the selected Core objects and builds controls from their declared types and current values. Edits use Core's `update_editable_attribute()` and store each occurrence's previous value for one reversible batch. The Edit menu contributes Undo and Redo through the same action registry as the navigation controls. Python can execute the same command through `viewer.editor`.

`ScenePresenter` owns the current CPU geometry for a document. It delegates drawing to `SceneRenderer` when a change affects the scene's render data. A rename updates the Scene panel using `viewer.scene_refreshed` and reuses the prepared drawing. The Viewer wires those notifications to the desktop. An application that edits Core data directly can call `viewer.refresh_scene()` to rebuild presentation and clear the edit history, which only tracks commands sent to the editor.

`DocumentEditor` keeps one command timeline and a cursor for the working document. Every committed edit records a label and a change category. Commands before the cursor can be undone and commands after it can be redone. Undo, Redo, and **Document History** all move the same cursor. A jump applies the crossed commands in order and publishes one consolidated change for the resulting scene. The saved position tracks the state written to disk for the File actions' modified-document checks.

## Scene hierarchy and item storage

The Scene panel presents the Core hierarchy, keyed by scene-object GUID. A group or a geometry occurrence can have children. An occurrence owns its placement, visibility, and other presentation state. Several occurrences may reference the same item.

The document supplies one GUID-indexed item store to all its Core scenes. `SceneDocument.item_store` exposes placed and unplaced data. Removing an occurrence leaves the data in the document. Undoing an insertion discards introduced items only when no scene still references them. A standalone Core Scene manages its own bindings. Tree rows and selection use scene-object GUIDs so shared items appear under the correct parents with their own settings.

The stock sidebar's Data tab reads `SceneDocument.item_store` and lists each item once by GUID. It uses the same type icons as the Scene tree. The Viewer tracks selected data GUIDs for Data export and uses them to highlight bound scene objects. A vertical splitter separates the inventory from the read-only metadata and counts for the selected items. Data menu creation and import use an undoable inventory edit that reuses the current viewport drawing. **Scene → Add Object** and **Data → Add to Scene** create scene objects bound to existing store entries. The Data tab's placement button calls the same operation as **Data → Add to Scene**.

## Core Scene and visualization contexts

The current application design scope is the Viewer prototype. Rhino, browsers, and Jupyter notebooks inform decisions about the Core Scene API, authored settings, and the boundary between Core and visualization contexts.

Core owns the hierarchy, item bindings, placement, visibility, component sets, colors, opacity, and other authored settings. A context reads those values from the scene objects. Controls that edit authored settings write back to Core. Cameras, selection, theme, generated buffers, and native object handles belong to the displaying context.

A **scene renderer** translates a bound Core Scene into the target's representation. Contexts can implement that role with functions or a class and dispatch by stable Core scene-object type. The caller chooses the context and target at runtime. Desktop and other contexts publish `draw` and `clear` handlers through Core’s scene operation registry. The renderer uses the target's capabilities to represent the authored settings while preserving those settings in Core.

A **scene presenter** is useful when a host keeps a live view synchronized with changes. In the prototype, `ScenePresenter` keeps the drawing current, `SceneRenderer` converts the scene to drawing data, and the Qt viewport and `OpenGLRenderer` own GPU upload, drawing, and cleanup. A context that draws on request can carry out the whole operation in its renderer.

### Other contexts as design examples

- Rhino illustrates a document-backed target. Its layer mapping, native object GUIDs, and redraw and cleanup lifecycle belong with the Rhino document.
- A browser illustrates a client-side target. Canvas state, camera, picking, and graphics resources belong with the browser view.
- Jupyter illustrates a cell output backed by a Python kernel. A snapshot can be drawn on demand, while a live widget can synchronize updates and manage cleanup as its cell output changes.

Use those examples when reviewing Core decisions about which settings belong to a scene and which state belongs to a visualization context. Verify current changes in the Viewer prototype, including that drawing and clearing preserve the saved Core scene and its item store.

## Scene-object and renderer pairing

Core pairs `Mesh`, `Point`, `Line`, `Arc`, `Circle`, `Ellipse`, `Parabola`, `Hyperbola`, `Polyline`, and `Polygon` with their own scene-object types. The Viewer registers a drawing function for each type. The mesh renderer combines channel visibility with the selected Core keys. The point renderer uses the point’s authored marker size. Lines and polylines use their original segments. Conic strokes use samples from their Core `to_polyline()` methods. Parabola and Hyperbola pass the occurrence's finite display parameters to that conversion. Arc, Parabola, and Hyperbola can display endpoint markers. Circle and Ellipse share a renderer for the stroke and optional center marker. The polygon renderer uses Core triangulation for the fill and original boundary segments for the perimeter and Wireframe. Drawing batches retain the owning scene-object GUID.

A package with Desktop drawing handlers publishes a registration module in the `compas.plugins` entry-point group. Its `@plugin(category="factories")` implementation of `register_scene_operations()` calls `register_scene_operation("ViewerPrototype", WallObject, "draw", draw_wall)`. Core resolves the exact scene-object class first, then its base classes. Each context, type, and operation key can have one implementation.

A Desktop drawing handler accepts the owning Scene, scene object, and an optional runtime. The Scene can be `None` when Desktop checks a detached object before inserting it. Return a list containing one `ObjectDrawing` with face triangles and optional component batches. `SceneRenderer` gathers these drawings for the viewport and retains the owning scene-object GUIDs for picking, highlighting, and fitting. `scene.draw(context="ViewerPrototype")` calls the same handlers and returns the CPU drawings for scripts. Desktop owns the viewport’s GPU resources.

`PolygonalSurfaceObject` shares the vertex, edge, and face settings of `MeshObject`. Both use the same renderer through their source vertex and face lookups. Rendering triangulates the visible faces for shading and picking. Wireframe uses the original face loops, and scene storage keeps the bound `PolygonalSurface` and its indexed polygons.

`CurveObject` supplies the display settings for `Bezier`, `LineCurve`, and `NurbsCurve`. The Viewer samples the bound curve's native domain through Core. The stroke and endpoint markers share the occurrence GUID for picking and selection.

`SurfaceObject` supplies the fill, boundary, isocurve, and resolution settings for parametric surfaces. The Viewer samples linework over the native parameter domains and interpolates Core's analytic normals across the display triangles for smooth lighting. Boundary strokes include geometric edges and one seam per periodic direction. Wireframe uses these strokes for the outline of filled surfaces and displays any enabled interior isocurves.

`ShapeObject` supplies the exterior, edge, and resolution settings for analytic solids. The Viewer uses Core's tessellation for the fill and computes analytic normals per triangle corner for the stock curved shapes. The edge channel and Wireframe outline use geometric creases and periodic seams. `BoxObject` uses the box's fixed corner and face topology for flat shading, unique edges, and optional depth-tested vertex markers. The original shape stays bound to the occurrence.

`BrepObject` supplies independent fill, edge, and vertex settings for a bound BRep. The renderer uses Core's trim-aware tessellation and its supplied normals when available. For OCC's face-local indices, it averages normals within each face and preserves the sharp joins between them. Edge strokes use the tessellation's topological polylines, including inner trims. Vertex markers use the BRep's topological points. All three channels pick the owning occurrence. An archive may select a receiving BRep codec through the Viewer document store.

`GraphObject` supplies the selected node and edge sets, positions, and appearance for a bound graph. Node and edge batches retain the owning occurrence GUID for picking.

`VolMeshObject` supplies independent vertex, edge, face, and cell selections for a bound volumetric mesh. The renderer emits one marker per selected vertex, one stroke per undirected edge, and one sheet per face, including shared cell interfaces. Explicit face settings take precedence over cell colors, followed by the lowest selected cell key. Wireframe adds unique face perimeters to the independent edge channel.

`PlanarRegionObject` supplies a fill and separate boundary channel, with Wireframe following the original outer and hole loops. `PolyhedronObject` draws the solid's indexed boundary through the mesh renderer and retains its original face, edge, and vertex keys. `PointcloudObject` draws one depth-tested point batch per occurrence. The cloud respects occurrence-level picking and display settings. Distance measurement uses the existing marker and topology targets.

Core binds `GaussianSplats` through `GeometryObject`. The Desktop renderer transforms the centers and scaled axes into world space. A separate OpenGL pass projects each Gaussian into an ellipse, sorts splats by depth, and blends them against opaque geometry. Picking tests the same projected footprint, and framing includes the world-space kernel extents. See [Gaussian Splats](../examples/gaussian-splats.md) for import and storage.

Core `FrameObject`, `PlaneObject`, and `VectorObject` provide settings for reference geometry in the scene. Their renderers draw the frame axes, the finite plane patch, and the anchored vector. Plane Wireframe uses the square perimeter. Vector and normal shafts use world-space strokes with screen-space arrowheads. The Viewer shares the projected arrowhead polygons between painting and picking.

## Configuration, assets, and storage

`ViewerConfig` supplies initial window size, camera orientation, and background. The host and viewport consume their own settings. Layout placement stays with the UI extension. Configuration and camera state belong to the Viewer instance.

`assets/` contains files needed at runtime. `rendering/opengl_renderer.py` reads the shaders through Python package resources so a source checkout and an installed wheel use the same path.

`editor/document_store.py` defines `DocumentStore`. `persistence/scene_file_store.py` implements it for `.compasscene` archives. Each archive contains `scene.json` for the reference-only Core scene and `items.json` for the entire document item store. When a document has named camera views, `views.json` stores their settings separately from the Core scene. Opening reconnects the scene to its item store by GUID. Save and Open validate that every referenced item is present, including references from hidden objects and annotations. Saving replaces the archive atomically. The default File actions and Python use the same Viewer document operations. Viewer prepares the new presentation before it switches documents or resets the working edit history. The editor tracks the saved position through undo, redo, and edits on a new branch. The File actions use this state to offer Save, Discard, or Cancel before replacing a working document.

The mesh colormap editor stores its source, palette, range, and previous vertex colors in the Desktop document, keyed by scene and mesh occurrence. Scene colors stay on the Core mesh occurrence so other renderers can use them. The optional `colormaps.json` archive member restores the dialog and legend settings when a Desktop document is reopened.

The Scene menu uses the same export operation as Python. `persistence/scene_export.py` writes lossless JSON with the exported scene and the items it references. For USD and glTF it asks `SceneRenderer` for world-space primitives using authored scene settings and sends those batches to each format writer. The Scene tree submits `MoveObjects` through `DocumentEditor`. The command changes parents and sibling positions and retains each occurrence's local transformation. Core composes world transformations from the current hierarchy after each move, Undo, or Redo.

Name a module after its primary class in snake_case, such as `scene_presenter.py` and `scene_renderer.py`. Use a responsibility name for grouped definitions, such as `config.py` and `contributions.py`. Keep each package's public exports explicit in `__init__.py`.

## Viewport guides, theme, and selection

The Core Scene owns annotation entries, their item bindings, and named annotation group records. Groups reference entry GUIDs and combine group visibility with each member’s visibility. Desktop projects visible text, arrows, and resolved dimensions into a Qt overlay. The overlay uses its painted regions for viewport selection and the shared filled arrowhead glyph for arrows and dimensions. The annotation inspector sends edits through the same document history as Object Settings. Coordinate and layout resolution use the working Scene, so a change to an associative anchor is reflected in the viewport and the Annotations panel. Annotation-only edits refresh the overlay and sidebar through `DocumentEditor` without rebuilding or uploading the spatial drawing.


`rendering/viewport_helpers.py` prepares the XY grid and axes independently of scene drawings. `desktop/viewport.py` controls visibility and gives the guide vertices to OpenGL alongside the scene geometry. Guides are transient. The visible grid supplies distance snap points. Document storage, fitting, and object selection use the scene. The default world grid is spaced at one scene unit and extends ten intervals in each X and Y direction. The camera calculates its depth clip planes from the bounds of the current drawing and visible guides. Zoom Extents frames only the scene drawing. Guide lines depth-test against the scene and draw the axes after the regular grid so grid intersections do not interrupt the axes.

The bottom-left orientation overlay projects the positive world axes using the camera's rotation. It lives in Qt screen coordinates, follows changes to the camera orientation, and passes mouse input through to the viewport.

`theme.py` defines the shared light and dark colors. The Qt host resolves `ViewerConfig.appearance` and applies the window palette and sidebar styles. It passes the same theme to the viewport background, grid, and selection tint. Core scene objects retain their authored colors. A viewport can override its initial background and request a multisampling count through `ViewportConfig`. Runtime theme and viewport color changes stay on the current Viewer. The stock dialogs call its public operations to apply theme, camera, and grid settings.

An `Action` can carry an SVG resource. Menus show it beside the label, and the toolbar uses it as the button content. Use `currentColor` for symbolic SVGs. The Qt host paints them with the window foreground. Native menus can tint those symbols to suit the system appearance. Fixed-color SVGs retain their authored colors.

The Viewer owns an ordered selection of transient scene-object GUIDs. The Scene tree and viewport observe that shared state. Selecting a group highlights its drawable descendants while the group remains the selected object for editing. Viewport picking compares ray hits on faces with screen-space hits on edges and vertices and resolves the closest owner's GUID. Selection changes a draw pass tint without rewriting scene data or re-uploading geometry. Selection queries use scene occurrences and update this same selection.

The OpenGL renderer draws markers after ordinary scene geometry. The drawing batch supplies a shared footprint for rendering and picking. Point and point-cloud objects use round markers, and vertices use square markers. Indexed surface renderers retain source vertex keys for faces and strokes. Their marker overlay extends only across visible faces and edges incident to the marked vertex, and the depth buffer lets unrelated geometry in the same occurrence occlude it. Other attached markers can cover pixels where their own occurrence's faces or strokes are frontmost.

The stock Analysis menu measures geometry without editing the document. `SceneDrawing.snap_query()` indexes projected markers, source vertices, and the face bounds from the current camera. Hovering and clicking reuse that projection, test nearby grid intersections, and compare candidate depth against nearby faces. Dense drawings prepare the index on a worker thread. After the second click, the viewport stops snap queries and projects the two world-space endpoints and the distance label as the view changes. Escape, switching off Measure Distance, or replacing the document clears the measurement. Area and volume use the selected occurrence's bound Core item and world transformation, independently of display filters. Area uses Core's geometry operations where available and reports an estimate when it samples a curved surface.

`Viewport` handles Qt mouse and keyboard events and displays the dashed selection overlay during a left-button drag. `SceneDrawing.pick_window()` uses the current CPU drawing to test projected faces, strokes, and markers against the rectangle. A left-to-right drag requires every drawn channel of an occurrence to fit. A right-to-left drag accepts any overlapping primitive. The Viewer then replaces or extends its selection using the returned GUIDs. Camera math stays under `interaction/` and the rectangle geometry tests run without Qt.

The stock View and Edit menus use dividers between groups of actions. View includes camera, rendering mode, framing, grid and axes, appearance, and sidebar controls. Focus Selected fits the visible geometry for the selection. Isolate Selected asks the presenter to draw and frame only that geometry, and End Isolation restores the full scene drawing. The presenter stores isolation as transient state, using the same group expansion and Core visibility as normal drawing. Edit contains document mutations. Delete Selected uses a reversible editor command with Core's ordered scene insertion to restore the same objects, item bindings, parents, and sibling positions. Hide Selected and Show All use the same visibility edit as Object Settings. Show All also ends active isolation and fits the full scene.

Rendering mode is viewport state. Shaded and Flat Color use the same face data with different lighting. Ghosted blends faces, strokes, and markers at 50% opacity in camera depth order, using each primitive's center. The grid and axes are drawn before the translucent scene. In Wireframe, the presenter uses the same source-edge batches for display and picking. The stock mesh renderer supplies original face edges. Extension renderers can supply an outline factory for their source geometry, or supply line batches directly.

For opaque drawing, the OpenGL renderer combines consecutive strokes that share width, cap style, and arrowhead settings. It splits these draws at selection boundaries and retains the original occurrence batches for picking, marker overlays, and Ghosted depth sorting.

Indexed meshes, volumetric meshes, and analytic boxes provide the opposite vertices of the filled triangles incident to each edge. For coordinate-only strokes from sampled geometry, BReps, or extension renderers such as COMPAS Model, the scene renderer matches each stroke segment to triangle edges in the same occurrence. The OpenGL stroke shader reads the edge's range of support points and uses the closest incident face on each side to set depth across the screen-space width. An edge can reference more than two triangles. Foreground geometry still occludes strokes through the depth test.

Placement edits preserve the packed drawing layout when the geometry and its styles still fit the existing ranges. The presenter expands the edit to descendants, reuses double-precision local templates for meshes, indexed surfaces, and boxes, and publishes updated world-space drawing data for picking and snapping. The viewport uploads only the affected vertex, normal, and marker buffer ranges. Active cuts and draw handlers supplied by extensions use a full refresh so the renderer can evaluate changes to topology or scene-dependent geometry.

The cutting plane list is transient presentation state on the `ScenePresenter`. `SceneRenderer` cuts the enabled world-space drawing channels after each registered renderer prepares its occurrence. Clip planes successively trim the geometry and cut outlines. Section planes intersect the resulting surfaces. Section lines keep the source occurrence ID, so display, picking, and measurement snapping use the same `SceneDrawing` in each render mode. Scene edits rebuild the preview, and replacing the document clears the list. The Cutting Planes menu and sidebar share the selected plane and its settings draft. Applying edits updates the list through `Viewer.set_cutting_planes()`. A custom layout can mount the dialog through `register_cut_plane_actions()` or use the same Viewer operations directly.

Plane exports request an independent drawing for the selected cut from the presenter, using the current visibility and isolation. The section SVG writer projects the outline batches into plane coordinates. Clip image export uses the plane-aligned projection and the desktop OpenGL renderer with an offscreen framebuffer and its own context. Export leaves the interactive camera and cut list available for inspection.

`CameraMove` samples two saved camera settings on a shared time axis. The camera move dialog previews the sample on the active viewport. PNG and MP4 export sample the same move at fixed frame intervals and compute each projection at the requested output size. The offscreen renderer shares the context, framebuffer, and scene uploads across the sequence. MP4 export streams frames to FFmpeg and publishes the file after encoding completes.

## Baseline and review point

The bare Viewer, standard window, and [custom layouts](../customisation/window-layouts.md) share the same viewport behavior.

The prototype draws bound Core meshes, point markers, line segments, analytic conics, polylines, and polygons. It establishes the setup-time extension API and a complete path from generated settings through rendering, undo, and save/reopen. Saved revision history and masonry calculations can each get their own small implementation once this structure has been reviewed. Keep decisions that change a boundary in this document alongside the code.

## Where later features belong

The target follows Document–View for window composition, Ports and Adapters between the editor and its hosts, and the Command pattern for undoable edits. The rendering boundary follows the usual visualization pipeline from domain data to drawable primitives to a graphics backend.

- Add document edits under `editor/`. A Qt control and a Python caller use the same editor operation. A persistence adapter will handle saved revisions alongside the working document's undo history.
- Add revision storage through the document storage boundary. Keep Scene item references and their identity in Core.
- Put new drawing implementations in `rendering/` and register them by scene-object type. Review the typed Core pairing before adding a Viewer-side workaround.
- Keep a masonry assessment application separate. Its analysis stays callable from Python. Its Viewer integration contributes actions, panels, and later result visualization through the public extension API.

## Multiple scenes over shared data

Each scene owns its hierarchy, annotations, item references, and visualization settings. A fabrication scene and an inspection scene can reference the same mesh with separate placements and display settings. Changes to the mesh data apply wherever it is referenced. `SceneDocument.scene` returns the active scene and `SceneDocument.scenes` lists the scenes by GUID.

Creating and activating scenes records edits on the shared document timeline. Replaying a switch restores the active scene for the surrounding edits. The Viewer rebuilds its presentation on a switch, clears scene-specific selection, isolation, and cutting planes, and fits the active scene. A selected Data item highlights occurrences in the new scene. Scene export uses the active scene and its references. Saved camera views belong to the document.

A single-scene archive stores one `scene.json`. A multi-scene archive stores the ordered scenes and active scene GUID in `scenes.json`. Both store each item once in `items.json` and use the same named view member. The archive loader migrates older scene records and validates references across all scenes.

Importing a scene into an existing document is future work. The proposed import should reuse matching items by GUID, report conflicts, and validate the scene and items before adding them to the collection.
