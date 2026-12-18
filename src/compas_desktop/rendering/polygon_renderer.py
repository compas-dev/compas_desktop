"""Draw the authored fill and boundary loops of planar geometry."""

from functools import partial
from typing import TYPE_CHECKING

import numpy as np

from compas.colors import Color
from compas.linalg import transform_points
from compas.scene import PlanarRegionObject

from .sampled_drawing import sampled_strokes
from .scene_colors import channel_color
from .scene_drawing import ObjectDrawing
from .stroke_renderer import stroke_component

if TYPE_CHECKING:
    from compas.scene import PolygonObject


def draw_polygon(target: "PolygonObject | PlanarRegionObject") -> ObjectDrawing:
    """Prepare planar fill, original boundary strokes, and snap vertices.

    Parameters
    ----------
    target
        The occurrence supplying the polygon or planar region, placement, and display settings.

    Returns
    -------
    ObjectDrawing
        The enabled fill and perimeter, including interior loops of a planar region.

    Examples
    --------
    >>> from compas.geometry import Polygon
    >>> from compas.scene import Scene
    >>> polygon = Polygon([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]])
    >>> drawing = draw_polygon(Scene().add(polygon, show_boundary=False))
    >>> drawing.faces.shape
    (6, 6)
    >>> drawing.wireframe()[0].rows.shape
    (8, 6)

    """
    if isinstance(target, PlanarRegionObject):
        item = target.region
        paths = [np.asarray([tuple(point) for point in [*loop.points, loop.points[0]]], dtype=np.float64) for loop in item.boundaries]
        boundary = partial(sampled_strokes, target, paths, channel_color(target, "boundary_color"), target.boundary_width)
    else:
        item = target.polygon
        if len(item.points) < 3:
            return ObjectDrawing(np.empty((0, 6), dtype=np.float32), ())
        boundary = partial(stroke_component, target, [*item.points, item.points[0]], target.boundary_width, color=channel_color(target, "boundary_color"))
    faces = np.empty((0, 6), dtype=np.float32)

    if target.show_fill:
        tessellation = item.triangulated()
        vertices = np.asarray(tessellation.vertices, dtype=np.float64)
        positions = transform_points(vertices, target.worldtransformation)
        positions = positions[np.asarray(tessellation.triangles, dtype=np.intp).reshape(-1)]
        color = target.color or Color.white()
        faces = np.column_stack((positions, np.broadcast_to(color.rgb, positions.shape))).astype(np.float32)

    stroke = boundary() if target.show_boundary else None
    components = (stroke,) if stroke is not None else ()
    snap_points = (faces[:, :3], *(batch.rows[:, :3] for batch in components))
    return ObjectDrawing(faces, components, boundary if target.show_fill and not target.show_boundary else None, snap_points=snap_points)
