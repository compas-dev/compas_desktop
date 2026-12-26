# Display Settings

Select an occurrence in the **Scene** tab to see the editable controls for its geometry. Open the standard Viewer with no file path to see the named survey objects below. The [example scripts](../examples/index.md) open additional scenes.

## Default colors

The base color defaults to blue-gray. Faces and surface fills inherit it. Automatic edge and line colors mix a light base 40% toward black and a dark base 25% toward white. Vertex and endpoint markers use a 50% mix in the same direction. Changing the base color updates its automatic channels.

| Scene channel | Default base | Example dark base |
| --- | --- | --- |
| Base color, faces, and fills | <span class="color-swatch" style="background-color: #AAB8C8" aria-hidden="true"></span> `#AAB8C8` | <span class="color-swatch" style="background-color: #32455C" aria-hidden="true"></span> `#32455C` |
| Automatic edges and lines | <span class="color-swatch" style="background-color: #666E78" aria-hidden="true"></span> `#666E78` | <span class="color-swatch" style="background-color: #657485" aria-hidden="true"></span> `#657485` |
| Automatic vertices and endpoints | <span class="color-swatch" style="background-color: #555C64" aria-hidden="true"></span> `#555C64` | <span class="color-swatch" style="background-color: #98A2AE" aria-hidden="true"></span> `#98A2AE` |

Text, arrows, and permanent dimensions default to magenta <span class="color-swatch" style="background-color: #FF00FF" aria-hidden="true"></span> `#FF00FF`. These swatches and the previews below use the automatic-color defaults in Core revision `d7cbb95`.

Click a channel swatch to set an explicit color. Click **Auto** to inherit from the base color again. On indexed geometry, per-component colors take priority over the channel color and survive both edits.

New meshes show faces, two-pixel edges, and five-pixel square vertex markers by default. You can toggle each channel independently. Saved colors, sizes, and visibility are read from existing scenes.

## Mesh colormaps

Select a mesh and choose **Color Map…** under **Object Settings → Color**, or **Scene → Color Mesh by Vertex Data…**. Choose a numeric vertex attribute and a palette. The data range uses the lowest and highest finite values, with the midpoint color for constant data. Set fixed bounds to compare separate meshes on the same scale. Values outside those bounds use the nearest end color, and missing or non-finite values use the default vertex color.

The Viewer interpolates these colors across visible faces and uses them for visible vertex markers. Clear the selection to see the colors without the selection tint. **Flat Color** displays the palette without shading.

Enable **Show color scale in viewport** and click **Apply** to display the mesh name, data source, palette, and numeric range. The scale stays visible after deselection while the mesh displays its mapped colors. If several visible meshes have a scale enabled, the Viewer prefers the selected mesh.

Reopen **Color Map…** to see the applied settings or choose **Remove Color Map** to restore the previous vertex colors and face interpolation. **Apply** and **Remove Color Map** are undoable. Desktop documents save both the applied settings and the resulting colors. For older documents with only baked vertex colors, **Clear Vertex Colors** clears the per-vertex overrides and keeps the default vertex color.

Apply the map again when the source values change. From Python, pass the attribute name or a callable that receives a COMPAS mesh vertex key. A callable can return `None` for a vertex with no value. Supply a COMPAS `ColorMap` to use a custom palette. The dialog labels values supplied by a callable as **Computed values** and lets you show their scale or remove their map.

```pycon
>>> viewer.color_mesh_vertices(occurrence, "temperature", colormap="plasma", value_range=(20, 80), show_legend=True)  # doctest: +SKIP
>>> viewer.color_mesh_vertices(occurrence, lambda key: occurrence.mesh.vertex_coordinates(key)[2])  # doctest: +SKIP
```

## Theme colors

Choose **View → Theme…** to switch between **Light**, **Dark**, and **System**. These previews show the same scene in both themes. The window, grid, and sidebar take their colors from the theme. Both meshes keep their base colors and automatic edge and vertex colors.

<div class="theme-previews" markdown="1">

<figure markdown="1">

[![Light Viewer with two meshes, magenta labels, and a selected yellow reference point](images/display-theme-light.png)](images/display-theme-light.png)
<figcaption>Light mode</figcaption>

</figure>

<figure markdown="1">

[![Dark Viewer with the same two meshes, magenta labels, and selected yellow reference point](images/display-theme-dark.png)](images/display-theme-dark.png)
<figcaption>Dark mode</figcaption>

</figure>

</div>

### Window and sidebar

