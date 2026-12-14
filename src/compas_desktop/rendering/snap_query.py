"""Index measurement points and occluding faces for a fixed camera view."""

from math import ceil
from math import log2
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray
from scipy.spatial import KDTree

from .viewport_helpers import grid_snap_points
from .window_picking import _clip_depth

if TYPE_CHECKING:
    from ..config import GridSettings

type WorldPoint = tuple[float, float, float]

_SNAP_RADIUS = 10.0
_DEPTH_TOLERANCE = 1e-6


class SnapQuery:
    """Reuse projected spatial indexes across hover and click events.

    Parameters
    ----------
    points
        World-space measurement points.
    triangles
        The rendered triangle positions, grouped in threes.
    matrix
        The world-to-clip transform.
    viewport
        The viewport dimensions in logical pixels.

    Examples
    --------
    >>> from compas_desktop.config import GridSettings
    >>> query = SnapQuery(np.zeros((1, 3)), np.empty((0, 3, 3)), np.eye(4, dtype=np.float32), (100, 100))
    >>> query.point_at((50, 50), GridSettings(visible=False))
    (0.0, 0.0, 0.0)

    """

    def __init__(self, points: NDArray[np.float32], triangles: NDArray[np.float32], matrix: NDArray[np.float32], viewport: tuple[int, int]) -> None:
        """Project eligible points and group the visible faces by screen extent.

        Parameters
        ----------
        points
            World-space measurement points.
        triangles
            World-space triangles capable of occluding measurement points.
        matrix
            The world-to-clip transform.
        viewport
            The viewport dimensions in logical pixels.

        Examples
        --------
        >>> query = SnapQuery(np.zeros((1, 3)), np.empty((0, 3, 3)), np.eye(4, dtype=np.float32), (100, 100))
        >>> query.viewport
        (100, 100)

        """
        self.matrix = matrix
        self.viewport = viewport
        self._points, self._screen = _visible_points(points, matrix, viewport)
        self._point_tree = KDTree(self._screen[:, :2], leafsize=16, compact_nodes=False, balanced_tree=False)
        faces = _project_faces(triangles, matrix, viewport)
        lower = np.maximum(faces[..., :2].min(axis=1), 0)
        upper = np.minimum(faces[..., :2].max(axis=1), viewport)
        on_screen = (lower <= upper).all(axis=1)
        lower, upper = lower[on_screen], upper[on_screen]
        radii = (upper - lower).max(axis=1) / 2
        levels = np.ceil(np.log2(np.maximum(4, radii))).astype(np.intp)
        centers = (lower + upper) / 2
        self._faces = faces[on_screen]
        self._face_trees = []
        for level in range(2, ceil(log2(max(4, *viewport))) + 1):
            indices = np.flatnonzero(levels == level)
            if len(indices):
                tree = KDTree(centers[indices], leafsize=16, compact_nodes=False, balanced_tree=False)
                self._face_trees.append((2.0**level, indices, tree))

    def point_at(self, position: tuple[float, float], grid: "GridSettings") -> WorldPoint | None:
        """Return the closest visible world point within the pointer tolerance.

        Parameters
        ----------
        position
            The cursor position in logical pixels.
        grid
            The current XY grid settings.

        Returns
        -------
        tuple[float, float, float] | None
            The snapped scene point, or None.

        Examples
        --------
        >>> from compas_desktop.config import GridSettings
        >>> query = SnapQuery(np.zeros((1, 3)), np.empty((0, 3, 3)), np.eye(4, dtype=np.float32), (100, 100))
        >>> query.point_at((25, 25), GridSettings(visible=False)) is None
        True

        """
        x, y = position
        width, height = self.viewport
        if not (0 <= x < width and 0 <= y < height):
            return None
        nearby = self._point_tree.query_ball_point(position, _SNAP_RADIUS)
        world, screen = self._points[nearby], self._screen[nearby]
        if grid.visible:
            ndc = np.array([2 * x / width - 1, 1 - 2 * y / height])
            grid_world = grid_snap_points(grid, self.matrix, ndc)
            grid_world, grid_screen = _visible_points(grid_world, self.matrix, self.viewport)
            world = np.concatenate((world, grid_world))
            screen = np.concatenate((screen, grid_screen))
        distances = np.sum((screen[:, :2] - position) ** 2, axis=1)
        close = np.flatnonzero(distances <= _SNAP_RADIUS**2)
        if not len(close):
            return None
        order = close[np.lexsort((screen[close, 2], distances[close]))]
        # A containing face must have its center within its extent plus the snap radius.
        face_indices = [indices[tree.query_ball_point(position, radius + _SNAP_RADIUS, p=np.inf)] for radius, indices, tree in self._face_trees]
        faces = self._faces[np.concatenate(face_indices)] if face_indices else self._faces
        nearest = _first_visible(screen[order], faces)
        if nearest is None:
            return None
        wx, wy, wz = world[order[nearest]]
        return float(wx), float(wy), float(wz)


def project_snap_point(point: WorldPoint, matrix: NDArray[np.float32], viewport: tuple[int, int]) -> tuple[float, float] | None:
    """Project an overlay endpoint, allowing it to leave the sides of the viewport.

    Parameters
    ----------
    point
        The world-space endpoint.
    matrix
        The world-to-clip transform.
    viewport
        The viewport dimensions in logical pixels.

    Returns
    -------
    tuple[float, float] | None
        The viewport coordinates, or None outside the camera's depth range.

    Examples
    --------
    >>> project_snap_point((0, 0, 0), np.eye(4, dtype=np.float32), (100, 100))
    (50.0, 50.0)

    """
    clip = matrix.astype(np.float64) @ np.array([*point, 1.0])
    if clip[3] <= 0 or abs(clip[2]) > clip[3]:
        return None
    x, y, _ = _screen_coordinates(clip, viewport)
    return float(x), float(y)


