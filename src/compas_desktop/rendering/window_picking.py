"""Test projected scene primitives against a selection rectangle."""

from collections.abc import Iterator
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import product

import numpy as np
from numpy.typing import NDArray

_BOX_CORNERS = np.array(list(product((False, True), repeat=3)))


@dataclass(frozen=True, slots=True)
class WindowPicker:
    """Match drawing primitives against a window in logical viewport pixels.

    Parameters
    ----------
    matrix
        The viewport's world-to-clip matrix.
    viewport
        The logical viewport width and height.
    bounds
        The top-left and bottom-right pixel coordinates.
    crossing
        Whether to accept overlap instead of requiring containment.

    Examples
    --------
    >>> picker = WindowPicker(np.eye(4, dtype=np.float32), (100, 100), ((40, 40), (60, 60)), True)
    >>> picker.matches(np.array([[-0.5, 0, 0], [0.5, 0, 0]], dtype=np.float32), 2, size=1)
    True

    """

    matrix: NDArray[np.float32]
    viewport: tuple[int, int]
    bounds: tuple[tuple[float, float], tuple[float, float]]
    crossing: bool

    def overlaps_batches(self, positions: Sequence[NDArray[np.float32]], padding: NDArray[np.float64]) -> NDArray[np.bool_]:
        """Find the batches whose projected bounds may overlap the selection window.

        Parameters
        ----------
        positions
            Nonempty world-space XYZ arrays, one per batch.
        padding
            Additional logical pixel radius for each batch.

        Returns
        -------
        NDArray[np.bool_]
            Candidate flags. Boxes crossing the camera plane need exact testing.

        Examples
        --------
        >>> picker = WindowPicker(np.eye(4, dtype=np.float32), (100, 100), ((40, 40), (60, 60)), True)
        >>> positions = np.array([[[0.0, 0.0, 0.0]], [[0.8, 0.8, 0.0]]], dtype=np.float32)
        >>> picker.overlaps_batches(list(positions), np.zeros(2)).tolist()
        [True, False]

        """
        overlaps, _ = self.classify_batches(positions, padding)
        return overlaps

    def classify_batches(
        self,
        positions: Sequence[NDArray[np.float32]],
        padding: NDArray[np.float64],
        counts: Sequence[int] | None = None,
    ) -> tuple[NDArray[np.bool_], NDArray[np.bool_]]:
        """Find candidate batches and certify any fully inside the window.

        Parameters
        ----------
        positions
            Nonempty world-space XYZ arrays, one per batch.
        padding
            Signed half-widths in logical pixels. Use zero for faces.
        counts
            Vertices per primitive for each batch. With no counts, only test overlap.

        Returns
        -------
        tuple[NDArray[np.bool_], NDArray[np.bool_]]
            The possible overlaps and the definite matches. A definite match needs
            both containment and a drawable primitive.

        Examples
        --------
        >>> picker = WindowPicker(np.eye(4, dtype=np.float32), (100, 100), ((40, 40), (60, 60)), True)
        >>> positions = [np.zeros((1, 3), dtype=np.float32), np.zeros((2, 3), dtype=np.float32)]
        >>> overlaps, matches = picker.classify_batches(positions, np.ones(2), [1, 2])
        >>> overlaps.tolist(), matches.tolist()
        ([True, True], [True, False])

        """
        minimum = np.array([batch.min(axis=0) for batch in positions])
        maximum = np.array([batch.max(axis=0) for batch in positions])
        corners = np.where(_BOX_CORNERS, maximum[:, None, :], minimum[:, None, :])
        homogeneous = np.concatenate((corners, np.ones((*corners.shape[:2], 1))), axis=2)
        clip = homogeneous @ self.matrix.T
        # With positive w, the projected corners bound the whole box, including depth-clipped geometry.
        w = clip[..., 3:4]
        viewport = np.asarray(self.viewport) / 2
        scale = viewport * np.array([1, -1])
        screen = viewport + scale * clip[..., :2] / np.where(w > 0, w, 1.0)
        screen_min, screen_max = screen.min(axis=1), screen.max(axis=1)
        reliable = (w > 0).all(axis=(1, 2)) & (np.isfinite(screen_min) & np.isfinite(screen_max)).all(axis=1) & np.isfinite(padding)
        lower, upper = np.asarray(self.bounds)
        margin = np.abs(padding[:, None]) + 1.0
        overlaps = ~reliable | ((screen_max >= lower - margin) & (screen_min <= upper + margin)).all(axis=1)
        if counts is None:
            return overlaps, np.zeros_like(overlaps)

        # Near either depth plane, let the exact picker decide whether anything is drawable.
        within_depth = (np.abs(clip[..., 2]) < w[..., 0] * (1 - 1e-7)).all(axis=1)
        contained = reliable & within_depth & (padding >= 0) & ((screen_min >= lower + margin) & (screen_max <= upper - margin)).all(axis=1)
        primitive_sizes = np.asarray(counts)
        # Contained point centers are already drawable. A stroke or face may collapse in projection.
        for count in (2, 3):
            indices = np.flatnonzero(contained & (primitive_sizes == count))
            if len(indices):
                samples = np.array([positions[int(index)][:count] for index in indices]).reshape(-1, 3)
                sample_clip = (np.column_stack((samples, np.ones(len(samples)))) @ self.matrix.T).reshape(-1, count, 4)
                sample_w = sample_clip[..., 3:4]
                projected = viewport + scale * sample_clip[..., :2] / np.where(sample_w > 0, sample_w, 1.0)
                edge = projected[:, 1] - projected[:, 0]
                if count == 2:
                    visible = (np.abs(edge) > 1e-7).any(axis=1)
                else:
                    other = projected[:, 2] - projected[:, 0]
                    visible = np.abs(edge[:, 0] * other[:, 1] - edge[:, 1] * other[:, 0]) > 1e-7
                contained[indices] = visible & (np.abs(sample_clip[..., 2]) < sample_w[..., 0]).all(axis=1)
        return overlaps, contained

    def matches(self, positions: NDArray[np.float32], count: int, *, size: float | None = None, round_points: bool = False, round_caps: bool = False) -> bool | None:
        """Test the part of a batch inside the camera's depth range.

        Parameters
        ----------
        positions
            The XYZ positions of the batch's primitives.
        count
            The number of positions per primitive.
        size
            The point or line size in logical pixels, or None for faces.
        round_points
            Whether markers with one position have a circular footprint.
        round_caps
            Whether line segments have circular end caps.

        Returns
        -------
        bool | None
            Whether the batch meets the window rule, or None if nothing in the batch is drawn at that depth.

        Examples
        --------
        >>> picker = WindowPicker(np.eye(4, dtype=np.float32), (100, 100), ((40, 40), (60, 60)), False)
        >>> picker.matches(np.array([[0, 0, 0]], dtype=np.float32), 1, size=4)
        True

        """
        lower, upper = np.asarray(self.bounds)
        has_shapes = False
        for points in _project_primitives(positions, count, self.matrix, self.viewport):
            if size is not None and ((count == 1 and round_points) or (count == 2 and round_caps)):
                centers, radius = points.reshape(-1, 2), size / 2
                if self.crossing:
                    offsets = centers - np.clip(centers, lower, upper)
                    if np.any(np.linalg.norm(offsets, axis=1) <= radius):
                        return True
                elif not ((lower <= centers - radius) & (centers + radius <= upper)).all():
                    return False
                has_shapes = True
                if count == 1:
                    continue
            shapes = _screen_shapes(points, size)
            if not len(shapes):
                continue
            has_shapes = True
            if self.crossing and _overlaps(shapes, lower, upper):
                return True
            if not self.crossing and not ((lower <= shapes) & (shapes <= upper)).all():
                return False
        return not self.crossing if has_shapes else None

    def matches_polygon(self, polygon: NDArray[np.float64]) -> bool:
        """Test an already projected convex polygon against the selection rectangle.

        Parameters
        ----------
        polygon
            The ordered vertices in logical pixels.

        Returns
        -------
        bool
            Whether the polygon meets the window rule.

        Examples
        --------
        >>> picker = WindowPicker(np.eye(4, dtype=np.float32), (100, 100), ((40, 40), (60, 60)), False)
        >>> picker.matches_polygon(np.array([[45, 45], [55, 45], [50, 55]]))
        True

        """
        lower, upper = np.asarray(self.bounds)
        if self.crossing:
            return _overlaps(polygon[None, ...], lower, upper)
        return bool(((lower <= polygon) & (polygon <= upper)).all())


