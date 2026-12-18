"""Convert indexed meshes and polygonal surfaces into drawing rows."""

from collections.abc import Callable
from collections.abc import Sequence
from dataclasses import dataclass
from dataclasses import replace
from functools import cache
from typing import TYPE_CHECKING
from typing import cast

import numpy as np
from numpy.typing import NDArray

from compas.colors import ColorDict
from compas.datastructures import Mesh
from compas.geometry import triangulate_polygon
from compas.itertools import pairwise
from compas.linalg import transform_points
from compas.scene import MeshObject
from compas.scene import PolygonalSurfaceObject
from compas.scene import PolyhedronObject
from compas.typing import RealNumber

from .edge_surfaces import EdgeIncidence
from .scene_drawing import ComponentDrawing
from .scene_drawing import FaceVertexKeys
from .scene_drawing import ObjectDrawing
from .scene_drawing import ObjectPlacement
from .scene_drawing import Primitive
from .scene_drawing import VertexRows
from .snap_query import AnchorPoints

if TYPE_CHECKING:
    from uuid import UUID

    from compas.geometry import Transformation

    from .edge_surfaces import EdgeSurfaces

type IndexedSurfaceObject = MeshObject | PolygonalSurfaceObject | PolyhedronObject
type VertexCoordinates = Callable[[int], Sequence[RealNumber]]
type FaceVertices = Callable[[int], Sequence[int]]


def _local_rows(points: Sequence[Sequence[RealNumber]], colors: Sequence[Sequence[float]]) -> NDArray[np.float64]:
    """Pack local coordinates and colors before converting to the viewport's float precision.

    Parameters
    ----------
    points
        The local XYZ coordinates.
    colors
        One normalized RGB triple per point.

    Returns
    -------
    NDArray[np.float64]
        Local XYZ and RGB rows.

    Examples
    --------
    >>> _local_rows([(0, 0, 0)], [(1, 0, 0)]).tolist()
    [[0.0, 0.0, 0.0, 1.0, 0.0, 0.0]]

    """
    return np.column_stack((np.asarray(points, dtype=np.float64), colors)) if points else np.empty((0, 6), dtype=np.float64)


def _world_rows(rows: NDArray[np.float64], transform: "Transformation") -> VertexRows:
    """Transform the coordinates of prepared mesh rows and carry their colors across.

    Parameters
    ----------
    rows
        Local XYZ and RGB rows.
    transform
        The occurrence's world transformation.

    Returns
    -------
    VertexRows
        World-space XYZ and RGB rows.

    Examples
    --------
    >>> from compas.geometry import Translation
    >>> _world_rows(_local_rows([(0, 0, 0)], [(1, 0, 0)]), Translation.from_vector([2, 0, 0])).tolist()
    [[2.0, 0.0, 0.0, 1.0, 0.0, 0.0]]

    """
    world = rows.astype(np.float32)
    if len(rows):
        world[:, :3] = transform_points(rows[:, :3], transform, use_numpy=True)
    return world


