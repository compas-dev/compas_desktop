# Working with Scenes

## Open and save

The File menu opens and saves `.compasscene` files. Each file contains the document's scenes, which scene is active, and one shared item store. A missing referenced item produces an error when saving or opening the document. Custom apps can supply their own `DocumentStore` to the Viewer constructor.

Opening an older COMPAS scene archive or JSON export migrates its saved display settings through Core. Saving writes the current scene schema.

## Create and switch scenes

Choose **Scene → New Scene…** to create and activate an empty scene. Use the selector above the **Scene** tree to switch among the document's scenes. The tree and viewport follow the active scene, and the viewport fits its geometry. Selection of shared Data items follows them into the active scene. Isolation and cutting-plane previews start fresh on a switch. Named camera views are available throughout the document.

The **Data** tab lists the same items in every scene. Use **Scene → Add Object…** or **Data → Add to Scene** to place one item in several scenes with separate placements and display settings. The **Scene** menu exports the active scene. Scene creation and switching are part of the document's undo history.

From Python, call `inspection = viewer.add_scene("Inspection")`, use `viewer.scenes` to look up scenes by GUID, or call `viewer.activate_scene(inspection.guid)` to return to a scene. `viewer.scene` is the active scene and `viewer.editor.document.item_store` is the shared inventory.

## Edit object settings

Set **Visible** in the **Visibility** section of the object inspector, or use **Show Selected**, **Hide Selected**, or **Show All** from the **Edit** menu. Hiding a parent also hides its descendants in the viewport. Each descendant keeps its own visibility setting. Undo and Redo apply to these edits.

Select one or more objects to edit their shared Core attributes in **Object Settings** below the Scene tree. Use **Scene → Edit Object Settings…** to reveal the inspector. The settings are grouped into **Info**, **Transformation**, **Visibility**, **Color**, and **Display**. Drag the divider beside the viewport to resize the sidebar. Drag the horizontal divider inside the sidebar to resize the settings area. The settings start at one-third of the sidebar height and scroll when needed. Use Shift-click in the viewport to add or remove objects from the selection. Selecting a group highlights its drawable children. When selected objects have different values, the panel shows a mixed value. A change applies to the selection in one Undo/Redo step.

**Transformation** edits the placement relative to each object's parent. Enter three values as `[x, y, z]` for translation, rotation in degrees about fixed X, Y, Z axes, or scale. Editing one row applies it to the selection and preserves each object's other components. **Edit Matrix** accepts a complete local 4 × 4 matrix, including transformations without editable rotation and scale components. **Reset** clears each selected object's local transformation. The **Scene** menu also offers **Edit Transformation Matrix…** and **Reset Transformation**.

The available controls depend on the selected object's [geometry type](display-settings.md).

## Place, move, and export objects

**Export** writes the whole scene. **Export Selected** writes the selected objects and includes the contents of selected groups. JSON is the default and preserves the Core scene hierarchy, authored settings, and bound data. USD (`.usda` or `.usd`) and glTF (`.gltf`) write visible scene geometry in world coordinates, with colors and opacity. The resulting files are self-contained. USD approximates viewport point and line sizes in world units. glTF uses the receiving application's point and line widths.

**Add Group** creates a group. **Scene → Add Object** lets you choose an existing data item and adds a scene object that shares it. Both actions add inside a single selected group or at scene level. Drag selected rows onto or between other rows, or use **Scene → Move Selected…** to choose the destination and position. Objects keep their local transformations and inherit their new ancestors' transformations. Reordering and regrouping can be undone from **Edit**. The **Scene** menu also provides **Rename Selected…**, **Expand All**, and **Collapse All**.

From a script, call `viewer.export_scene(Path("detail.gltf"), selected=True)` or `viewer.add_items([Point(1, 2, 3)])`. Use `load_scene_json` from `compas_desktop.persistence` to read a lossless Scene JSON export with its items already bound.

## Create, import, and export data

Use the **Data** menu to add a primitive, curve, surface, shape, polygon, planar region, or point cloud. Set the name and geometry parameters in the dialog. For meshes, graphs, and other COMPAS data, use **Data → Import** with a JSON file containing one item or a list of items. New and imported data appear in the Data tab. Use **Scene → Add Object** or the Data tab's **Add to Scene** button to place them.