| Role | Light | Dark |
| --- | --- | --- |
| Window and toolbar | <span class="color-swatch" style="background-color: #F1F3F5" aria-hidden="true"></span> `#F1F3F5` | <span class="color-swatch" style="background-color: #212832" aria-hidden="true"></span> `#212832` |
| Panel background | <span class="color-swatch" style="background-color: #FFFFFF" aria-hidden="true"></span> `#FFFFFF` | <span class="color-swatch" style="background-color: #171D25" aria-hidden="true"></span> `#171D25` |
| Tree rows | <span class="color-swatch" style="background-color: #F7F8FA" aria-hidden="true"></span> `#F7F8FA` | <span class="color-swatch" style="background-color: #171D25" aria-hidden="true"></span> `#171D25` |
| Table and tree headers | <span class="color-swatch" style="background-color: #E7EDF4" aria-hidden="true"></span> `#E7EDF4` | <span class="color-swatch" style="background-color: #26313E" aria-hidden="true"></span> `#26313E` |
| Settings canvas | <span class="color-swatch" style="background-color: #EEF2F7" aria-hidden="true"></span> `#EEF2F7` | <span class="color-swatch" style="background-color: #202731" aria-hidden="true"></span> `#202731` |
| Settings groups | <span class="color-swatch" style="background-color: #FFFFFF" aria-hidden="true"></span> `#FFFFFF` | <span class="color-swatch" style="background-color: #2A343F" aria-hidden="true"></span> `#2A343F` |
| Editable text and numbers | <span class="color-swatch" style="background-color: #F1F3F5" aria-hidden="true"></span> `#F1F3F5` | <span class="color-swatch" style="background-color: #212832" aria-hidden="true"></span> `#212832` |
| Sidebar buttons | <span class="color-swatch" style="background-color: #DFE7F0" aria-hidden="true"></span> `#DFE7F0` | <span class="color-swatch" style="background-color: #334154" aria-hidden="true"></span> `#334154` |
| Sidebar divider | <span class="color-swatch" style="background-color: #8792A1" aria-hidden="true"></span> `#8792A1` | <span class="color-swatch" style="background-color: #718199" aria-hidden="true"></span> `#718199` |
| Text | <span class="color-swatch" style="background-color: #242B35" aria-hidden="true"></span> `#242B35` | <span class="color-swatch" style="background-color: #E0E6F0" aria-hidden="true"></span> `#E0E6F0` |
| Accent and selected rows | <span class="color-swatch" style="background-color: #245DC1" aria-hidden="true"></span> `#245DC1` | <span class="color-swatch" style="background-color: #8AB4FF" aria-hidden="true"></span> `#8AB4FF` |
| Text on the accent | <span class="color-swatch" style="background-color: #FFFFFF" aria-hidden="true"></span> `#FFFFFF` | <span class="color-swatch" style="background-color: #172132" aria-hidden="true"></span> `#172132` |

Sidebar splitter handles and the dock divider use a shared seven-pixel thickness. They use the sidebar divider color at rest and the accent color on hover.

Group disclosure arrows in the Scene and Annotations trees use the same foreground colors as their row labels, including on selected rows.

### Viewport

| Role | Light | Dark |
| --- | --- | --- |
| Background | <span class="color-swatch" style="background-color: #EBEDF0" aria-hidden="true"></span> `#EBEDF0` | <span class="color-swatch" style="background-color: #151B22" aria-hidden="true"></span> `#151B22` |
| Grid lines | <span class="color-swatch" style="background-color: #D6DBE0" aria-hidden="true"></span> `#D6DBE0` | <span class="color-swatch" style="background-color: #293340" aria-hidden="true"></span> `#293340` |
| X axis | <span class="color-swatch" style="background-color: #BA4D52" aria-hidden="true"></span> `#BA4D52` | <span class="color-swatch" style="background-color: #D16B70" aria-hidden="true"></span> `#D16B70` |
| Y axis | <span class="color-swatch" style="background-color: #478759" aria-hidden="true"></span> `#478759` | <span class="color-swatch" style="background-color: #61AD7D" aria-hidden="true"></span> `#61AD7D` |
| Selection highlight | <span class="color-swatch" style="background-color: #FFFF00" aria-hidden="true"></span> `#FFFF00` | <span class="color-swatch" style="background-color: #FFFF00" aria-hidden="true"></span> `#FFFF00` |
| Temporary measurements and snap indicators | <span class="color-swatch" style="background-color: #2166C1" aria-hidden="true"></span> `#2166C1` | <span class="color-swatch" style="background-color: #77B5FF" aria-hidden="true"></span> `#77B5FF` |

Use **View → Viewport Colors…** to override the background, grid, axes, or selection highlight. **Use Theme** restores the selected theme's value for that role. See [Appearance and Viewport](../customisation/appearance.md) to set these from Python.

## Points and planar geometry

Select **Survey point** in the bundled example to edit the marker's **Point size**, **Base color**, and **Visible** settings. Standalone points and point clouds use round markers. Point size is the diameter in logical pixels.

Select **Survey line** to edit **Line width**, **Line color**, **Base color**, and **Visible**. A one-pixel line can be picked by clicking within four logical pixels of its centerline.

Line edges and round point marker outlines are antialiased at the framebuffer's pixel scale. Line width and point size still set the nominal size used for drawing and picking.

Select **Survey circle** or **Survey ellipse** to edit the outline and center marker independently. The outline uses **Show lines**, **Line color**, and **Line width**. The optional center marker starts hidden and uses **Center color** and **Center size**.

Select **Survey arc** to edit **Visible**, **Base color**, and **Line width**. **Show endpoints** toggles the start and end markers. **Endpoint color** and **Endpoint size** style them. The example enables the markers. Coincident endpoints appear as a single marker. The saved scene retains the analytic arc, including its frame, radius, and endpoint angles.

