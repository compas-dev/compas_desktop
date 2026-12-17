"""Plane-aligned coordinates and export camera transforms."""

from math import radians
from math import tan
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from .camera import projection_matrix

if TYPE_CHECKING:
    from compas.geometry import Plane


def plane_view_matrix(plane: "Plane") -> NDArray[np.float64]:
    """Map world coordinates to a view looking toward the plane from its normal side.

    Parameters
    ----------
    plane
        The cut plane. Use projected world Z as up, or world Y near horizontal.

    Returns
    -------
    NDArray[np.float64]
        A world-to-plane transform with axes right, up, and toward the eye.

    Examples
    --------
    >>> from compas.geometry import Plane
    >>> np.array_equal(plane_view_matrix(Plane.worldXY()), np.eye(4))
    True

    """
    normal = np.array(list(plane.normal), dtype=np.float64)
    vertical = (0, 1, 0) if abs(normal[2]) > 0.999 else (0, 0, 1)
    right = np.cross(vertical, normal)
    right /= np.linalg.norm(right)
    view = np.eye(4)
    view[:3, :3] = (right, np.cross(normal, right), normal)
    view[:3, 3] = -(view[:3, :3] @ np.array(list(plane.point)))
    return view


def clip_view_matrix(
    positions: NDArray[np.float32],
    plane: "Plane",
    size: tuple[int, int],
    *,
    perspective: bool,
    field_of_view: float,
) -> NDArray[np.float32]:
    """Fit retained geometry in a view perpendicular to the cutting plane.

    Parameters
    ----------
    positions
        World-space positions of the retained drawing.
    plane
        The oriented cutting plane.
    size
        The image width and height in pixels.
    perspective
        Whether objects diminish in scale with distance from the cut.
    field_of_view
        The vertical field of view in degrees for perspective.

    Returns
    -------
    NDArray[np.float32]
        A world-to-clip matrix that fits the retained geometry with a margin.

    Examples
    --------
    >>> from compas.geometry import Plane
    >>> points = np.array([[-1, -1, -2], [1, 1, 0]], dtype=np.float32)
    >>> matrix = clip_view_matrix(points, Plane.worldXY(), (800, 600), perspective=False, field_of_view=40)
    >>> matrix[3].tolist()
    [0.0, 0.0, 0.0, 1.0]

    """
    view = plane_view_matrix(plane)
    local = positions @ view[:3, :3].T + view[:3, 3]
    low, high = local.min(axis=0), local.max(axis=0)
    span_x, span_y, span_z = high - low
    width, height = size
    aspect = width / height
    half_height = max(span_x / aspect, span_y) * 0.55
    half_height = half_height or 1.0
    half_width = half_height * aspect

    # Focus on the front of the retained geometry. Everything farther back
    # has a smaller perspective footprint than its orthographic extent.
    depth = half_height / tan(radians(field_of_view / 2)) if perspective else half_height
    center = ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, high[2] + depth)
    view[:3, 3] -= center
    margin = max(span_z, depth) * 0.01
    near = max(depth - margin, depth / 2)
    far = depth + span_z + margin
    projection = projection_matrix(half_width, half_height, near, far, focus_distance=depth if perspective else None)
    return (projection @ view).astype(np.float32)