@dataclass(frozen=True, slots=True)
class _MeshComponent:
    """A mesh stroke or marker batch with local coordinates and source keys.

    Parameters
    ----------
    primitive
        Stroke or marker primitive.
    rows
        Local XYZ and RGB rows.
    size
        Logical line width or marker size.
    keys
        Source vertex keys for marker incidence.
    edge_surfaces
        Optional local support points of the incident face triangles.

    Examples
    --------
    >>> batch = _MeshComponent(Primitive.LINES, np.empty((0, 6)), 1.0, None)
    >>> batch.size
    1.0

    """

    primitive: Primitive
    rows: NDArray[np.float64]
    size: float
    keys: tuple[int, ...] | None
    edge_surfaces: "EdgeSurfaces | None" = None

    def placed(self, guid: "UUID", transform: "Transformation") -> ComponentDrawing:
        """Build the world-space component owned by an occurrence.

        Parameters
        ----------
        guid
            Owning occurrence identifier.
        transform
            The occurrence's world transformation.

        Returns
        -------
        ComponentDrawing
            The transformed stroke or marker batch.

        Examples
        --------
        >>> from uuid import uuid4
        >>> from compas.geometry import Transformation
        >>> batch = _MeshComponent(Primitive.POINTS, _local_rows([(0, 0, 0)], [(1, 0, 0)]), 1.0, (0,))
        >>> batch.placed(uuid4(), Transformation()).vertex_keys
        (0,)

        """
        surfaces = self.edge_surfaces.transformed(transform) if self.edge_surfaces is not None else None
        return ComponentDrawing(guid, self.primitive, _world_rows(self.rows, transform), self.size, vertex_keys=self.keys, edge_surfaces=surfaces)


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
        return MeshRenderer.prepare(target)(target.worldtransformation)

    @staticmethod
    def prepare(target: IndexedSurfaceObject) -> ObjectPlacement:
        """Prepare local mesh topology, positions, and appearance for repeated placement.

        Parameters
        ----------
        target
            Occurrence supplying the geometry and authored display settings.

        Returns
        -------
        ObjectPlacement
            A function that places the prepared geometry in world coordinates.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> target = MeshObject(item=Box(1, 1, 1).to_polygonal_surface().to_mesh())
        >>> MeshRenderer.prepare(target)(target.worldtransformation).faces.shape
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

        components = MeshRenderer._components(target, vertex_coordinates)
        edge_keys = components[0].keys if components and components[0].primitive is Primitive.LINES else None
        incidence = EdgeIncidence(zip(edge_keys[::2], edge_keys[1::2], strict=True)) if edge_keys and target.show_faces else None
        faces, points, point_keys, face_vertex_keys = MeshRenderer._faces(target, vertex_coordinates, face_vertices, incidence=incidence)
        if incidence is not None and (surfaces := incidence.pack(vertex_coordinates)) is not None:
            components = (replace(components[0], edge_surfaces=surfaces), *components[1:])
        guid = target.guid
        vertices = {}
        if isinstance(target, MeshObject):
            vertices.update(zip(point_keys, points, strict=True))
            for batch in components:
                if batch.keys is not None:
                    vertices.update(zip(batch.keys, batch.rows[:, :3], strict=True))
        anchors = np.asarray(list(vertices.values()), dtype=np.float64).reshape(-1, 3)
        anchor_keys = tuple(vertices)

        @cache
        def outline() -> _MeshComponent | None:
            """Prepare the template's original face edges when first drawn in Wireframe.

            Returns
            -------
            _MeshComponent | None
                The additional source edges, if the template needs any.

            Examples
            --------
            The first Wireframe drawing evaluates the outline factory.

            >>> MeshRenderer.draw(target).wireframe()  # doctest: +SKIP

            """
            return MeshRenderer._face_outline(target, vertex_coordinates, face_vertices)

        def place(transform: "Transformation") -> ObjectDrawing:
            """Project the prepared mesh channels and anchors onto the scene.

            Parameters
            ----------
            transform
                The occurrence's world transformation.

            Returns
            -------
            ObjectDrawing
                The renderer and interaction geometry at the new placement.

            Examples
            --------
            With a prepared mesh template, project its enabled channels.

            >>> MeshRenderer.prepare(target)(target.worldtransformation)  # doctest: +SKIP

            """
            world_components = tuple(batch.placed(guid, transform) for batch in components)
            face_points = transform_points(points, transform, use_numpy=True).astype(np.float32) if len(points) else np.empty((0, 3), dtype=np.float32)
            snap_points = (face_points, *(batch.rows[:, :3] for batch in world_components if batch.primitive is Primitive.LINES))
            placed_anchors = AnchorPoints(guid, "vertex", transform_points(anchors, transform, use_numpy=True).astype(np.float32), anchor_keys) if anchor_keys else None

            def placed_outline() -> ComponentDrawing | None:
                """Place the source outline used by Wireframe mode.

                Returns
                -------
                ComponentDrawing | None
                    The additional world-space strokes, if any.

                Examples
                --------
                >>> MeshRenderer.draw(target).wireframe()  # doctest: +SKIP

                """
                batch = outline()
                return batch.placed(guid, transform) if batch is not None else None

            return ObjectDrawing(
                _world_rows(faces, transform), world_components, placed_outline, snap_points=snap_points, face_vertex_keys=face_vertex_keys, anchors=placed_anchors
            )

        return place

    @staticmethod
    def _face_outline(target: IndexedSurfaceObject, vertex_coordinates: VertexCoordinates, face_vertices: FaceVertices) -> _MeshComponent | None:
        """Prepare the local Wireframe edges and retain their endpoint keys.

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
        _MeshComponent | None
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
        return _MeshComponent(Primitive.LINES, _local_rows(points, colors), width, keys)

    @staticmethod
    def _faces(
        target: IndexedSurfaceObject, vertex_coordinates: VertexCoordinates, face_vertices: FaceVertices, *, incidence: EdgeIncidence | None = None
    ) -> tuple[NDArray[np.float64], NDArray[np.float64], tuple[int, ...], FaceVertexKeys]:
        """Triangulate local faces and retain the keys of their original vertices.

        Parameters
        ----------
        target
            The Core scene occurrence being converted to drawing data.
        vertex_coordinates
            Lookup of local coordinates by vertex key.
        face_vertices
            Lookup of the original vertex loop by face key.
        incidence
            Optional registry for incident triangles on the displayed source edges.

        Returns
        -------
        tuple[NDArray[np.float64], NDArray[np.float64], tuple[int, ...], FaceVertexKeys]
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
            if incidence is not None:
                incidence.add_face(keys, triangles)
            if track_markers:
                face_vertex_keys.extend((tuple(keys),) * len(triangles))
            for triangle in triangles:
                for index in triangle:
                    points.append(corners[index])
                    color = vertex_colors[keys[index]] if target.use_vertex_colors else face_colors[face]
                    colors.append(color.rgb)
        vertices = np.asarray(list(source_vertices.values()), dtype=np.float64).reshape(-1, 3)
        return _local_rows(points, colors), vertices, tuple(source_vertices), tuple(face_vertex_keys)

    @staticmethod
    def _components(target: IndexedSurfaceObject, vertex_coordinates: VertexCoordinates) -> tuple[_MeshComponent, ...]:
        """Prepare enabled local edges and markers with their original topology keys.

        Parameters
        ----------
        target
            The Core scene occurrence being converted to drawing data.
        vertex_coordinates
            Lookup of local coordinates by vertex key.

        Returns
        -------
        tuple[_MeshComponent, ...]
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
            components.append(_MeshComponent(Primitive.LINES, _local_rows(points, colors), target.edge_width, keys))
        if vertices and target.vertex_size > 0:
            points = [vertex_coordinates(key) for key in vertices]
            vertex_colors = cast(ColorDict, target.vertex_color)
            colors = [vertex_colors[key].rgb for key in vertices]
            components.append(_MeshComponent(Primitive.POINTS, _local_rows(points, colors), target.vertex_size, tuple(vertices)))
        return tuple(components)
