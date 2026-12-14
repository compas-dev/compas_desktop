"""Render data for viewport guides that live outside the Core scene."""

import numpy as np
from numpy.typing import NDArray

from ..config import GridSettings
from ..theme import Theme


def grid_vertices(spacing: float, steps: int, theme: Theme) -> NDArray[np.float32]:
    """Build a world XY grid of the given spacing and step count per side.

    The last two lines are the colored X and Y axes, drawn over the grid
    at their intersections.

    Parameters
    ----------
    spacing
        The grid spacing in scene units.
    steps
        The number of grid intervals from the origin to each side.
    theme
        The resolved Viewer theme.

    Returns
    -------
    NDArray[np.float32]
        Packed XYZ and RGB rows for the grid and axes.

    Examples
    --------
    >>> from compas_desktop.theme import LIGHT_THEME
    >>> guides = grid_vertices(spacing=1.0, steps=10, theme=LIGHT_THEME)
    >>> guides.shape[1]
    6

    """
    extent = steps * spacing
    vertices: list[tuple[float, ...]] = []
    for index in range(-steps, steps + 1):
        if index == 0:
            continue
        coordinate = index * spacing
        vertices.extend(
            [
                (-extent, coordinate, 0, *theme.grid),
                (extent, coordinate, 0, *theme.grid),
                (coordinate, -extent, 0, *theme.grid),
                (coordinate, extent, 0, *theme.grid),
            ]
        )
    vertices.extend(
        [
            (-extent, 0, 0, *theme.x_axis),
            (extent, 0, 0, *theme.x_axis),
            (0, -extent, 0, *theme.y_axis),
            (0, extent, 0, *theme.y_axis),
        ]
    )
    return np.asarray(vertices, dtype=np.float32)


def grid_snap_points(grid: GridSettings, matrix: NDArray[np.float32], screen: NDArray[np.float64]) -> NDArray[np.float64]:
    """Find grid intersections adjacent to the world XY point under the cursor.

    Parameters
    ----------
    grid
        The visible grid spacing and extent.
    matrix
        The world-to-clip transform.
    screen
        The cursor in normalized device coordinates.

    Returns
    -------
    NDArray[np.float64]
        Candidate world-space intersections near the cursor.

    Examples
    --------
    >>> candidates = grid_snap_points(GridSettings(steps=1), np.eye(4, dtype=np.float32), np.zeros(2))
    >>> [1.0, 1.0, 0.0] in candidates.tolist()
    True

    """
    if not grid.visible:
        return np.empty((0, 3))
    x, y = screen
    ray = np.linalg.solve(matrix.astype(np.float64), np.array([[x, x], [y, y], [-1, 1], [1, 1]]))
    near, middle = (ray[:3] / ray[3]).T
    direction = middle - near
    if abs(direction[2]) <= 1e-12 * np.linalg.norm(direction):
        return np.empty((0, 3))
    xy = near[:2] - direction[:2] * near[2] / direction[2]
    u, v = np.rint(np.clip(xy / grid.spacing, -grid.steps, grid.steps)).astype(int)
    offsets = range(-1, 2)
    points = [(i * grid.spacing, j * grid.spacing, 0.0) for i in u + np.asarray(offsets) for j in v + np.asarray(offsets) if abs(i) <= grid.steps and abs(j) <= grid.steps]
    return np.asarray(points, dtype=np.float64).reshape(-1, 3)
