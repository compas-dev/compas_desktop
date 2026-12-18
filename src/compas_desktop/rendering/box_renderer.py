"""Draw the fixed face, edge, and vertex topology of an analytic box."""

from itertools import pairwise
from math import dist
from typing import TYPE_CHECKING

import numpy as np

from compas.colors import Color
from compas.geometry import Box
from compas.linalg import transform_points
from compas.scene import BoxObject
from compas.tolerance import TOL

from .edge_surfaces import EdgeIncidence
from .scene_colors import channel_color
from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import ObjectPlacement
from .scene_drawing import Primitive

if TYPE_CHECKING:
    from compas.geometry import Transformation
    from compas.scene import ShapeObject
    from compas.typing import FloatingArray

    from .scene_drawing import VertexRows


def draw_box(target: "BoxObject | ShapeObject") -> ObjectDrawing:
    """Draw flat faces, unique edges, and optional markers at the box corners.

    Parameters
    ----------
    target
        The box occurrence or a legacy shape occurrence bound to a box.

    Returns
    -------
    ObjectDrawing
        The enabled channels with source keys for depth-tested vertex overlays.

    Examples
    --------
    >>> target = BoxObject(Box(), show_vertices=True)
    >>> drawing = draw_box(target)
    >>> [len(batch.rows) for batch in drawing.components]
    [24, 8]

    """
    return prepare_box(target)(target.worldtransformation)


def prepare_box(target: "BoxObject | ShapeObject") -> ObjectPlacement:
    """Prepare the box's local corners, topology, edge supports, and authored appearance.

    Parameters
    ----------
    target
        The box occurrence or legacy shape occurrence bound to a box.

    Returns
    -------
    ObjectPlacement
        A function that places the prepared box channels in world coordinates.

    Examples
    --------
    >>> target = BoxObject(Box())
    >>> prepare_box(target)(target.worldtransformation).faces.shape
    (36, 6)

    """
    box = target.box if isinstance(target, BoxObject) else target.shape
    if not isinstance(box, Box):
        raise TypeError("The box renderer requires a Box binding.")
    corners = [tuple(point) for point in box.points]
    unique = list(dict.fromkeys(corners))
    keys = [unique.index(point) for point in corners]
    points = np.asarray(unique, dtype=np.float64)
    face_loops = (box.bottom, box.front, box.right, box.back, box.left, box.top)
    sides = tuple(tuple(keys[index] for index in face) for face in face_loops)
    show_vertices = isinstance(target, BoxObject) and target.show_vertices and target.vertex_size > 0
    color = target.color or Color.white()

    quads = ()
    if target.show_fill:
        collapsed = box.dimensions.count(0)
        if not collapsed:
            quads = sides
        elif collapsed == 1:
            quads = ((sides[4], sides[1], sides[0])[box.dimensions.index(0)],)
    triangles = [key for a, b, c, d in quads for key in (a, b, c, a, c, d)]
    face_vertex_keys = tuple(quad for quad in quads for _ in range(2)) if show_vertices else ()

    edge_keys = ()
    edge_surfaces = None
    if (target.show_edges or target.show_fill) and target.edge_width > 0:
        pairs = dict.fromkeys(tuple(sorted((a, b))) for side in sides for a, b in pairwise((*side, side[0])) if dist(unique[a], unique[b]) > TOL.absolute)
        edge_keys = tuple(key for pair in pairs for key in pair)
        if target.show_edges and quads:
            incidence = EdgeIncidence(zip(edge_keys[::2], edge_keys[1::2], strict=True))
            for quad in quads:
                incidence.add_face(quad, ((0, 1, 2), (0, 2, 3)))
            edge_surfaces = incidence.pack(unique.__getitem__)
    edge_color = channel_color(target, "edge_color") if edge_keys else None
    vertex_color = channel_color(target, "vertex_color") if show_vertices else None
    guid = target.guid
    show_edges, show_fill, edge_width = target.show_edges, target.show_fill, target.edge_width
    vertex_size = target.vertex_size if isinstance(target, BoxObject) else 0.0

    def place(transform: "Transformation") -> ObjectDrawing:
        """Place the enabled box channels at the supplied transformation.

        Parameters
        ----------
        transform
            The box occurrence's world transformation.

        Returns
        -------
        ObjectDrawing
            Transformed geometry, topology, and snap points.

        Examples
        --------
        >>> prepare_box(target)(target.worldtransformation)  # doctest: +SKIP

        """
        world = transform_points(points, transform, use_numpy=True)
        faces = _colored_rows(world[triangles], color)
        edges = None
        if edge_color is not None:
            rows = _colored_rows(world[list(edge_keys)], edge_color)
            surfaces = edge_surfaces.transformed(transform) if edge_surfaces is not None else None
            edges = ComponentDrawing(guid, Primitive.LINES, rows, edge_width, vertex_keys=edge_keys if show_vertices else None, edge_surfaces=surfaces)
        components = [edges] if show_edges and edges is not None else []
        outline = (lambda: edges) if edges is not None and show_fill and not show_edges else None
        snap_points = ()
        if vertex_color is not None:
            rows = _colored_rows(world, vertex_color)
            components.append(ComponentDrawing(guid, Primitive.POINTS, rows, vertex_size, vertex_keys=tuple(range(len(world)))))
        elif len(faces) or components:
            snap_points = (world.astype(np.float32),)
        return ObjectDrawing(faces, tuple(components), outline, snap_points=snap_points, face_vertex_keys=face_vertex_keys)

    return place


def _colored_rows(points: "FloatingArray", color: Color) -> "VertexRows":
    """Pack world-space positions with the uniform display color of a channel.

    Parameters
    ----------
    points
        World-space XYZ coordinates for the channel.
    color
        The color shared by the rows.

    Returns
    -------
    VertexRows
        Rows containing XYZ coordinates and RGB values.

    Examples
    --------
    >>> _colored_rows(np.zeros((1, 3)), Color.red()).tolist()
    [[0.0, 0.0, 0.0, 1.0, 0.0, 0.0]]

    """
    return np.column_stack((points, np.broadcast_to(color.rgb, points.shape))).astype(np.float32)
