"""Draw Core reference geometry as scene-owned strokes, markers, and faces."""

import numpy as np

from compas.colors import Color
from compas.geometry import Frame
from compas.linalg import transform_points
from compas.scene import FrameObject
from compas.scene import PlaneObject
from compas.scene import VectorObject

from .point_renderer import point_component
from .scene_colors import channel_color
from .scene_drawing import ObjectDrawing
from .stroke_renderer import stroke_component


def draw_frame(target: FrameObject) -> ObjectDrawing:
    """Draw the frame's red X, green Y, and blue Z axes and optional origin.

    Parameters
    ----------
    target
        The occurrence supplying the frame, display size, and appearance.

    Returns
    -------
    ObjectDrawing
        The enabled axis strokes and origin marker in world coordinates.

    Examples
    --------
    >>> occurrence = FrameObject(item=Frame.worldXY(), axis_length=2)
    >>> draw_frame(occurrence).components[0].rows[-1, :3].tolist()
    [2.0, 0.0, 0.0]

    """
    frame = target.geometry
    components = []
    if target.show_origin and target.origin_size > 0:
        components.append(point_component(target, (frame.point,), target.origin_size, color=target.origin_color))
    if target.axis_width > 0 and target.axis_length > 0:
        axes = (frame.xaxis, frame.yaxis, frame.zaxis)
        colors = (Color.red(), Color.green(), Color.blue())
        components.extend(
            stroke_component(target, (frame.point, frame.point + axis * target.axis_length), target.axis_width, color=color) for axis, color in zip(axes, colors, strict=True)
        )
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components))


def draw_plane(target: PlaneObject) -> ObjectDrawing:
    """Draw the plane base and its independently visible normal.

    Parameters
    ----------
    target
        The occurrence supplying the analytic plane and its patch settings.

    Returns
    -------
    ObjectDrawing
        The enabled base and normal in world coordinates.

    Examples
    --------
    >>> from compas.geometry import Plane
    >>> occurrence = PlaneObject(item=Plane.worldXY(), base_size=2)
    >>> draw_plane(occurrence).faces.shape
    (6, 6)
    >>> [batch.rows.shape for batch in draw_plane(occurrence).wireframe()]
    [(1, 6), (8, 6)]

    """
    plane = target.plane
    components = []
    if target.show_base and target.base_point_size > 0:
        components.append(point_component(target, (plane.point,), target.base_point_size, color=target.base_point_color))
    faces = np.empty((0, 6), dtype=np.float32)
    if target.base_size <= 0:
        return ObjectDrawing(faces, tuple(components))

    if target.show_normal:
        tip = plane.point + plane.normal * target.base_size
        components.append(stroke_component(target, (plane.point, tip), target.normal_width if target.normal_width > 0 else 1.0, color=target.normal_color, arrowhead=True))
    if not target.show_base:
        return ObjectDrawing(faces, tuple(components))

    frame = Frame.from_plane(plane)
    u = frame.xaxis * (target.base_size / 2)
    v = frame.yaxis * (target.base_size / 2)
    origin = frame.point
    corners = [origin - u - v, origin + u - v, origin + u + v, origin - u + v]
    positions = transform_points([tuple(corners[index]) for index in (0, 1, 2, 0, 2, 3)], target.worldtransformation, use_numpy=True)
    color = target.color or Color.white()
    faces = np.column_stack((positions, np.broadcast_to(color.rgb, positions.shape))).astype(np.float32)
    width = target.boundary_width if target.boundary_width > 0 else 1.0
    components.append(stroke_component(target, [*corners, corners[0]], width, color=channel_color(target, "boundary_color")))
    return ObjectDrawing(faces, tuple(components))


def draw_vector(target: VectorObject) -> ObjectDrawing:
    """Draw an anchored vector with a shaft and a viewport arrowhead.

    Parameters
    ----------
    target
        The occurrence supplying the analytic vector, anchor, and appearance.

    Returns
    -------
    ObjectDrawing
        The arrow shaft and optional anchor marker in world coordinates.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.geometry import Vector
    >>> occurrence = VectorObject(item=Vector(2, 0, 0), anchor=Point(1, 0, 0))
    >>> draw_vector(occurrence).components[0].rows[:, :3].tolist()
    [[1.0, 0.0, 0.0], [3.0, 0.0, 0.0]]
    >>> draw_vector(occurrence).components[0].arrowhead
    True

    """
    anchor = target.anchor
    vector = target.vector
    components = []
    if target.show_anchor and target.anchor_size > 0:
        components.append(point_component(target, (anchor,), target.anchor_size, color=target.anchor_color))
    if target.stroke_width > 0 and vector.length > 0:
        tip = anchor + vector
        components.append(stroke_component(target, (anchor, tip), target.stroke_width, arrowhead=True))
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components))
