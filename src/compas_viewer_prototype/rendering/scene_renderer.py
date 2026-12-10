"""Choose a renderer for each visible Core scene object."""

from collections.abc import Callable
from functools import singledispatch
from uuid import UUID

import numpy as np

from compas.geometry import Brep
from compas.scene import ArcObject
from compas.scene import BoxObject
from compas.scene import BrepObject
from compas.scene import CircleObject
from compas.scene import CurveObject
from compas.scene import EllipseObject
from compas.scene import FrameObject
from compas.scene import GeometryObject
from compas.scene import GraphObject
from compas.scene import Group
from compas.scene import HyperbolaObject
from compas.scene import LineObject
from compas.scene import MeshObject
from compas.scene import ParabolaObject
from compas.scene import PlanarRegionObject
from compas.scene import PlaneObject
from compas.scene import PointcloudObject
from compas.scene import PointObject
from compas.scene import PolygonalSurfaceObject
from compas.scene import PolygonObject
from compas.scene import PolyhedronObject
from compas.scene import PolylineObject
from compas.scene import Scene
from compas.scene import SceneObject
from compas.scene import ShapeObject
from compas.scene import SurfaceObject
from compas.scene import VectorObject
from compas.scene import VolMeshObject

from .box_renderer import draw_box
from .brep_renderer import draw_brep
from .conic_renderer import draw_closed_conic
from .graph_renderer import draw_graph
from .mesh_renderer import MeshRenderer
from .point_renderer import draw_point
from .point_renderer import draw_pointcloud
from .polygon_renderer import draw_polygon
from .reference_renderer import draw_frame
from .reference_renderer import draw_plane
from .reference_renderer import draw_vector
from .scene_drawing import ObjectDrawing
from .scene_drawing import SceneDrawing
from .shape_renderer import draw_shape
from .stroke_renderer import draw_arc
from .stroke_renderer import draw_curve
from .stroke_renderer import draw_line
from .stroke_renderer import draw_polyline
from .stroke_renderer import draw_unbounded_conic
from .surface_renderer import draw_surface
from .volmesh_renderer import draw_volmesh


def _unsupported(target: SceneObject) -> ObjectDrawing:
    """Draw older generic BRep bindings or report an unsupported occurrence.

    Parameters
    ----------
    target
        The Core scene occurrence being converted to drawing data.

    Returns
    -------
    ObjectDrawing
        The drawing for a generic BRep occurrence.

    Examples
    --------
    >>> _unsupported(SceneObject(name="Unsupported"))
    Traceback (most recent call last):
        ...
    TypeError: No renderer for SceneObject 'Unsupported'.

    """
    if type(target) is GeometryObject and isinstance(target.item, Brep):
        return draw_brep(target)
    raise TypeError(f"No renderer for {type(target).__name__} {target.name!r}.")


class SceneRenderer:
    """Convert a scene to drawing data using per-instance registrations.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> class WallObject(MeshObject):
    ...     pass
    >>> renderer = SceneRenderer()
    >>> renderer.register(WallObject, MeshRenderer.draw)
    >>> scene = Scene(context="ViewerPrototype")
    >>> _ = scene.add_object(WallObject(item=Box(1, 1, 1).to_polygonal_surface().to_mesh()))
    >>> renderer.draw(scene).vertices.shape
    (36, 6)

    """

    def __init__(self) -> None:
        """Create a scene renderer with the stock drawing registrations.

        Examples
        --------
        >>> renderer = SceneRenderer()
        >>> renderer.draw(Scene(context="ViewerPrototype")).vertices.shape
        (0, 6)

        """
        self._draw = singledispatch(_unsupported)
        self.register(MeshObject, MeshRenderer.draw)
        self.register(GraphObject, draw_graph)
        self.register(VolMeshObject, draw_volmesh)
        self.register(PolygonalSurfaceObject, MeshRenderer.draw)
        self.register(PolyhedronObject, MeshRenderer.draw)
        self.register(BrepObject, draw_brep)
        self.register(BoxObject, draw_box)
        self.register(ShapeObject, draw_shape)
        self.register(SurfaceObject, draw_surface)
        self.register(PointObject, draw_point)
        self.register(PointcloudObject, draw_pointcloud)
        self.register(LineObject, draw_line)
        self.register(CurveObject, draw_curve)
        self.register(ArcObject, draw_arc)
        self.register(CircleObject, draw_closed_conic)
        self.register(EllipseObject, draw_closed_conic)
        self.register(HyperbolaObject, draw_unbounded_conic)
        self.register(ParabolaObject, draw_unbounded_conic)
        self.register(PolygonObject, draw_polygon)
        self.register(PlanarRegionObject, draw_polygon)
        self.register(PolylineObject, draw_polyline)
        self.register(FrameObject, draw_frame)
        self.register(PlaneObject, draw_plane)
        self.register(VectorObject, draw_vector)

    def register[T: SceneObject](self, scene_object_type: type[T], draw: Callable[[T], ObjectDrawing]) -> None:
        """Associate a scene-object type with a function that prepares its drawing.

        Parameters
        ----------
        scene_object_type
            The Core scene-object class handled by the draw function.
        draw
            The callable that converts an occurrence into drawing data.

        Examples
        --------
        >>> class WallObject(MeshObject):
        ...     pass
        >>> renderer = SceneRenderer()
        >>> renderer.register(WallObject, MeshRenderer.draw)

        """
        if scene_object_type in self._draw.registry:
            raise ValueError(f"Renderer already registered for {scene_object_type.__name__}.")
        self._draw.register(scene_object_type, draw)

    def supports(self, scene_object_type: type[SceneObject]) -> bool:
        """Return whether a Core scene-object type has a drawing implementation.

        Parameters
        ----------
        scene_object_type
            The scene-object class to check, including any registered base classes.

        Returns
        -------
        bool
            Whether the type resolves to a registered drawing function.

        Examples
        --------
        >>> SceneRenderer().supports(PointObject)
        True

        """
        return self._draw.dispatch(scene_object_type) is not _unsupported

    def draw(self, scene: Scene, *, include: frozenset[UUID] | None = None, wireframe: bool = False) -> SceneDrawing:
        """Build world-space drawing data, retaining ownership and marker topology.

        Parameters
        ----------
        scene
            The Core scene.
        include
            The occurrence IDs to draw, or None to include every visible occurrence.
        wireframe
            Whether to draw face outlines instead of filled triangles.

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
        batches = []
        normal_batches = []
        ranges = {}
        components = []
        snap_points = []
        face_vertex_keys = {}
        start = 0
        for obj in scene.objects:
            if include is not None and obj.guid not in include:
                continue
            if isinstance(obj, Group) or not obj.show or any(not parent.show for parent in obj.ancestors):
                continue
            drawing = self.draw_object(obj)
            rows = drawing.faces
            channels = drawing.wireframe() if wireframe else drawing.components
            components.extend(channels)
            if channels or (len(rows) and not wireframe):
                snap_points.extend(drawing.snap_points)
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
        return SceneDrawing(vertices, ranges, tuple(components), normals, tuple(snap_points), face_vertex_keys)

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
        >>> occurrence = PointObject(item=Point(0, 0, 0))
        >>> len(SceneRenderer().draw_object(occurrence).components)
        1

        """
        drawing = self._draw(obj)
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
