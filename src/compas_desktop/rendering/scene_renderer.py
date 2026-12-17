"""Assemble Desktop drawing batches from registered Core scene operations."""

from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np

from compas.geometry import Brep
from compas.geometry import GaussianSplats
from compas.scene import GeometryObject
from compas.scene import Group
from compas.scene import Scene
from compas.scene import SceneObject
from compas.scene import SceneOperationNotRegisteredError
from compas.scene import get_scene_operation

from ..config import CuttingPlane
from ..plugins import DESKTOP_CONTEXT
from ..plugins import _draw_generic_geometry
from .plane_cut import cut_object_drawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import SceneDrawing

if TYPE_CHECKING:
    from compas.data import Data
    from compas.geometry import Plane

    from ..config import CutMode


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
            drawing = self.draw_object(obj)
            if entries:
                drawing = cut_object_drawing(drawing, obj.guid, entries, wireframe=wireframe)
            rows = drawing.faces
            channels = drawing.wireframe() if wireframe else drawing.components
            components.extend(channels)
            splats.extend(drawing.splats)
            if channels or (len(rows) and not wireframe):
                snap_points.extend(drawing.snap_points)
                if drawing.anchors is not None and len(drawing.anchors.positions):
                    anchors.append(drawing.anchors)
                if drawing.anchor_line is not None:
                    anchor_lines.append(drawing.anchor_line)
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
        return SceneDrawing(vertices, ranges, tuple(components), normals, tuple(snap_points), face_vertex_keys, tuple(anchors), tuple(anchor_lines), tuple(splats))

    def draw_object(self, obj: SceneObject) -> ObjectDrawing:
        """Prepare and validate the drawing for one scene occurrence.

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
        try:
            handler = get_scene_operation(DESKTOP_CONTEXT, type(obj), "draw")
        except SceneOperationNotRegisteredError as error:
            raise TypeError(f"No renderer for {type(obj).__name__} {obj.name!r}.") from error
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
        return drawing