**Data → Export** writes every item in the inventory, including unplaced items. **Data → Export Selected** writes the selected rows in the Data tab. Both write a list in COMPAS JSON that you can import again. Use the Scene menu to export placements, hierarchy, and display settings.

From Python, use `viewer.add_data([Point(1, 2, 3)])`, `viewer.import_data(Path("survey.json"))`, or `viewer.export_data(Path("survey.json"), selected=True)`. Import uses the same configured BRep backend as scene archives.

## Inspect document data

The right sidebar's **Data** tab lists all document items, including unplaced items. Select one or more rows to see their GUIDs, occurrence counts in the active scene, and available topology counts in the lower pane. Drag the divider to resize it. The Viewer selects all objects in the active scene that use the selected items and highlights the visible ones. Selecting items with no occurrences in the active scene clears the scene selection. Click an empty part of the viewport to clear both selections and the item details.

Click **Add to Scene** in the Data tab or choose **Data → Add to Scene** to create one scene object at scene level for each selected item. Each object shares its original data and has its own placement and display settings. The Viewer selects the new objects and records the whole insertion as one undoable edit.

## Rewind or fast-forward document edits

Open **Edit → Document History**, select a state, and click **Go to State**. **Start of history** is the state before the first recorded edit. The timeline marks the current state and, when available, the state saved to disk. Undo and Redo move one step on the same timeline. Making a new edit after rewinding replaces the edits ahead of that position.

From Python, read `viewer.editor.history` and `viewer.editor.history_position`. Call `viewer.editor.seek(0)` to move to the start or `viewer.editor.seek(len(viewer.editor.history))` to move to the end. Extensions can name an edit with `editor.execute(command, label="Move supports")`.

History belongs to the current editing session. Opening or creating a document starts a new timeline. Calling `viewer.refresh_scene()` after editing Core directly also resets the timeline. A `.compasscene` archive saves the scenes and all document items at the current position, including unplaced items.

## Edit from Python

Use the running Viewer's editor for changes that should appear in Undo history. In a script that already has a Viewer and a scene occurrence, update the object from the GUI thread.

```pycon
>>> from compas_desktop.editor import SetObjectAttribute
>>> viewer.editor.execute(SetObjectAttribute("show", {occurrence.guid: False}))  # doctest: +SKIP
True
```

The editor notifies the Viewer as soon as the command succeeds. After a direct Core edit, call `viewer.refresh_scene()` to rebuild the display. A separate process can edit a saved archive, and the Viewer picks up that version when you reopen the file.

## Cutting planes

Under **View → Cutting Planes**, choose **Add Section** to show a surface intersection or **Add Clip** to also retain the geometry on and opposite the plane normal. Both actions open the **Cutting Planes** tab. Each row shows its type and has a visibility checkbox. Enabled clips combine to retain geometry inside all their half-spaces. Section outlines follow those same limits. With only sections enabled, the viewport shows their outlines.

Select a plane to edit its name, type, normal, and offset in **Cutting Plane Settings** below the list. Drag the divider to resize the settings area. The **Offset** is the signed distance from the world origin along the unit normal, in scene units. **Reverse Normal** swaps the retained side while keeping the plane in place. Below the settings group, click **Apply** to update the preview or **Remove** to delete the selected plane. These commands and the selected plane's visibility controls are also under **View → Cutting Planes**. **Hide All Cutting Planes** restores the full view and keeps the entries available in the tab.

Set **Line Weight** in pixels and choose a **Line Color** for the selected Section or Clip. Choose a **Fill Color** to fill closed areas of the cut. Open contours stay as lines and holes stay clear. Click **Clear** beside the fill color to remove it, then click **Apply**. The same styling is used for exports.

Click a section outline to select its source occurrence. Distance measurement can snap to section endpoints and retained vertices. The cut uses the displayed surface tessellation and respects visibility and isolation. Grid guides and annotations retain their own display controls. The preview is transient and clears when you open another document. Scene items and exported geometry remain intact.

### Export a section or clip

Select a plane in the sidebar and choose **View → Cutting Planes → Export Selected Plane…**. Each export evaluates the selected plane independently, using the current object visibility and isolation.

- **Section** writes an orthographic SVG with editable outlines and optional fills on a transparent background. Coordinates are measured in scene units, with the drawing facing the plane from its normal side.
- **Clip** writes a PNG showing the cut outline and the retained scene behind it. Choose **Orthographic** for a parallel view or **Perspective** for depth. Both views look square onto the plane. The image uses the current render mode and viewport background, with geometry framed to fit. The image contains scene geometry and cut outlines. Grid, annotation, and selection overlays belong to the interactive viewport.

