"""Build filled regions from plane-local section segments."""

import numpy as np
from numpy.typing import NDArray
from shapely import MultiLineString
from shapely import MultiPolygon
from shapely import Polygon
from shapely import build_area
from shapely import node
from shapely import set_precision


def section_areas(segments: NDArray[np.float64]) -> tuple[Polygon, ...]:
    """Find bounded section regions, preserving holes and separate islands.

    Parameters
    ----------
    segments
        Plane-local coordinates with one pair of XY endpoints per segment.

    Returns
    -------
    tuple[Polygon, ...]
        The polygons enclosed by the connected segments.

    Examples
    --------
    >>> segments = np.array([[[0, 0], [1, 0]], [[1, 0], [1, 1]], [[1, 1], [0, 1]], [[0, 1], [0, 0]]], dtype=float)
    >>> (area,) = section_areas(segments)
    >>> area.area
    1.0
    >>> section_areas(segments[:-1])
    ()

    """
    linework = set_precision(MultiLineString(segments.tolist()), 1e-9)
    area = build_area(node(linework))
    if isinstance(area, Polygon) and not area.is_empty:
        return (area,)
    return tuple(area.geoms) if isinstance(area, MultiPolygon) else ()
