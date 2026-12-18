"""Draw Core points and scene-object markers."""

from collections.abc import Iterable

import numpy as np

from compas.colors import Color
from compas.geometry import Point
from compas.linalg import transform_points
from compas.scene import PointcloudObject
from compas.scene import PointObject
from compas.scene import SceneObject

from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive
from .snap_query import AnchorPoints


def point_component(target: SceneObject, points: Iterable[Point], size: float, *, color: Color | None = None, round_points: bool = False) -> ComponentDrawing:
    """Create markers with the occurrence's placement and authored color.

    Parameters
    ----------
    target
        The occurrence supplying the owner GUID, world placement, and base color.
    points
        The marker positions in item coordinates.
    size
        The marker size in logical pixels.
    color
        The marker color. Defaults to the occurrence's base color.
    round_points
        Whether to draw circular markers.

    Returns
    -------
    ComponentDrawing
        The styled marker positions in world coordinates.

    Examples
    --------
    >>> occurrence = PointObject(Point(1, 0, 0))
    >>> point_component(occurrence, (occurrence.point,), 8).rows.shape
    (1, 6)

    """
    transform = target.worldtransformation
    color = color or target.color or Color.white()
    rows = np.array([(*point.transformed(transform), *color.rgb) for point in points], dtype=np.float32).reshape(-1, 6)
    return ComponentDrawing(target.guid, Primitive.POINTS, rows, size, round_points=round_points)


def draw_point(target: PointObject) -> ObjectDrawing:
    """Prepare the round marker with its world coordinates and anchor identity.

    Parameters
    ----------
    target
        The Core scene occurrence being converted to drawing data.

    Returns
    -------
    ObjectDrawing
        The styled point batch for the occurrence.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> occurrence = Scene().add(Point(1.0, 0.0, 0.0), point_size=8)
    >>> draw_point(occurrence).components[0].size
    8.0

    """
    marker = point_component(target, (target.point,), target.point_size, round_points=True)
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), (marker,), anchors=AnchorPoints(target.guid, "point", marker.rows[:, :3]))


def draw_pointcloud(target: PointcloudObject) -> ObjectDrawing:
    """Upload the cloud as one occurrence-owned batch of round, depth-tested markers.

    Parameters
    ----------
    target
        The occurrence supplying the cloud, placement, and point appearance.

    Returns
    -------
    ObjectDrawing
        A point batch when the cloud is visible and nonempty.

    Examples
    --------
    >>> from compas.geometry import Pointcloud
    >>> occurrence = PointcloudObject(Pointcloud([[0, 0, 0], [1, 0, 0]]), point_size=3)
    >>> draw_pointcloud(occurrence).components[0].rows.shape
    (2, 6)

    """
    faces = np.empty((0, 6), dtype=np.float32)
    cloud = target.pointcloud
    if not target.show_points or not len(cloud):
        return ObjectDrawing(faces, ())
    points = transform_points(np.asarray(cloud.points, dtype=np.float64), target.worldtransformation, use_numpy=True)
    rows = np.empty((len(points), 6), dtype=np.float32)
    rows[:, :3] = points
    rows[:, 3:] = (target.color or Color.white()).rgb
    return ObjectDrawing(faces, (ComponentDrawing(target.guid, Primitive.POINTS, rows, target.point_size, snap_enabled=False, round_points=True),))
