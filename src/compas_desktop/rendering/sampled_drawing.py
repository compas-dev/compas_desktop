"""Prepare normals and linework sampled from analytic geometry."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from compas.colors import Color
from compas.linalg import transform_points
from compas.tolerance import TOL

from .scene_drawing import ComponentDrawing
from .scene_drawing import Primitive

if TYPE_CHECKING:
    from compas.geometry import Transformation
    from compas.scene import SceneObject


def transform_normals(normals: NDArray[np.float64], transformation: "Transformation") -> NDArray[np.float32] | None:
    """Apply the inverse-transpose linear transform to the drawing normals.

    Parameters
    ----------
    normals
        Analytic normals in item coordinates.
    transformation
        The occurrence's world transformation.

    Returns
    -------
    NDArray[np.float32] | None
        Unit normals in world coordinates, or None for a singular placement.

    Examples
    --------
    >>> from compas.geometry import Scale
    >>> normals = np.array([[1.0, 1.0, 0.0]])
    >>> result = transform_normals(normals, Scale.from_factors([2, 1, 1]))
    >>> np.allclose(result, [[1 / np.sqrt(5), 2 / np.sqrt(5), 0]])
    True

    """
    linear = np.asarray(transformation.matrix, dtype=np.float64)[:3, :3]
    try:
        transformed = normals @ np.linalg.inv(linear)
    except np.linalg.LinAlgError:
        return None
    lengths = np.linalg.norm(transformed, axis=1, keepdims=True)
    np.divide(transformed, lengths, out=transformed, where=lengths > 0)
    return transformed.astype(np.float32)


def sampled_strokes(
    target: "SceneObject",
    paths: Sequence[NDArray[np.float64]],
    color: Color | None,
    width: float,
) -> ComponentDrawing | None:
    """Pack sampled paths into one line batch.

    Parameters
    ----------
    target
        The occurrence supplying the owner GUID and base color.
    paths
        The sampled paths in item coordinates.
    color
        The stroke color or None to use the base color.
    width
        The stroke width in logical pixels.

    Returns
    -------
    ComponentDrawing | None
        The styled line segments, if any, after dropping collapsed spans.

    Examples
    --------
    >>> from compas.scene import SurfaceObject
    >>> path = np.array([[0, 0, 0], [0, 0, 0], [1, 0, 0]], dtype=np.float64)
    >>> sampled_strokes(SurfaceObject(), [path], Color.red(), 2).rows.tolist()
    [[0.0, 0.0, 0.0, 1.0, 0.0, 0.0], [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]]

    """
    if not paths or width <= 0:
        return None
    segments = np.concatenate([np.stack((path[:-1], path[1:]), axis=1) for path in paths])
    points = segments[np.linalg.norm(segments[:, 1] - segments[:, 0], axis=1) > TOL.absolute].reshape(-1, 3)
    if not len(points):
        return None
    points = transform_points(points, target.worldtransformation, use_numpy=True)
    color = color or target.color or Color.white()
    rows = np.column_stack((points, np.broadcast_to(color.rgb, points.shape))).astype(np.float32)
    return ComponentDrawing(target.guid, Primitive.LINES, rows, width)
