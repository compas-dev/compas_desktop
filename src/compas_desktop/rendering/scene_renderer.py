"""Assemble Desktop drawing batches from registered Core scene operations."""

from collections.abc import Callable
from collections.abc import Iterable
from dataclasses import dataclass
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np

from compas.geometry import Brep
from compas.geometry import GaussianSplats
from compas.scene import BoxObject
from compas.scene import GeometryObject
from compas.scene import Group
from compas.scene import MeshObject
from compas.scene import PolygonalSurfaceObject
from compas.scene import PolyhedronObject
from compas.scene import Scene
from compas.scene import SceneObject
from compas.scene import SceneOperationNotRegisteredError
from compas.scene import get_scene_operation

from ..config import CuttingPlane
from ..plugins import DESKTOP_CONTEXT
from ..plugins import _draw_generic_geometry
from ..plugins import _scene_draw
from ..plugins import _stock_draw_handlers
from .box_renderer import draw_box
from .box_renderer import prepare_box
from .edge_surfaces import EdgeSurfaces
from .mesh_renderer import MeshRenderer
from .plane_cut import cut_object_drawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import ObjectPlacement
from .scene_drawing import Primitive
from .scene_drawing import SceneDrawing

if TYPE_CHECKING:
    from compas.data import Data
    from compas.geometry import Plane

    from ..config import CutMode

type SceneDraw = Callable[[Scene | None, SceneObject, object], Iterable[ObjectDrawing] | None]


@dataclass(frozen=True, slots=True)
class PlacementBatch:
    """Record the fixed layout for one occurrence in a combined scene drawing.

    Parameters
    ----------
    components, snap_points, anchors, anchor_lines, splats
        Indices for the occurrence in each drawing channel.
    place
        A local geometry template, when the registered handler supports one.

    Examples
    --------
    >>> batch = PlacementBatch(range(2, 3), range(0), range(0), range(0), range(0), None)
    >>> list(batch.components)
    [2]

    """

    components: range
    snap_points: range
    anchors: range
    anchor_lines: range
    splats: range
    place: ObjectPlacement | None


