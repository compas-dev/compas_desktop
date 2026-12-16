"""Draw the authored channels of closed Core conics."""

import numpy as np

from compas.colors import Color
from compas.scene import CircleObject
from compas.scene import EllipseObject

from .scene_colors import channel_color
from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive
from .stroke_renderer import stroke_component


def draw_closed_conic(target: CircleObject | EllipseObject) -> ObjectDrawing:
    """Prepare the enabled stroke and center marker in world coordinates.

    Parameters
    ----------
    target
        The Core scene occurrence being converted to drawing data.

    Returns
    -------
    ObjectDrawing
        The enabled stroke and center marker drawing for the conic.

    Examples
    --------
    >>> from compas.geometry import Ellipse
    >>> from compas.scene import Scene
    >>> occurrence = Scene().add(Ellipse(2, 1), show_center=True)
    >>> len(draw_closed_conic(occurrence).components)
    2

    """
    conic = target.circle if isinstance(target, CircleObject) else target.ellipse
    components = []
    if target.show_stroke:
        components.append(stroke_component(target, conic.to_polyline().points, target.stroke_width, color=channel_color(target, "stroke_color")))
    if target.show_center:
        center = conic.center.transformed(target.worldtransformation)
        color = target.center_color or Color.white()
        rows = np.array([(*center, *color.rgb)], dtype=np.float32)
        components.append(ComponentDrawing(target.guid, Primitive.POINTS, rows, target.center_size))
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components))