Select **Survey parabola** or **Survey hyperbola** to edit the line style and the displayed span. **Start parameter** and **End parameter** default to `-1` and `1`. They use local x-coordinates for a parabola and hyperbolic parameters for a hyperbola. **Show endpoints** displays the ends of that span. Each Core hyperbola represents one signed branch. To display both branches, add one occurrence for each sign.

Select **Survey polyline** to edit its ordered path's **Line color** and **Line width**. **Survey polygon** has independent **Show fill** and **Show boundary** controls, with **Base color** for the fill and **Boundary color** and **Boundary width** for the perimeter. Wireframe displays the original perimeter for a polygon with a visible fill.

Select **Survey polygonal surface** to edit its vertex, edge, and face visibility and key sets. The two quads share one real edge. Wireframe shows that edge and their perimeters. Shaded modes triangulate the visible faces for drawing, and scene files retain the original face loops.

## Parametric curves and surfaces

Open **Parametric curves** to try a Bézier and a LineCurve. **Resolution** sets the number of line segments over the native parameter domain. **Show lines** and **Show endpoints** can be toggled independently. The Viewer also draws NURBS curves through the active Core NURBS backend. Saved scenes retain the analytic curves.

Open **Parametric surfaces** to try a planar patch and a smoothly lit cylindrical surface. **Show fill**, **Show boundary**, and **Show isocurves** control their drawing independently. **Show boundary** includes geometric edges and periodic seams, using the **Boundary color** and **Boundary width** for both. **U resolution** and **V resolution** set the sampling along the native parameter directions. Surfaces with a periodic axis use at least three intervals around each loop and at least two along a nonperiodic axis to span possible poles. Wireframe outlines filled surfaces with their boundaries and seams and also shows any enabled interior isocurves. Conical, spherical, toroidal, and NURBS surfaces use the same settings. NURBS evaluation uses the active Core backend. Saved scenes retain the analytic surfaces. To display polygon faces and edges, add the result of `surface.to_polygonal_surface()` to the scene.

## Solids

Run `docs/examples/shapes.py` to try a box, cylinder, cone, sphere, capsule, and torus. The curved portions use smooth lighting and the planar faces and caps stay flat. **Show edges** shows box creases, cap rims, and one seam per periodic direction, with the same strokes used for Wireframe. Boxes have an independent **Show vertices** toggle, with **Vertex size** and **Vertex color** for the corner markers. Saved scenes retain the analytic solids. Add `shape.to_polygonal_surface()` to the scene to work with its sampled faces and edges.

Run `docs/examples/breps.py` to try a capped cylinder and a trimmed face with a hole. **Show edges** draws outer and inner trims, shared edges, and seams. **Show vertices** marks the topological vertices. Both overlays are off by default, and picking either selects the BRep. Wireframe outlines a visible fill with the topological edges. Save uses the model units declared by the BRep. **Open Document** uses the installed Open CASCADE reader automatically. From a terminal, use `python -m compas_desktop scene.compasscene` to reopen the same archive.

## Graphs and volumetric meshes

Run `docs/examples/graphs.py` to view a spatial graph. Use Object Settings to control node and edge visibility and styling. Click a displayed node or edge to select the graph.

Run `docs/examples/volmeshes.py` to compare a volumetric grid with its middle slice. Shared cell faces draw once, and each edge appears once even when its key is supplied in both directions. **Show cells** draws the faces of the selected cells, while **Show faces** adds explicitly selected faces and takes precedence for their color. **Show edges** and **Show vertices** control their own sets. Wireframe includes enabled vertex markers and edge strokes along with the face perimeters.

Open the **Reference geometry** group to try a Frame, Plane, and Vector. Frame **Axis length** sets the length of its red X, green Y, and blue Z axes. **Show origin** displays the frame origin. Plane **Base size** sets the side length of its square display patch. **Show base** controls the fill, perimeter, and base point together. **Show normal** draws an independent arrow from that point. A Vector starts at its **Anchor**, entered as `[x, y, z]` in item coordinates. **Show anchor** displays a marker at that point. Vector and normal arrowheads are viewport overlays with a consistent screen size.

Click a color square to open the color picker. A split square indicates mixed colors in the selection. For meshes, **Show vertices**, **Show edges**, and **Show faces** switch their respective sets on or off. Enter `All` in a key field for the whole channel, `[1, 3]` to select vertices or faces, or `[[1, 2], [4, 5]]` to select edges by their endpoint keys. Turning a channel off preserves its set. Channel color squares edit the default display colors and preserve per-component overrides.

**PlanarRegion** has separate **Show fill** and **Show boundary** settings. The boundaries include the perimeter and every hole loop. **Polyhedron** exposes the indexed face, edge, and vertex controls used by polygonal surfaces. **Pointcloud** uses **Show points**, **Point size**, and the base color, with selection at the occurrence level.

When converting a solid such as a box into a mesh for the Viewer, use `box.to_polygonal_surface().to_mesh()` to preserve its original face boundaries. Wireframe follows the topology of the mesh supplied to the scene.