class SceneRenderer:
    """Convert a Core scene to Desktop drawing data using registered handlers.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> scene = Scene(context=DESKTOP_CONTEXT)
    >>> _ = scene.add(Box(1, 1, 1))
    >>> SceneRenderer().draw(scene).vertices.shape
    (36, 6)

    """

    def supports(self, scene_object_type: type[SceneObject], *, item: "Data | None" = None) -> bool:
        """Return whether a Core scene-object type has a drawing implementation.

        Parameters
        ----------
        scene_object_type
            The scene-object class to check, including any registered base classes.
        item
            The bound item for types sharing the generic geometry handler.

        Returns
        -------
        bool
            Whether the type resolves to a registered drawing function.

        Examples
        --------
        >>> from compas.scene import PointObject
        >>> SceneRenderer().supports(PointObject)
        True

        """
        try:
            handler = get_scene_operation(DESKTOP_CONTEXT, scene_object_type, "draw")
        except SceneOperationNotRegisteredError:
            return False
        if handler is _draw_generic_geometry:
            return scene_object_type is GeometryObject and isinstance(item, (GaussianSplats, Brep))
        return True

    def draw(
        self,
        scene: Scene,
        *,
        include: frozenset[UUID] | None = None,
        wireframe: bool = False,
        cut: tuple["Plane", "CutMode"] | None = None,
        cuts: tuple[CuttingPlane | tuple["Plane", "CutMode"], ...] = (),
        placements: dict[UUID, PlacementBatch] | None = None,
    ) -> SceneDrawing:
        """Build world-space drawing data, retaining ownership, topology, and anchor references.

        Parameters
        ----------
        scene
            The Core scene.
        include
            The occurrence IDs to draw, or None to include every visible occurrence.
        wireframe
            Whether to draw face outlines instead of filled triangles.
        cut
            A single world-space plane and display mode, appended to `cuts` when supplied.
        cuts
            The ordered active cutting planes as styled entries or plain plane and mode pairs.
        placements
            Optional output for the fixed layout and local templates of an uncut stock drawing.

        Returns
        -------
        SceneDrawing
            The combined drawing and its per-object ownership information.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> drawing = SceneRenderer().draw(scene)
        >>> occurrence.guid in drawing.object_guids
        True

        """
        if cut is not None:
            cuts = (*cuts, cut)
        entries = tuple(entry if isinstance(entry, CuttingPlane) else CuttingPlane(entry[0], entry[1], entry[1].value) for entry in cuts)
        layout: dict[UUID, PlacementBatch] = {}
        cache_layout = placements is not None and not entries
        batches = []
        normal_batches = []
        ranges = {}
        components = []
        splats = []
        snap_points = []
        face_vertex_keys = {}
        anchors = []
        anchor_lines = []
        start = 0
        for obj in scene.objects:
            if include is not None and obj.guid not in include:
                continue
            if isinstance(obj, Group) or not obj.show or any(not parent.show for parent in obj.ancestors):
                continue
            place = None
            if cache_layout:
                handler = self._draw_handler(obj)
                if handler not in _stock_draw_handlers:
                    cache_layout = False
                    layout.clear()
                elif isinstance(obj, (MeshObject, PolygonalSurfaceObject, PolyhedronObject)) and handler is _scene_draw(MeshRenderer.draw):
                    place = MeshRenderer.prepare(obj)
                elif isinstance(obj, BoxObject) and handler is _scene_draw(draw_box):
                    place = prepare_box(obj)
            drawing = self.draw_object(obj) if place is None else place(obj.worldtransformation)
            if entries:
                drawing = cut_object_drawing(drawing, obj.guid, entries, wireframe=wireframe)
            rows = drawing.faces
            channels = drawing.wireframe() if wireframe else drawing.components
            component_start, splat_start = len(components), len(splats)
            snap_start, anchor_start, line_start = len(snap_points), len(anchors), len(anchor_lines)
            components.extend(channels)
            splats.extend(drawing.splats)
            if channels or (len(rows) and not wireframe):
                snap_points.extend(drawing.snap_points)
                if drawing.anchors is not None and len(drawing.anchors.positions):
                    anchors.append(drawing.anchors)
                if drawing.anchor_line is not None:
                    anchor_lines.append(drawing.anchor_line)
            if cache_layout:
                layout[obj.guid] = PlacementBatch(
                    range(component_start, len(components)),
                    range(snap_start, len(snap_points)),
                    range(anchor_start, len(anchors)),
                    range(line_start, len(anchor_lines)),
                    range(splat_start, len(splats)),
                    place,
                )
            if wireframe:
                continue
            if len(rows):
                batches.append(rows)
                ranges[obj.guid] = range(start, start + len(rows))
                if drawing.face_vertex_keys:
                    face_vertex_keys[obj.guid] = drawing.face_vertex_keys
                if drawing.normals is not None:
                    normal_batches.append((ranges[obj.guid], drawing.normals))
                start += len(rows)
        vertices = np.concatenate(batches) if batches else np.empty((0, 6), dtype=np.float32)
        normals = None
        if normal_batches:
            normals = np.zeros((len(vertices), 3), dtype=np.float32)
            for span, batch in normal_batches:
                normals[span.start : span.stop] = batch
        if placements is not None:
            placements.clear()
            placements.update(layout)
        return SceneDrawing(vertices, ranges, tuple(components), normals, tuple(snap_points), face_vertex_keys, tuple(anchors), tuple(anchor_lines), tuple(splats))

    def update_placements(
        self,
        scene: Scene,
        drawing: SceneDrawing,
        placements: dict[UUID, PlacementBatch],
        changed: frozenset[UUID],
        *,
        wireframe: bool,
    ) -> SceneDrawing | None:
        """Update affected world-space geometry while preserving its packed layout.

        Reuse component ranges only when their shape, draw state, and support offsets agree.

        Parameters
        ----------
        scene
            The scene after the placement edit.
        drawing
            The current uncut drawing. It remains safe for readers of the previous view.
        placements
            Layout and local mesh templates recorded while preparing the drawing.
        changed
            Occurrence IDs affected by the placement edit, including descendants.
        wireframe
            Whether the drawing uses source outlines in place of faces.

        Returns
        -------
        SceneDrawing | None
            A drawing with updated geometry, or None when the scene needs a new layout.

        Examples
        --------
        >>> from compas.geometry import Box, Translation
        >>> scene = Scene()
        >>> box = scene.add(Box(1, 1, 1))
        >>> renderer = SceneRenderer()
        >>> placements = {}
        >>> drawing = renderer.draw(scene, placements=placements)
        >>> box.transformation = Translation.from_vector([1, 0, 0])
        >>> moved = renderer.update_placements(scene, drawing, placements, frozenset({box.guid}), wireframe=False)
        >>> moved is not None and np.allclose(moved.vertices[:, 0], drawing.vertices[:, 0] + 1)
        True

        """
        faces, normals = drawing.vertices, drawing.normals
        components, snap_points = list(drawing.components), list(drawing.snap_points)
        anchors, anchor_lines = list(drawing.anchors), list(drawing.anchor_lines)
        for guid in changed.intersection(placements):
            layout = placements[guid]
            obj = scene.object(guid)
            local = layout.place
            updated = self.draw_object(obj) if local is None else local(obj.worldtransformation)
            channels = updated.wireframe() if wireframe else updated.components
            span = drawing.ranges.get(guid, range(0))
            if updated.splats or layout.splats or (not wireframe and len(updated.faces) != len(span)):
                return None
            has_geometry = bool(channels or span)
            points = updated.snap_points if has_geometry else ()
            anchor = (updated.anchors,) if has_geometry and updated.anchors is not None and len(updated.anchors.positions) else ()
            line = (updated.anchor_line,) if has_geometry and updated.anchor_line is not None else ()
            if (len(channels), len(points), len(anchor), len(line)) != (len(layout.components), len(layout.snap_points), len(layout.anchors), len(layout.anchor_lines)):
                return None
            for index, batch in zip(layout.components, channels, strict=True):
                if not batch.has_same_layout(components[index]):
                    return None
                components[index] = batch
            snap_points[layout.snap_points.start : layout.snap_points.stop] = points
            anchors[layout.anchors.start : layout.anchors.stop] = anchor
            anchor_lines[layout.anchor_lines.start : layout.anchor_lines.stop] = line
            if span:
                if updated.face_vertex_keys != drawing.face_vertex_keys.get(guid, ()) or (normals is None and updated.normals is not None):
                    return None
                if faces is drawing.vertices:
                    faces = faces.copy()
                faces[span.start : span.stop] = updated.faces
                if normals is not None:
                    if normals is drawing.normals:
                        normals = normals.copy()
                    normals[span.start : span.stop] = updated.normals if updated.normals is not None else 0.0
        return replace(
            drawing, vertices=faces, normals=normals, components=tuple(components), snap_points=tuple(snap_points), anchors=tuple(anchors), anchor_lines=tuple(anchor_lines)
        )

    def draw_object(self, obj: SceneObject) -> ObjectDrawing:
        """Prepare and validate the drawing for one scene occurrence.

        Derive incident triangle support for strokes whose handler supplies
        only coordinates. This also applies to drawing handlers from extensions.
        Groups contribute an empty drawing.

        Parameters
        ----------
        obj
            A scene object with its item bound.

        Returns
        -------
        ObjectDrawing
            The configured faces, strokes, and markers.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import PointObject
        >>> occurrence = PointObject(item=Point(0, 0, 0))
        >>> len(SceneRenderer().draw_object(occurrence).components)
        1

        """
        if isinstance(obj, Group):
            return ObjectDrawing(np.empty((0, 6), dtype=np.float32), ())
        handler = self._draw_handler(obj)
        results = list(handler(obj.scene, obj, self) or ())
        if len(results) != 1 or not isinstance(results[0], ObjectDrawing):
            raise TypeError(f"Renderer for {obj.name!r} must return one ObjectDrawing.")
        drawing = results[0]
        rows = drawing.faces
        if rows.dtype != np.float32:
            raise TypeError(f"Renderer for {obj.name!r} must return float32 triangle data.")
        if rows.shape != (len(rows), 6) or len(rows) % 3:
            raise ValueError(f"Renderer for {obj.name!r} must return complete triangles with XYZ and RGB.")
        if drawing.normals is not None:
            if drawing.normals.dtype != np.float32:
                raise TypeError(f"Renderer for {obj.name!r} must return float32 normals.")
            if drawing.normals.shape != (len(rows), 3):
                raise ValueError(f"Renderer for {obj.name!r} must return one XYZ normal per face row.")
        if len(rows):
            triangles = rows[:, :3].reshape(-1, 3, 3)
            components = list(drawing.components)
            for index, batch in enumerate(components):
                if batch.primitive is Primitive.LINES and batch.edge_surfaces is None:
                    segments = batch.rows[:, :3].reshape(-1, 2, 3)
                    if (supports := EdgeSurfaces.from_triangles(segments, triangles)) is not None:
                        components[index] = replace(batch, edge_surfaces=supports)
            drawing = replace(drawing, components=tuple(components))
        return drawing

    @staticmethod
    def _draw_handler(obj: SceneObject) -> SceneDraw:
        """Resolve the registered Desktop drawing handler for an occurrence.

        Parameters
        ----------
        obj
            The occurrence whose operation is required.

        Returns
        -------
        SceneDraw
            The resolved scene operation.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import PointObject
        >>> callable(SceneRenderer._draw_handler(PointObject(Point(0, 0, 0))))
        True

        """
        try:
            return get_scene_operation(DESKTOP_CONTEXT, type(obj), "draw")
        except SceneOperationNotRegisteredError as error:
            raise TypeError(f"No renderer for {type(obj).__name__} {obj.name!r}.") from error
