"""Prepare Core paths for the Viewer's stroke primitive."""

from collections.abc import Iterable

import numpy as np

from compas.colors import Color
from compas.geometry import Point
from compas.linalg import transform_points
from compas.scene import ArcObject
from compas.scene import CurveObject
from compas.scene import HyperbolaObject
from compas.scene import LineObject
from compas.scene import ParabolaObject
from compas.scene import PolylineObject
from compas.scene import SceneObject

from .point_renderer import point_component
from .scene_colors import channel_color
from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive
from .snap_query import AnchorLine


def stroke_component(target: SceneObject, points: Iterable[Point], width: float, *, color: Color | None = None, arrowhead: bool = False) -> ComponentDrawing:
    """Create a stroke batch from consecutive points in item coordinates.

    Parameters
    ----------
    target
        Scene occurrence supplying the owner GUID, world placement, and stroke color.
    points
        Two or more ordered points along the stroke.
    width
        Line width in logical pixels.
    color
        The stroke color. Defaults to the occurrence's base color.
    arrowhead
        Whether each segment ends in a screen-space arrowhead.

    Returns
    -------
    ComponentDrawing
        World-space endpoint pairs with the occurrence's authored appearance.

    Examples
    --------
    >>> from compas.geometry import Line
    >>> target = LineObject(Line([0, 0, 0], [1, 0, 0]), stroke_width=2)
    >>> stroke_component(target, target.line, target.stroke_width, color=channel_color(target, "stroke_color")).rows.shape
    (2, 6)

    """
    positions = transform_points([tuple(point) for point in points], target.worldtransformation, use_numpy=True)
    segments = np.stack((positions[:-1], positions[1:]), axis=1).reshape(-1, 3)
    color = color or target.color or Color.white()
    rows = np.column_stack((segments, np.broadcast_to(color.rgb, segments.shape))).astype(np.float32)
    return ComponentDrawing(target.guid, Primitive.LINES, rows, width, arrowhead=arrowhead)


def draw_line(target: LineObject) -> ObjectDrawing:
    """Draw the segment with its snap endpoints and associative parameter range.

    Parameters
    ----------
    target
        The occurrence whose bound line and authored stroke settings are used.

    Returns
    -------
    ObjectDrawing
        A single stroke batch for the occurrence.

    Examples
    --------
    >>> from compas.geometry import Line
    >>> target = LineObject(Line([0, 0, 0], [1, 0, 0]), stroke_width=2)
    >>> draw_line(target).components[0].size
    2.0

    """
    stroke = stroke_component(target, target.line, target.stroke_width, color=channel_color(target, "stroke_color"))
    positions = stroke.rows[:, :3]
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), (stroke,), snap_points=(positions,), anchor_line=AnchorLine(target.guid, positions))


def draw_polyline(target: PolylineObject) -> ObjectDrawing:
    """Draw the original path and expose its vertices for snapping.

    Parameters
    ----------
    target
        The occurrence supplying the path and its authored stroke settings.

    Returns
    -------
    ObjectDrawing
        The stroke for a path with at least two points.

    Examples
    --------
    >>> from compas.geometry import Polyline
    >>> target = PolylineObject(Polyline([[0, 0, 0], [1, 0, 0], [1, 1, 0]]), stroke_width=2)
    >>> draw_polyline(target).components[0].rows.shape
    (4, 6)

    """
    points = target.polyline.points
    components = (stroke_component(target, points, target.stroke_width, color=channel_color(target, "stroke_color")),) if len(points) >= 2 else ()
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), components, snap_points=tuple(batch.rows[:, :3] for batch in components))


def draw_curve(target: CurveObject) -> ObjectDrawing:
    """Draw a bounded parametric curve over its native domain.

    Parameters
    ----------
    target
        The occurrence supplying the analytic curve and its display settings.

    Returns
    -------
    ObjectDrawing
        The sampled stroke and enabled endpoint markers.

    Examples
    --------
    >>> from compas.geometry import Bezier
    >>> curve = Bezier([[0, 0, 0], [1, 2, 0], [2, 0, 0]])
    >>> target = CurveObject(curve, resolution=12, show_endpoints=True)
    >>> [batch.rows.shape for batch in draw_curve(target).components]
    [(24, 6), (2, 6)]

    """
    points = []
    if target.show_stroke:
        points = target.curve.to_polyline(n=target.resolution).points
    elif target.show_endpoints:
        curve = target.curve
        domain = curve.domain
        points = [curve.point_at(parameter) for parameter in (domain[:1] if curve.is_periodic else domain)]
    return _draw_sampled_curve(target, points, show_stroke=target.show_stroke)


def draw_arc(target: ArcObject) -> ObjectDrawing:
    """Draw the bound arc stroke and its enabled endpoint markers.

    Parameters
    ----------
    target
        The occurrence supplying the analytic arc and its stroke and endpoint settings.

    Returns
    -------
    ObjectDrawing
        The arc stroke for a nonzero sweep and markers when enabled.

    Examples
    --------
    >>> from compas.geometry import Arc
    >>> target = ArcObject(Arc(1, 0, 1), stroke_width=2, show_endpoints=True)
    >>> [batch.primitive.name for batch in draw_arc(target).components]
    ['LINES', 'POINTS']

    """
    arc = target.arc
    points = arc.to_polyline().points if arc.angle != 0 else [arc.point_at(0)]
    return _draw_sampled_curve(target, points)


def draw_unbounded_conic(target: HyperbolaObject | ParabolaObject) -> ObjectDrawing:
    """Draw the authored finite span of an unbounded Core conic.

    Parameters
    ----------
    target
        The occurrence supplying the analytic item and display parameters.

    Returns
    -------
    ObjectDrawing
        The sampled stroke and any enabled markers at its ends.

    Examples
    --------
    >>> from compas.geometry import Hyperbola
    >>> target = HyperbolaObject(Hyperbola(2, 1), end_parameter=2, show_endpoints=True)
    >>> [batch.primitive.name for batch in draw_unbounded_conic(target).components]
    ['LINES', 'POINTS']

    """
    conic = target.hyperbola if isinstance(target, HyperbolaObject) else target.parabola
    return _draw_sampled_curve(target, conic.to_polyline(domain=target.display_domain).points)


def _draw_sampled_curve(target: CurveObject | ArcObject | HyperbolaObject | ParabolaObject, points: list[Point], *, show_stroke: bool = True) -> ObjectDrawing:
    """Prepare a sampled stroke with markers at its distinct ends.

    Parameters
    ----------
    target
        The occurrence that owns the authored stroke and marker settings.
    points
        Samples in item coordinates, ordered along the span.
    show_stroke
        Whether to draw the stroke through those points.

    Returns
    -------
    ObjectDrawing
        The stroke and markers in world coordinates.

    Examples
    --------
    >>> from compas.geometry import Parabola
    >>> target = ParabolaObject(Parabola(1), show_endpoints=True)
    >>> drawing = _draw_sampled_curve(target, [target.parabola.point_at(-1), target.parabola.point_at(1)])
    >>> len(drawing.components)
    2

    """
    components = []
    if show_stroke and len(points) > 1:
        components.append(stroke_component(target, points, target.stroke_width, color=channel_color(target, "stroke_color")))
    if target.show_endpoints and points:
        start, end = points[0], points[-1]
        # Compare exact coordinates so a near-full turn retains both endpoints.
        endpoints = (start,) if tuple(start) == tuple(end) else (start, end)
        components.append(point_component(target, endpoints, target.endpoint_size, color=channel_color(target, "endpoint_color")))
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components))
