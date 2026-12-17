"""Index measurement points and occluding faces for a fixed camera view."""

from dataclasses import dataclass
from math import ceil
from math import log2
from typing import TYPE_CHECKING
from typing import Literal
from uuid import UUID

import numpy as np
from numpy.typing import NDArray
from scipy.spatial import KDTree

from compas.scene import ComponentAnchor

from .viewport_helpers import grid_snap_points
from .window_picking import _clip_depth

if TYPE_CHECKING:
    from compas.scene.annotations import ComponentKey

    from ..config import GridSettings

type WorldPoint = tuple[float, float, float]
type AnchorHit = tuple[WorldPoint, ComponentAnchor]

_SNAP_RADIUS = 10.0
_DEPTH_TOLERANCE = 1e-6


@dataclass(frozen=True, slots=True)
class AnchorPoints:
    """Pair displayed point positions with their stable Core identities.

    Parameters
    ----------
    guid
        The occurrence that owns the points.
    kind
        The component type stored in the dimension.
    positions
        The world coordinates of the displayed points.
    keys
        One stable key per point for nodes and vertices.

    Examples
    --------
    >>> from uuid import uuid4
    >>> batch = AnchorPoints(uuid4(), "node", np.zeros((1, 3), dtype=np.float32), ("start",))
    >>> batch.keys
    ('start',)

    """

    guid: UUID
    kind: Literal["point", "node", "vertex"]
    positions: NDArray[np.float32]
    keys: tuple["ComponentKey", ...] = ()


@dataclass(frozen=True, slots=True)
class AnchorLine:
    """Track the source parameters at the ends of a displayed line.

    Parameters
    ----------
    guid
        The occurrence that owns the line.
    positions
        The world coordinates of the displayed endpoints.
    parameters
        The parameters on the source line corresponding to the endpoints.

    Examples
    --------
    >>> from uuid import uuid4
    >>> line = AnchorLine(uuid4(), np.array([[0, 0, 0], [2, 0, 0]], dtype=np.float32))
    >>> line.parameters
    (0.0, 1.0)

    """

    guid: UUID
    positions: NDArray[np.float32]
    parameters: tuple[float, float] = (0.0, 1.0)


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
    anchors
        The semantic batches occupying the input point rows, in order, for associative picking.
    lines
        Displayed segments that can supply a line anchor.

    Examples
    --------
    >>> from compas_desktop.config import GridSettings
    >>> query = SnapQuery(np.zeros((1, 3)), np.empty((0, 3, 3)), np.eye(4, dtype=np.float32), (100, 100))
    >>> query.point_at((50, 50), GridSettings(visible=False))
    (0.0, 0.0, 0.0)

    """

    def __init__(
        self,
        points: NDArray[np.float32],
        triangles: NDArray[np.float32],
        matrix: NDArray[np.float32],
        viewport: tuple[int, int],
        *,
        anchors: tuple[AnchorPoints, ...] = (),
        lines: tuple[AnchorLine, ...] = (),
    ) -> None:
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
        anchors
            The semantic point batches, aligned with the input rows.
        lines
            The semantic line segments to project.

        Examples
        --------
        >>> query = SnapQuery(np.zeros((1, 3)), np.empty((0, 3, 3)), np.eye(4, dtype=np.float32), (100, 100))
        >>> query.viewport
        (100, 100)

        """
        self.matrix = matrix
        self.viewport = viewport
        self._point_rows, self._screen = _visible_points(points, matrix, viewport)
        self._points = points[self._point_rows]
        self._point_tree = KDTree(self._screen[:, :2], leafsize=16, compact_nodes=False, balanced_tree=False)
        self._anchors = anchors
        self._anchor_starts = np.cumsum([0, *(len(batch.positions) for batch in anchors)])
        self._lines, self._line_screen, self._line_fractions, self._line_w = _project_lines(lines, matrix, viewport)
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
            grid_rows, grid_screen = _visible_points(grid_world, self.matrix, self.viewport)
            world = np.concatenate((world, grid_world[grid_rows]))
            screen = np.concatenate((screen, grid_screen))
        index = self._closest_visible(position, screen)
        if index is None:
            return None
        wx, wy, wz = world[index]
        return float(wx), float(wy), float(wz)

    def anchor_at(self, position: tuple[float, float]) -> AnchorHit | None:
        """Return a visible component anchor and its world point near the cursor.

        Parameters
        ----------
        position
            The cursor in logical pixels.

        Returns
        -------
        AnchorHit | None
            A snapped world point and its stable anchor, if one is close enough.

        Examples
        --------
        >>> from uuid import uuid4
        >>> line = AnchorLine(uuid4(), np.array([[0, 0, 0], [1, 0, 0]], dtype=np.float32))
        >>> query = SnapQuery(np.empty((0, 3)), np.empty((0, 3, 3)), np.eye(4, dtype=np.float32), (100, 100), lines=(line,))
        >>> point, anchor = query.anchor_at((75, 50))
        >>> point, anchor.parameter
        ((0.5, 0.0, 0.0), 0.5)

        """
        x, y = position
        width, height = self.viewport
        if not (0 <= x < width and 0 <= y < height):
            return None
        nearby = self._point_tree.query_ball_point(position, _SNAP_RADIUS) if self._anchors else []
        first, last = self._line_screen.transpose(1, 0, 2)
        direction = last - first
        span = direction[:, :2]
        length_squared = np.einsum("ij,ij->i", span, span)
        along = np.einsum("ij,ij->i", np.asarray(position) - first[:, :2], span)
        fractions = np.clip(np.divide(along, length_squared, out=np.zeros_like(along), where=length_squared > 0), 0, 1)
        candidates = first + fractions[:, None] * direction
        index = self._closest_visible(position, np.concatenate((self._screen[nearby], candidates)))
        if index is None:
            return None
        if index < len(nearby):
            row = nearby[index]
            source = self._point_rows[row]
            batch = int(np.searchsorted(self._anchor_starts, source, side="right")) - 1
            anchors = self._anchors[batch]
            component = anchors.keys[source - self._anchor_starts[batch]] if anchors.keys else None
            wx, wy, wz = self._points[row]
            return (float(wx), float(wy), float(wz)), ComponentAnchor(anchors.guid, anchors.kind, component=component)

        line_index = index - len(nearby)
        line = self._lines[line_index]
        fraction = fractions[line_index]
        w0, w1 = self._line_w[line_index]
        # A fraction measured in pixels must be converted back to a world-space fraction.
        fraction = fraction * w0 / ((1 - fraction) * w1 + fraction * w0)
        start, end = self._line_fractions[line_index]
        along_line = float(start + fraction * (end - start))
        wx, wy, wz = line.positions[0] + along_line * (line.positions[1] - line.positions[0])
        t0, t1 = line.parameters
        return (float(wx), float(wy), float(wz)), ComponentAnchor(line.guid, "line", parameter=t0 + along_line * (t1 - t0))

    def _closest_visible(self, position: tuple[float, float], screen: NDArray[np.float64]) -> int | None:
        """Rank nearby candidates by cursor distance and reject occluded ones.

        Parameters
        ----------
        position
            The cursor in logical pixels.
        screen
            The candidate screen coordinates and their normalized depths.

        Returns
        -------
        int | None
            The index of the nearest visible candidate.

        Examples
        --------
        >>> query = SnapQuery(np.empty((0, 3)), np.empty((0, 3, 3)), np.eye(4, dtype=np.float32), (100, 100))
        >>> query._closest_visible((50, 50), np.array([[50, 50, 0]]))
        0

        """
        distances = np.sum((screen[:, :2] - position) ** 2, axis=1)
        close = np.flatnonzero(distances <= _SNAP_RADIUS**2)
        if not len(close):
            return None
        order = close[np.lexsort((screen[close, 2], distances[close]))]
        # A containing face must have its center within its extent plus the snap radius.
        face_indices = [indices[tree.query_ball_point(position, radius + _SNAP_RADIUS, p=np.inf)] for radius, indices, tree in self._face_trees]
        faces = self._faces[np.concatenate(face_indices)] if face_indices else self._faces
        nearest = _first_visible(screen[order], faces)
        return int(order[nearest]) if nearest is not None else None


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