def _project_primitives(positions: NDArray[np.float32], count: int, matrix: NDArray[np.float32], viewport: tuple[int, int]) -> Iterator[NDArray[np.float64]]:
    """Project primitives in batches after clipping them to the camera's depth range.

    Parameters
    ----------
    positions
        The XYZ positions to project.
    count
        The number of positions per primitive.
    matrix
        The world-to-clip transform.
    viewport
        The logical viewport width and height.

    Returns
    -------
    Iterator[NDArray[np.float64]]
        Batches of projected primitives with shape (primitives, vertices, 2).

    Examples
    --------
    >>> points = np.zeros((1, 3), dtype=np.float32)
    >>> next(_project_primitives(points, 1, np.eye(4, dtype=np.float32), (100, 60))).tolist()
    [[[50.0, 30.0]]]

    """
    clip = (np.column_stack((positions, np.ones(len(positions)))) @ matrix.T).reshape(-1, count, 4)
    visible = clip[..., 3:4] + clip[..., 2:3] * np.array([1, -1]) >= 0
    inside = visible.all(axis=(1, 2))
    scale = np.array([viewport[0] / 2, -viewport[1] / 2])
    center = np.array(viewport) / 2

    drawable = (clip[..., 3] > 0).all(axis=1)
    if count == 1:
        # OpenGL clips a point's center before expanding it into a marker.
        drawable &= (np.abs(clip[..., :2]) <= clip[..., 3:4]).all(axis=(1, 2))
    points = clip[inside & drawable]
    if len(points):
        yield center + scale * points[..., :2] / points[..., 3:4]
    for primitive in clip[~inside & visible.any(axis=1).all(axis=1)]:
        points = _clip_depth(primitive)
        if len(points) >= count and (points[:, 3] > 0).all():
            yield (center + scale * points[:, :2] / points[:, 3:4])[None, ...]