def _screen_coordinates(clip: NDArray[np.float64], viewport: tuple[int, int]) -> NDArray[np.float64]:
    """Map homogeneous clip positions to logical pixels with normalized depth.

    Parameters
    ----------
    clip
        Clip positions with positive homogeneous coordinates.
    viewport
        The viewport dimensions in logical pixels.

    Returns
    -------
    NDArray[np.float64]
        Pixel X and Y and normalized depth for each position.

    Examples
    --------
    >>> _screen_coordinates(np.array([0.0, 0.0, 0.0, 1.0]), (80, 100)).tolist()
    [40.0, 50.0, 0.0]

    """
    width, height = viewport
    return clip[..., :3] / clip[..., 3:] * (width / 2, -height / 2, 1) + (width / 2, height / 2, 0)


def _visible_points(
    points: NDArray[np.float32] | NDArray[np.float64], matrix: NDArray[np.float32], viewport: tuple[int, int]
) -> tuple[NDArray[np.float32] | NDArray[np.float64], NDArray[np.float64]]:
    """Project only points inside the camera's clip volume.

    Parameters
    ----------
    points
        The world-space measurement points.
    matrix
        The world-to-clip transform.
    viewport
        The viewport dimensions in logical pixels.

    Returns
    -------
    tuple[NDArray, NDArray]
        Corresponding world-space and projected coordinates.

    Examples
    --------
    >>> world, screen = _visible_points(np.array([[0.0, 0.0, 0.0]]), np.eye(4, dtype=np.float32), (100, 100))
    >>> screen.tolist()
    [[50.0, 50.0, 0.0]]

    """
    clip = points @ matrix[:, :3].astype(np.float64).T + matrix[:, 3]
    keep = (clip[:, 3] > 0) & (np.abs(clip[:, :3]) <= clip[:, 3:]).all(axis=1)
    return points[keep], _screen_coordinates(clip[keep], viewport)


def _project_faces(triangles: NDArray[np.float32], matrix: NDArray[np.float32], viewport: tuple[int, int]) -> NDArray[np.float64]:
    """Project face triangles, clipping those that cross the eye.

    Parameters
    ----------
    triangles
        The world-space triangles used for occlusion.
    matrix
        The world-to-clip transform.
    viewport
        The viewport dimensions in logical pixels.

    Returns
    -------
    NDArray[np.float64]
        Projected triangles with normalized depth at each vertex.

    Examples
    --------
    >>> triangles = np.array([[[-1, 0, 0], [1, 0, 0], [0, 1, 0]]], dtype=np.float32)
    >>> _project_faces(triangles, np.eye(4, dtype=np.float32), (100, 100)).shape
    (1, 3, 3)

    """
    clip = (triangles.reshape(-1, 3) @ matrix[:, :3].astype(np.float64).T + matrix[:, 3]).reshape(-1, 3, 4)
    w, z = clip[..., 3], clip[..., 2]
    possible = ((w + z) >= 0).any(axis=1) & ((w - z) >= 0).any(axis=1)
    positive = (w > 0).all(axis=1)
    drawable = positive & possible
    batches = [clip if drawable.all() else clip[drawable]]
    for triangle in clip[~positive & possible]:
        polygon = _clip_depth(triangle)
        if len(polygon) >= 3 and (polygon[:, 3] > 0).all():
            batches.append(np.array([[polygon[0], polygon[i], polygon[i + 1]] for i in range(1, len(polygon) - 1)]))
    return _screen_coordinates(np.concatenate(batches) if len(batches) > 1 else batches[0], viewport)


def _first_visible(points: NDArray[np.float64], faces: NDArray[np.float64]) -> int | None:
    """Find the first candidate with no closer face at its projected position.

    Parameters
    ----------
    points
        Candidate pixels and normalized depths, nearest to the cursor first.
    faces
        Nearby projected triangles and normalized depths.

    Returns
    -------
    int | None
        The index of the first visible candidate, or None when all are hidden.

    Examples
    --------
    >>> _first_visible(np.array([[2.0, 3.0, 0.0]]), np.empty((0, 3, 3)))
    0

    """
    if not len(faces):
        return 0
    start, end, other = faces.transpose(1, 0, 2)
    a, b = end - start, other - start
    determinant = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    inverse = np.divide(1.0, determinant, out=np.zeros_like(determinant), where=determinant != 0)
    # Try the closest candidate alone. If hidden, test the remaining candidates in batches.
    batch_starts = (0, *range(1, len(points), 32))
    for index in batch_starts:
        candidates = points[index : index + (32 if index else 1)]
        offset = candidates[:, None, :2] - start[None, :, :2]
        dx, dy = offset[..., 0], offset[..., 1]
        u = (dx * b[:, 1] - dy * b[:, 0]) * inverse
        v = (dy * a[:, 0] - dx * a[:, 1]) * inverse
        depth = start[:, 2] + u * a[:, 2] + v * b[:, 2]
        within_face = (determinant != 0) & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
        occludes = within_face & (depth >= -1) & (depth <= 1) & (depth < candidates[:, 2:3] - _DEPTH_TOLERANCE)
        visible = np.flatnonzero(~occludes.any(axis=1))
        if len(visible):
            return index + int(visible[0])
    return None
