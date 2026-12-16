# Display Settings

Select an occurrence in the **Scene** tab to see the editable controls for its geometry. Open the standard Viewer with no file path to see the named survey objects below. The [example scripts](../examples/index.md) open additional scenes.

## Default colors

The base color defaults to blue-gray. Faces and surface fills inherit it. Automatic edge and stroke colors mix a light base 40% toward black and a dark base 25% toward white. Vertex and endpoint markers use a 50% mix in the same direction. Changing the base color updates its automatic channels.

Click a channel swatch to set an explicit color. Click **Auto** to inherit from the base color again. On indexed geometry, per-component colors take priority over the channel color and survive both edits.

New meshes show faces, two-pixel edges, and five-pixel vertex markers by default. You can toggle each channel independently. Saved colors, sizes, and visibility are read from existing scenes.

## Points and planar geometry

Select **Survey point** in the bundled example to edit the marker's **Point size**, **Base color**, and **Visible** settings. Point size is measured in logical pixels.

Select **Survey line** to edit **Stroke width**, **Stroke color**, **Base color**, and **Visible**. A one-pixel stroke can be picked by clicking within four logical pixels of its centerline.

Select **Survey circle** or **Survey ellipse** to edit the stroke and center marker independently. The stroke uses **Stroke color** and **Stroke width**. The optional center marker starts hidden and uses **Center color** and **Center size**.

Select **Survey arc** to edit **Visible**, **Base color**, and **Stroke width**. **Show endpoints** toggles the start and end markers. **Endpoint color** and **Endpoint size** style them. The example enables the markers. Coincident endpoints appear as a single marker. The saved scene retains the analytic arc, including its frame, radius, and endpoint angles.

Select **Survey parabola** or **Survey hyperbola** to edit the stroke and its displayed span. **Start parameter** and **End parameter** default to `-1` and `1`. They use local x-coordinates for a parabola and hyperbolic parameters for a hyperbola. **Show endpoints** displays the ends of that span. Each Core hyperbola represents one signed branch. To display both branches, add one occurrence for each sign.

Select **Survey polyline** to edit its ordered path's **Stroke color** and **Stroke width**. **Survey polygon** has independent **Show fill** and **Show boundary** controls, with **Base color** for the fill and **Boundary color** and **Boundary width** for the perimeter. Wireframe displays the original perimeter for a polygon with a visible fill.

Select **Survey polygonal surface** to edit its vertex, edge, and face visibility and key sets. The two quads share one real edge. Wireframe shows that edge and their perimeters. Shaded modes triangulate the visible faces for drawing, and scene files retain the original face loops.

## Parametric curves and surfaces

Open **Parametric curves** to try a Bézier and a LineCurve. **Resolution** sets the number of stroke segments over the native parameter domain. The stroke and endpoint markers can be shown independently. The Viewer also draws NURBS curves through the active Core NURBS backend. Saved scenes retain the analytic curves.

Open **Parametric surfaces** to try a planar patch and a smoothly lit cylindrical surface. **Show fill**, **Show boundary**, and **Show isocurves** control their drawing independently. **Show boundary** includes geometric edges and periodic seams, using the **Boundary color** and **Boundary width** for both. **U resolution** and **V resolution** set the sampling along the native parameter directions. Surfaces with a periodic axis use at least three intervals around each loop and at least two along a nonperiodic axis to span possible poles. Wireframe outlines filled surfaces with their boundaries and seams and also shows any enabled interior isocurves. Conical, spherical, toroidal, and NURBS surfaces use the same settings. NURBS evaluation uses the active Core backend. Saved scenes retain the analytic surfaces. To display polygon faces and edges, add the result of `surface.to_polygonal_surface()` to the scene.

## Solids

Run `docs/examples/shapes.py` to try a box, cylinder, cone, sphere, capsule, and torus. The curved portions use smooth lighting and the planar faces and caps stay flat. **Show edges** shows box creases, cap rims, and one seam per periodic direction, with the same strokes used for Wireframe. Boxes have an independent **Show vertices** toggle, with **Vertex size** and **Vertex color** for the corner markers. Saved scenes retain the analytic solids. Add `shape.to_polygonal_surface()` to the scene to work with its sampled faces and edges.

With COMPAS OCC installed, run `docs/examples/breps.py` to try a capped cylinder and a trimmed face with a hole. **Show edges** draws outer and inner trims, shared edges, and seams. **Show vertices** marks the topological vertices. Both overlays are off by default, and picking either selects the BRep. Wireframe outlines a visible fill with the topological edges. Save uses the model units declared by the BRep. The example configures the OCC reader for **Open Document**. From a terminal, use `python -m compas_desktop --brep-backend occ scene.compasscene` to reopen the same archive.

## Graphs and volumetric meshes

Run `docs/examples/graphs.py` to view a spatial graph. Use Object Settings to control node and edge visibility and styling. Click a displayed node or edge to select the graph.

Run `docs/examples/volmeshes.py` to compare a volumetric grid with its middle slice. Shared cell faces draw once, and each edge appears once even when its key is supplied in both directions. **Show cells** draws the faces of the selected cells, while **Show faces** adds explicitly selected faces and takes precedence for their color. **Show edges** and **Show vertices** control their own sets. Wireframe includes enabled vertex markers and edge strokes along with the face perimeters.

Open the **Reference geometry** group to try a Frame, Plane, and Vector. Frame **Axis length** sets the length of its red X, green Y, and blue Z axes. **Show origin** displays the frame origin. Plane **Base size** sets the side length of its square display patch. **Show base** controls the fill, perimeter, and base point together. **Show normal** draws an independent arrow from that point. A Vector starts at its **Anchor**, entered as `[x, y, z]` in item coordinates. **Show anchor** displays a marker at that point. Vector and normal arrowheads are viewport overlays with a consistent screen size.

Click a color square to open the color picker. A split square indicates mixed colors in the selection. For meshes, **Show vertices**, **Show edges**, and **Show faces** switch their respective sets on or off. Enter `All` in a key field for the whole channel, `[1, 3]` to select vertices or faces, or `[[1, 2], [4, 5]]` to select edges by their endpoint keys. Turning a channel off preserves its set. Channel color squares edit the default display colors and preserve per-component overrides.

**PlanarRegion** has separate **Show fill** and **Show boundary** settings. The boundaries include the perimeter and every hole loop. **Polyhedron** exposes the indexed face, edge, and vertex controls used by polygonal surfaces. **Pointcloud** uses **Show points**, **Point size**, and the base color, with selection at the occurrence level.

When converting a solid such as a box into a mesh for the Viewer, use `box.to_polygonal_surface().to_mesh()` to preserve its original face boundaries. Wireframe follows the topology of the mesh supplied to the scene.
