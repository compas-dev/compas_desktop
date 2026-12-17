"""Convert indexed meshes and polygonal surfaces into drawing rows."""

from collections.abc import Callable
from collections.abc import Sequence
from functools import partial
from typing import cast

import numpy as np

from compas.colors import ColorDict
from compas.datastructures import Mesh
from compas.geometry import triangulate_polygon
from compas.itertools import pairwise
from compas.linalg import transform_points_numpy
from compas.scene import MeshObject
from compas.scene import PolygonalSurfaceObject
from compas.scene import PolyhedronObject
from compas.typing import RealInput

from .scene_drawing import ComponentDrawing
from .scene_drawing import FaceVertexKeys
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive
from .scene_drawing import VertexRows
from .snap_query import AnchorPoints

type IndexedSurfaceObject = MeshObject | PolygonalSurfaceObject | PolyhedronObject
type VertexCoordinates = Callable[[int], Sequence[RealInput]]
type FaceVertices = Callable[[int], Sequence[int]]


def _rows(target: IndexedSurfaceObject, points: Sequence[Sequence[RealInput]], colors: Sequence[Sequence[float]]) -> VertexRows:
    """Convert local surface coordinates and component colors to world-space vertex rows.

    Parameters
    ----------
    target
        The Core scene occurrence being converted to drawing data.
    points
        The local XYZ coordinates to transform.
    colors
        One normalized RGB triple per point.

    Returns
    -------
    VertexRows
        The world-space XYZ and RGB rows used for drawing.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
    >>> mesh_object = MeshObject(item=mesh)
    >>> rows = _rows(mesh_object, [(0, 0, 0)], [(1, 0, 0)])
    >>> rows.tolist()
    [[0.0, 0.0, 0.0, 1.0, 0.0, 0.0]]

    """
    if not points:
        return np.empty((0, 6), dtype=np.float32)
    positions = transform_points_numpy(np.asarray(points), target.worldtransformation)
    return np.column_stack((positions, colors)).astype(np.float32)