World Z appears up on vertical cuts. Near-horizontal cuts use world Y. The menu exports PNGs at 1600 × 1200 pixels. Set the image size from Python when you need another resolution.

From Python, set a list of named entries using Core `Plane` objects.

```pycon
>>> from compas.geometry import Plane
>>> from compas_desktop import CutMode
>>> from compas_desktop import CuttingPlane
>>> floor = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Floor section", line_weight=3, line_color=(0.2, 0.3, 0.5), fill_color=(0.8, 0.85, 0.9))
>>> east = CuttingPlane(Plane([1.5, 0, 0], [1, 0, 0]), CutMode.CLIP, "East clip")
>>> viewer.set_cutting_planes([floor, east])  # doctest: +SKIP
>>> from pathlib import Path
>>> viewer.export_cutting_plane(floor.guid, Path("floor.svg"))  # doctest: +SKIP
>>> viewer.export_cutting_plane(east.guid, Path("east.png"), perspective=True, size=(2400, 1800))  # doctest: +SKIP
>>> viewer.set_cutting_planes([])  # doctest: +SKIP
```

## Measure geometry

Choose **Analysis → Measure Distance** and hover near a target to see its snap marker. Click to set the first point, then follow the temporary line as you move the cursor to the second. Targets include visible XY grid intersections, displayed point markers, and original vertices of lines, polylines, polygons, boxes, meshes, polygonal surfaces, VolMeshes, and BReps. The line and distance stay anchored to the two points. Press Escape or turn off **Measure Distance** to clear them.

Select one object for **Measure Area** or **Measure Volume**. Results use the object's full scene placement and are reported in scene units, squared or cubed as appropriate. VolMesh area follows the exterior boundary. Volume requires an enclosed solid. Area sampled from curved geometry is labeled as estimated. Measurements are temporary and leave the document unchanged.

## Annotations

New text, arrows, and dimensions use magenta by default. Change their color in **Appearance**. Temporary measurements use a theme-specific blue.

Choose **Annotations → Show Annotations** to open the tab for text, arrows, and distance dimensions. **Edit Settings…** opens the inspector for the selected row. Select an annotation in the tree or viewport to highlight it and open **Annotation Settings** below the tree. The inspector shows the applicable sections under **Info**, **Precision**, **Appearance**, and **Alignment**. Set **Visible** under **Info**, or use **Show Selected** and **Hide Selected** in the **Annotations** menu. These edits support Undo and Redo. Use Shift-click in the viewport to toggle an annotation in the selection. Selecting a group highlights its visible members. Click empty viewport space to clear the selection. Double-click a name to rename it.

With a [Core checkout that supports annotation groups](installation.md), select annotation rows and choose **Annotations → Groups → Group Selected…**. Collapse a group using its disclosure arrow. Hiding a group hides its members in the viewport. Each member keeps its own visibility setting. Use **Move to Group…** or **Remove from Group** in the Groups menu or the tree’s context menu. **Ungroup** removes the selected group and keeps its annotations. Group edits support Undo and Redo and are saved in the scene archive.

Use **Annotations → Add Text…** or **Add Arrow…** to enter coordinates. Choose **Add Fixed Distance Dimension** and click two snap points to save a dimension at those world coordinates.

Choose **Annotations → Add Associative Distance Dimension**, then hover and click two targets in the viewport. The tool snaps to points, positions along lines, graph nodes, and mesh or VolMesh vertices. After the first click, hovering over a second target previews the distance. The second click saves the dimension and selects it. The endpoints follow their referenced geometry when it moves or changes. Press **Esc** to cancel before the second click.

The **Analysis → Measure Distance** action shows a temporary measurement.

From Python, attach text, arrows, or dimensions to a Core Scene with `scene.add_annotation()` before opening Desktop. In the open Viewer, use `viewer.add_annotation(entry)` with a Core `SceneAnnotation` to record an undoable edit. An associative dimension created with a Core `ComponentAnchor` follows its referenced scene occurrence. The sidebar reports unresolved dimensions. Save the scene as a `.compasscene` archive to reopen the annotations and their authored settings.

The [annotations example](../examples/working-with-annotations.md) opens the tab with a text label, an arrow, and both dimension types.

```sh
uv run python docs/examples/annotations.py
```
