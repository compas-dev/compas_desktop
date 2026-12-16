"""Draw the fixed face, edge, and vertex topology of an analytic box."""

from itertools import pairwise
from math import dist
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from compas.colors import Color
from compas.geometry import Box
from compas.geometry import transform_points_numpy
from compas.scene import BoxObject
from compas.tolerance import TOL

from .scene_colors import channel_color
from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive

if TYPE_CHECKING:
    from compas.scene import ShapeObject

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
    box = target.box if isinstance(target, BoxObject) else target.shape
    if not isinstance(box, Box):
        raise TypeError("The box renderer requires a Box binding.")
    corners = [tuple(point) for point in box.points]
    unique = list(dict.fromkeys(corners))
    keys = [unique.index(point) for point in corners]
    world = transform_points_numpy(unique, target.worldtransformation)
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
    faces = _colored_rows(world[triangles], color)
    face_vertex_keys = tuple(quad for quad in quads for _ in range(2)) if show_vertices else ()

    edges = None
    if (target.show_edges or target.show_fill) and target.edge_width > 0:
        pairs = dict.fromkeys(tuple(sorted((a, b))) for side in sides for a, b in pairwise((*side, side[0])) if dist(unique[a], unique[b]) > TOL.absolute)
        if pairs:
            edge_keys = tuple(key for pair in pairs for key in pair)
            rows = _colored_rows(world[list(edge_keys)], channel_color(target, "edge_color"))
            edges = ComponentDrawing(target.guid, Primitive.LINES, rows, target.edge_width, vertex_keys=edge_keys if show_vertices else None)
    components = [edges] if target.show_edges and edges is not None else []
    outline = (lambda: edges) if edges is not None and target.show_fill and not target.show_edges else None
    snap_points = ()
    if isinstance(target, BoxObject) and show_vertices:
        rows = _colored_rows(world, channel_color(target, "vertex_color"))
        components.append(ComponentDrawing(target.guid, Primitive.POINTS, rows, target.vertex_size, vertex_keys=tuple(range(len(world)))))
    elif len(faces) or components:
        snap_points = (world.astype(np.float32),)
    return ObjectDrawing(faces, tuple(components), outline, snap_points=snap_points, face_vertex_keys=face_vertex_keys)


def _colored_rows(points: NDArray[np.float64], color: Color) -> "VertexRows":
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