class MeshRenderer:
    """Prepare faces, edges, and vertices using the occurrence's Core settings.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
    >>> mesh_object = MeshObject(item=mesh)
    >>> drawing = MeshRenderer.draw(mesh_object)
    >>> drawing.faces.shape
    (36, 6)

    """

    @staticmethod
    def draw(target: IndexedSurfaceObject) -> ObjectDrawing:
        """Prepare enabled channels and retain the keys of displayed mesh vertices.

        Parameters
        ----------
        target
            The Core scene occurrence being converted to drawing data.

        Returns
        -------
        ObjectDrawing
            Triangles and enabled point and line batches for the occurrence.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
        >>> mesh_object = MeshObject(item=mesh)
        >>> drawing = MeshRenderer.draw(mesh_object)
        >>> drawing.faces.shape
        (36, 6)

        """
        vertex_coordinates: VertexCoordinates
        face_vertices: FaceVertices
        if isinstance(target, MeshObject):
            mesh = target.item
            if not isinstance(mesh, Mesh):
                raise TypeError(f"MeshObject {target.name!r} requires a Mesh binding. Received {type(mesh).__name__}.")
            vertex_coordinates = mesh.vertex_coordinates
            face_vertices = mesh.face_vertices
        else:
            surface = target.surface
            vertex_coordinates = surface.vertices.__getitem__
            face_vertices = surface.faces.__getitem__

        faces, face_points, point_keys, face_vertex_keys = MeshRenderer._faces(target, vertex_coordinates, face_vertices)
        components = MeshRenderer._components(target, vertex_coordinates)
        snap_points = (face_points, *(batch.rows[:, :3] for batch in components if batch.primitive is Primitive.LINES))
        anchors = None
        if isinstance(target, MeshObject):
            vertices = dict(zip(point_keys, face_points, strict=True))
            for batch in components:
                if batch.vertex_keys is not None:
                    vertices.update(zip(batch.vertex_keys, batch.rows[:, :3], strict=True))
            if vertices:
                anchors = AnchorPoints(target.guid, "vertex", np.asarray(list(vertices.values()), dtype=np.float32), tuple(vertices))
        return ObjectDrawing(
            faces,
            components,
            partial(MeshRenderer._face_outline, target, vertex_coordinates, face_vertices),
            snap_points=snap_points,
            face_vertex_keys=face_vertex_keys,
            anchors=anchors,
        )

    @staticmethod
    def _face_outline(target: IndexedSurfaceObject, vertex_coordinates: VertexCoordinates, face_vertices: FaceVertices) -> ComponentDrawing | None:
        """Prepare the Wireframe edges and retain their endpoint keys.

        Parameters
        ----------
        target
            The occurrence providing face visibility and edge appearance.
        vertex_coordinates
            Lookup of local coordinates by vertex key.
        face_vertices
            Lookup of the original vertex loop by face key.

        Returns
        -------
        ComponentDrawing | None
            The face edges that are outside the authored edge batch, if any.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
        >>> mesh_object = MeshObject(item=mesh, show_edges=False)
        >>> outline = MeshRenderer._face_outline(mesh_object, mesh.vertex_coordinates, mesh.face_vertices)
        >>> outline.rows.shape
        (24, 6)

        """
        if not target.show_faces:
            return None

        # Key by the undirected edge and retain one face's edge orientation.
        edges = {}
        for face in target.selected_faces():
            keys = face_vertices(face)
            edges.update({(min(u, v), max(u, v)): (u, v) for u, v in pairwise([*keys, *keys[:1]])})
        if target.show_edges and target.edge_width > 0:
            for u, v in target.selected_edges():
                edges.pop((min(u, v), max(u, v)), None)
        if not edges:
            return None

        edge_colors = cast(ColorDict, target.edge_color)
        points = [vertex_coordinates(key) for edge in edges.values() for key in edge]
        colors = [edge_colors[edge].rgb for edge in edges.values() for _ in range(2)]
        width = target.edge_width if target.edge_width > 0 else 1.0
        keys = tuple(key for edge in edges.values() for key in edge) if target.show_vertices and target.vertex_size > 0 else None
        return ComponentDrawing(target.guid, Primitive.LINES, _rows(target, points, colors), width, vertex_keys=keys)

    @staticmethod
    def _faces(target: IndexedSurfaceObject, vertex_coordinates: VertexCoordinates, face_vertices: FaceVertices) -> tuple[VertexRows, VertexRows, tuple[int, ...], FaceVertexKeys]:
        """Triangulate faces and retain the keys of their original vertices.

        Parameters
        ----------
        target
            The Core scene occurrence being converted to drawing data.
        vertex_coordinates
            Lookup of local coordinates by vertex key.
        face_vertices
            Lookup of the original vertex loop by face key.

        Returns
        -------
        tuple[VertexRows, VertexRows, tuple[int, ...], FaceVertexKeys]
            Triangle rows, unique vertex positions and keys, and each triangle's source polygon keys when markers are enabled.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
        >>> mesh_object = MeshObject(item=mesh)
        >>> face_rows, face_points, _, _ = MeshRenderer._faces(mesh_object, mesh.vertex_coordinates, mesh.face_vertices)
        >>> face_rows.shape, face_points.shape
        ((36, 6), (8, 3))

        """
        points = []
        colors = []
        source_vertices = {}
        face_vertex_keys = []
        track_markers = target.show_vertices and target.vertex_size > 0
        # These Core descriptors return ColorDict on reads and accept color inputs on writes.
        face_colors = cast(ColorDict, target.face_color)
        vertex_colors = cast(ColorDict, target.vertex_color)
        for face in target.selected_faces() if target.show_faces else ():
            keys = face_vertices(face)
            corners = [vertex_coordinates(key) for key in keys]
            source_vertices.update(zip(keys, corners))
            triangles = [(0, 1, 2)] if len(keys) == 3 else triangulate_polygon(corners)
            if track_markers:
                face_vertex_keys.extend((tuple(keys),) * len(triangles))
            for triangle in triangles:
                for index in triangle:
                    points.append(corners[index])
                    color = vertex_colors[keys[index]] if target.use_vertex_colors else face_colors[face]
                    colors.append(color.rgb)
        vertices = np.asarray(list(source_vertices.values())).reshape(-1, 3)
        snap_points = transform_points_numpy(vertices, target.worldtransformation).astype(np.float32) if len(vertices) else np.empty((0, 3), dtype=np.float32)
        return _rows(target, points, colors), snap_points, tuple(source_vertices), tuple(face_vertex_keys)

    @staticmethod
    def _components(target: IndexedSurfaceObject, vertex_coordinates: VertexCoordinates) -> tuple[ComponentDrawing, ...]:
        """Prepare enabled edges and markers with their original topology keys.

        Parameters
        ----------
        target
            The Core scene occurrence being converted to drawing data.
        vertex_coordinates
            Lookup of local coordinates by vertex key.

        Returns
        -------
        tuple[ComponentDrawing, ...]
            The enabled edge and vertex batches.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
        >>> mesh_object = MeshObject(item=mesh)
        >>> mesh_object.show_edges = True
        >>> batches = MeshRenderer._components(mesh_object, mesh.vertex_coordinates)
        >>> any(batch.primitive is Primitive.LINES for batch in batches)
        True

        """
        edges = target.selected_edges() if target.show_edges else ()
        vertices = target.selected_vertices() if target.show_vertices else ()
        components = []
        if edges and target.edge_width > 0:
            keys = tuple(key for edge in edges for key in edge)
            points = [vertex_coordinates(key) for key in keys]
            edge_colors = cast(ColorDict, target.edge_color)
            colors = [edge_colors[edge].rgb for edge in edges for _ in range(2)]
            components.append(ComponentDrawing(target.guid, Primitive.LINES, _rows(target, points, colors), target.edge_width, vertex_keys=keys))
        if vertices and target.vertex_size > 0:
            points = [vertex_coordinates(key) for key in vertices]
            vertex_colors = cast(ColorDict, target.vertex_color)
            colors = [vertex_colors[key].rgb for key in vertices]
            components.append(ComponentDrawing(target.guid, Primitive.POINTS, _rows(target, points, colors), target.vertex_size, vertex_keys=tuple(vertices)))
        return tuple(components)