def _clip_depth(primitive: NDArray[np.float64]) -> NDArray[np.float64]:
    """Clip a segment or polygon against the homogeneous near and far planes.

    Parameters
    ----------
    primitive
        The clip-space vertices of one segment or polygon.

    Returns
    -------
    NDArray[np.float64]
        The clipped vertices, ordered along the segment or polygon boundary.

    Examples
    --------
    >>> _clip_depth(np.array([[0.0, 0.0, -2.0, 1.0], [0.0, 0.0, 0.0, 1.0]])).tolist()
    [[0.0, 0.0, -1.0, 1.0], [0.0, 0.0, 0.0, 1.0]]

    """
    segment = len(primitive) == 2
    for sign in (1, -1):
        depth = primitive[:, 3] + sign * primitive[:, 2]
        inside = depth >= 0
        if inside.all():
            continue
        if not inside.any():
            return primitive[:0]
        if segment:
            source, target = primitive[~inside], primitive[inside]
            fraction = depth[~inside] / (depth[~inside] - depth[inside])
            primitive = primitive.copy()
            primitive[~inside] = source + fraction[:, None] * (target - source)
            continue

        clipped = []
        for i, end in enumerate(primitive):
            j = i - 1
            if inside[i] != inside[j]:
                start = primitive[j]
                clipped.append(start + (end - start) * depth[j] / (depth[j] - depth[i]))
            if inside[i]:
                clipped.append(end)
        primitive = np.array(clipped)
    return primitive


def _screen_shapes(points: NDArray[np.float64], size: float | None) -> NDArray[np.float64]:
    """Build the screen-space polygons covered by faces, markers, or strokes.

    Parameters
    ----------
    points
        The projected vertices of each primitive.
    size
        The marker or stroke size in logical pixels, or None for faces.

    Returns
    -------
    NDArray[np.float64]
        The screen-space polygon vertices for each drawn primitive.

    Examples
    --------
    >>> _screen_shapes(np.array([[[50.0, 50.0]]]), 4).tolist()
    [[[48.0, 48.0], [52.0, 48.0], [52.0, 52.0], [48.0, 52.0]]]

    """
    if size is None:
        polygon = points - points[:, :1]
        following = np.roll(polygon, -1, axis=1)
        area = (polygon[..., 0] * following[..., 1] - polygon[..., 1] * following[..., 0]).sum(axis=1)
        return points[area != 0]
    if points.shape[1] == 1:
        return points + np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * (size / 2)
    direction = points[:, 1] - points[:, 0]
    length = np.linalg.norm(direction, axis=1)
    valid = length > 0
    offsets = direction[valid][:, [1, 0]] * np.array([-1, 1]) * (size / 2) / length[valid, None]
    start, end = points[valid].transpose(1, 0, 2)
    return np.stack((start - offsets, end - offsets, end + offsets, start + offsets), axis=1)


def _overlaps(shapes: NDArray[np.float64], lower: NDArray[np.float64], upper: NDArray[np.float64]) -> bool:
    """Check for an intersection between any convex shape and the rectangle.

    Parameters
    ----------
    shapes
        The screen-space polygons.
    lower
        The top-left corner of the rectangle.
    upper
        The bottom-right corner of the rectangle.

    Returns
    -------
    bool
        Whether at least one shape touches or overlaps the rectangle.

    Examples
    --------
    >>> triangle = np.array([[[0.0, 0.0], [4.0, 0.0], [0.0, 4.0]]])
    >>> _overlaps(triangle, np.array([3.0, 3.0]), np.array([4.0, 4.0]))
    False

    """
    # First test the rectangle axes, then the axes perpendicular to the polygon edges.
    candidates = shapes[((shapes.max(axis=1) >= lower) & (shapes.min(axis=1) <= upper)).all(axis=1)]
    if not len(candidates):
        return False
    edges = np.roll(candidates, -1, axis=1) - candidates
    normals = edges[..., [1, 0]] * np.array([-1, 1])
    projections = (candidates - (lower + upper) / 2) @ normals.transpose(0, 2, 1)
    extent = np.abs(normals) @ ((upper - lower) / 2)
    return bool(((projections.min(axis=1) <= extent) & (projections.max(axis=1) >= -extent)).all(axis=1).any())
