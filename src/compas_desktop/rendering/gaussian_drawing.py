"""World-space splat batches and their projection for viewport selection."""

from dataclasses import dataclass
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

# The same cutoff and pixel variance are used in the splat shaders.
_SPLAT_RADIUS = 3.0
_MIN_ALPHA = 1.0 / 255.0
_PIXEL_VARIANCE = 0.3


@dataclass(frozen=True, slots=True)
class GaussianDrawing:
    """An occurrence's oriented Gaussian kernels in world coordinates.

    Parameters
    ----------
    guid
        The scene occurrence owning the splats.
    rows
        XYZ center, three scaled world axes, RGBA, and the antialiasing flag.

    Examples
    --------
    >>> from uuid import uuid4
    >>> GaussianDrawing(uuid4(), np.empty((0, 17), dtype=np.float32)).bounds().shape
    (0, 3)

    """

    guid: UUID
    rows: NDArray[np.float32]

    def bounds(self) -> NDArray[np.float32]:
        """Find the world extents of the three-standard-deviation kernels.

        Returns
        -------
        NDArray[np.float32]
            Minimum and maximum XYZ rows, or no rows for an empty batch.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[1, 0, 0, 2, 0, 0, 0, 1, 0, 0, 0, 1, 1, 1, 1, 1, 0]], dtype=np.float32)
        >>> GaussianDrawing(uuid4(), rows).bounds().tolist()
        [[-5.0, -3.0, -3.0], [7.0, 3.0, 3.0]]

        """
        centers = self.rows[:, :3]
        if not len(centers):
            return centers
        radii = np.float32(_SPLAT_RADIUS) * np.linalg.norm(self.rows[:, 3:12].reshape(-1, 3, 3), axis=1)
        return np.stack(((centers - radii).min(axis=0), (centers + radii).max(axis=0)), dtype=np.float32)

    def pick_depth(self, matrix: NDArray[np.float32], screen: NDArray[np.float64], viewport: tuple[int, int]) -> float:
        """Find the nearest visible elliptical kernel under the cursor.

        Parameters
        ----------
        matrix
            World-to-clip transform.
        screen
            Cursor in normalized device coordinates.
        viewport
            Logical width and height of the viewport.

        Returns
        -------
        float
            Normalized depth at the matching kernel's center, or infinity.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[0, 0, 0, 0.1, 0, 0, 0, 0.05, 0, 0, 0, 0.02, 1, 0, 0, 1, 0]], dtype=np.float32)
        >>> GaussianDrawing(uuid4(), rows).pick_depth(np.eye(4, dtype=np.float32), np.zeros(2), (100, 100))
        0.0

        """
        projected, covariance, radius_squared = self._project(matrix, viewport)
        x, y = ((screen - projected[:, :2]) * (np.asarray(viewport) / 2)).T
        a, b, c = covariance.T
        distance_squared = (c * x * x - 2 * b * x * y + a * y * y) / (a * c - b * b)
        return float(np.min(projected[distance_squared <= radius_squared, 2], initial=np.inf))

    def matches_window(self, matrix: NDArray[np.float32], viewport: tuple[int, int], lower: tuple[float, float], upper: tuple[float, float], *, crossing: bool) -> bool | None:
        """Test whether the projected kernels meet a viewport selection window.

        Parameters
        ----------
        matrix
            World-to-clip transform.
        viewport
            Logical width and height of the viewport.
        lower, upper
            The corners of the selection rectangle in logical pixels.
        crossing
            Whether to accept any intersection instead of requiring containment.

        Returns
        -------
        bool | None
            Whether the occurrence matches, or None when it has no visible kernels.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[0, 0, 0, 0.1, 0, 0, 0, 0.05, 0, 0, 0, 0.02, 1, 0, 0, 1, 0]], dtype=np.float32)
        >>> GaussianDrawing(uuid4(), rows).matches_window(np.eye(4, dtype=np.float32), (100, 100), (30, 30), (70, 70), crossing=False)
        True

        """
        projected, covariance, radius_squared = self._project(matrix, viewport)
        half_viewport = np.asarray(viewport) / 2
        centers = (projected[:, :2] * (1, -1) + 1) * half_viewport
        a, b, c = covariance.T
        radii = np.sqrt(covariance[:, [0, 2]] * radius_squared[:, None])
        minimum, maximum = centers - radii, centers + radii
        visible = np.all((maximum >= 0) & (minimum <= viewport), axis=1)
        if not np.any(visible):
            return None
        if not crossing:
            return bool(np.all((minimum[visible] >= lower) & (maximum[visible] <= upper)))

        # Minimize the kernel's quadratic form on each of the window's four edges.
        x0, y0 = (np.asarray(lower) - centers).T
        x1, y1 = (np.asarray(upper) - centers).T
        b = -b  # Window Y grows downward.
        hit = (x0 <= 0) & (x1 >= 0) & (y0 <= 0) & (y1 >= 0)
        limit = radius_squared * (a * c - b * b)
        for x in (x0, x1):
            y = np.clip(b / a * x, y0, y1)
            hit |= c * x * x - 2 * b * x * y + a * y * y <= limit
        for y in (y0, y1):
            x = np.clip(b / c * y, x0, x1)
            hit |= c * x * x - 2 * b * x * y + a * y * y <= limit
        return bool(np.any(hit & visible))

    def _project(self, matrix: NDArray[np.float32], viewport: tuple[int, int]) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        """Project the kernel centers and covariances onto the viewport.

        Parameters
        ----------
        matrix
            World-to-clip transform.
        viewport
            Logical width and height of the viewport.

        Returns
        -------
        tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]
            Normalized centers, screen covariance terms XX, XY, YY, and squared kernel cutoffs.

        Examples
        --------
        >>> from uuid import uuid4
        >>> GaussianDrawing(uuid4(), np.empty((0, 17), dtype=np.float32))._project(np.eye(4, dtype=np.float32), (100, 100))[0].shape
        (0, 3)

        """
        matrix64 = matrix.astype(np.float64)
        clip = self.rows[:, :3] @ matrix64[:, :3].T + matrix64[:, 3]
        valid = (clip[:, 3] > 0) & (np.abs(clip[:, 2]) <= clip[:, 3])
        clip = clip[valid]
        w = clip[:, 3, None]
        projected = clip[:, :3] / w
        derivative = (matrix64[:2, :3] - projected[:, :2, None] * matrix64[3, :3]) / w[:, :, None]
        axes = self.rows[valid, 3:12].reshape(-1, 3, 3)
        x, y = np.einsum("nij,nkj->ink", derivative * (np.asarray(viewport) / 2)[None, :, None], axes)
        xx = np.einsum("ni,ni->n", x, x)
        xy = np.einsum("ni,ni->n", x, y)
        yy = np.einsum("ni,ni->n", y, y)
        aa = xx + _PIXEL_VARIANCE
        cc = yy + _PIXEL_VARIANCE
        determinant = aa * cc - xy * xy
        raw_determinant = np.linalg.norm(np.cross(x, y), axis=1) ** 2
        opacity = self.rows[valid, 15] * np.where(self.rows[valid, 16] > 0, np.sqrt(np.clip(raw_determinant / determinant, 0, 1)), 1)
        visible = opacity >= _MIN_ALPHA
        radius_squared = np.minimum(_SPLAT_RADIUS**2, 2 * np.log(opacity[visible] / _MIN_ALPHA))
        return projected[visible], np.column_stack((aa, xy, cc))[visible], radius_squared