def _visible_points(points: NDArray[np.float32] | NDArray[np.float64], matrix: NDArray[np.float32], viewport: tuple[int, int]) -> tuple[NDArray[np.intp], NDArray[np.float64]]:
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
        Source row indices and their projected coordinates.

    Examples
    --------
    >>> rows, screen = _visible_points(np.array([[0.0, 0.0, 0.0]]), np.eye(4, dtype=np.float32), (100, 100))
    >>> screen.tolist()
    [[50.0, 50.0, 0.0]]

    """
    clip = points @ matrix[:, :3].astype(np.float64).T + matrix[:, 3]
    keep = (clip[:, 3] > 0) & (np.abs(clip[:, :3]) <= clip[:, 3:]).all(axis=1)
    return np.flatnonzero(keep), _screen_coordinates(clip[keep], viewport)


def _project_lines(
    lines: tuple[AnchorLine, ...], matrix: NDArray[np.float32], viewport: tuple[int, int]
) -> tuple[tuple[AnchorLine, ...], NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Project semantic lines and preserve their parameters through camera clipping.

    Parameters
    ----------
    lines
        The source segments in world coordinates.
    matrix
        The world-to-clip transform.
    viewport
        The viewport dimensions in logical pixels.

    Returns
    -------
    tuple[tuple[AnchorLine, ...], NDArray, NDArray, NDArray]
        Visible segments, projected endpoints, world fractions, and homogeneous weights.

    Examples
    --------
    >>> from uuid import uuid4
    >>> line = AnchorLine(uuid4(), np.array([[0, 0, -2], [1, 0, 0]], dtype=np.float32))
    >>> _project_lines((line,), np.eye(4, dtype=np.float32), (100, 100))[2].tolist()
    [[0.5, 1.0]]

    """
    visible = []
    endpoints, fractions, weights = [], [], []
    transform = matrix.astype(np.float64)
    for line in lines:
        clip = line.positions @ transform[:, :3].T + transform[:, 3]
        clipped = _clip_depth(clip)
        if not len(clipped) or (clipped[:, 3] <= 0).any():
            continue
        direction = clip[1] - clip[0]
        span = direction @ direction
        bounds = np.clip((clipped - clip[0]) @ direction / span, 0, 1) if span else np.zeros(2)
        visible.append(line)
        endpoints.append(_screen_coordinates(clipped, viewport))
        fractions.append(bounds)
        weights.append(clipped[:, 3])
    return tuple(visible), np.asarray(endpoints).reshape(-1, 2, 3), np.asarray(fractions).reshape(-1, 2), np.asarray(weights).reshape(-1, 2)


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
