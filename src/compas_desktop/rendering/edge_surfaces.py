"""Collect the triangle planes that support each displayed topological edge."""

from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from compas.linalg import transform_points

if TYPE_CHECKING:
    from compas.geometry import Transformation
    from compas.typing import FloatingArray
    from compas.typing import RealNumber


@dataclass(frozen=True, slots=True)
class EdgeSurfaces:
    """Store the opposite triangle vertices for each stroke segment.

    Parameters
    ----------
    points
        Packed positions of incident triangle vertices opposite the edge.
    offsets
        Start of each segment's support points, followed by the total point count.

    Examples
    --------
    >>> supports = EdgeSurfaces(np.array([[0.0, 1.0, 0.0]]), (0, 1))
    >>> supports.offsets
    (0, 1)

    """

    points: "FloatingArray"
    offsets: tuple[int, ...]

    def transformed(self, transform: "Transformation") -> "EdgeSurfaces":
        """Transform the support positions with the owning occurrence.

        Parameters
        ----------
        transform
            Placement to apply to the positions.

        Returns
        -------
        EdgeSurfaces
            Transformed positions in the same segment order.

        Examples
        --------
        >>> from compas.geometry import Translation
        >>> supports = EdgeSurfaces(np.array([[0.0, 1.0, 0.0]]), (0, 1))
        >>> supports.transformed(Translation.from_vector([1, 0, 0])).points.tolist()
        [[1.0, 1.0, 0.0]]

        """
        return EdgeSurfaces(transform_points(self.points, transform, use_numpy=True), self.offsets)

    def take(self, segments: NDArray[np.intp]) -> "EdgeSurfaces | None":
        """Pack the supports for the stroke segments retained after clipping.

        Parameters
        ----------
        segments
            Original indices of the retained segments in output order.

        Returns
        -------
        EdgeSurfaces | None
            Compact support data if any retained segment has incident triangles.

        Examples
        --------
        >>> supports = EdgeSurfaces(np.array([[0.0, 1.0, 0.0], [0.0, -1.0, 0.0]]), (0, 1, 2))
        >>> selected = supports.take(np.array([1], dtype=np.intp))
        >>> selected is not None and selected.points.tolist() == [[0.0, -1.0, 0.0]]
        True

        """
        points = []
        offsets = [0]
        for index in segments:
            rows = self.points[self.offsets[index] : self.offsets[index + 1]]
            points.append(rows)
            offsets.append(offsets[-1] + len(rows))
        return EdgeSurfaces(np.concatenate(points), tuple(offsets)) if offsets[-1] else None


class EdgeIncidence:
    """Track rendered face triangles incident to the requested source edges.

    Parameters
    ----------
    edges
        Endpoint keys in stroke order.

    Examples
    --------
    >>> incidence = EdgeIncidence([(0, 1)])
    >>> incidence.add_face([0, 1, 2], [(0, 1, 2)])
    >>> supports = incidence.pack([[0, 0, 0], [1, 0, 0], [0, 1, 0]].__getitem__)
    >>> supports is not None and supports.offsets == (0, 1)
    True

    """

    def __init__(self, edges: Iterable[tuple[int, int]]) -> None:
        """Keep the source stroke order and index its undirected edges.

        Parameters
        ----------
        edges
            Ordered source edge pairs.

        Examples
        --------
        >>> EdgeIncidence([(1, 0)]).pack({}.__getitem__) is None
        True

        """
        self._edges = tuple((min(u, v), max(u, v)) for u, v in edges)
        self._opposite: dict[tuple[int, int], list[int]] = {edge: [] for edge in self._edges}

    def add_face(self, keys: Sequence[int], triangles: Iterable[Sequence[int]]) -> None:
        """Record opposite vertices of triangles that touch a drawn face boundary.

        Parameters
        ----------
        keys
            Source boundary loop of the rendered face.
        triangles
            Triangles indexed into the boundary loop.

        Examples
        --------
        >>> incidence = EdgeIncidence([(0, 1)])
        >>> incidence.add_face([0, 1, 2], [(0, 1, 2)])

        """
        if not self._edges:
            return
        boundary = {(min(u, v), max(u, v)) for u, v in pairwise([*keys, keys[0]])}
        drawn = boundary.intersection(self._opposite)
        if not drawn:
            return
        for a, b, c in triangles:
            for u, v, opposite in ((a, b, c), (b, c, a), (c, a, b)):
                edge = min(keys[u], keys[v]), max(keys[u], keys[v])
                if edge in drawn:
                    self._opposite[edge].append(keys[opposite])

    def pack(self, coordinates: Callable[[int], "Sequence[RealNumber]"]) -> EdgeSurfaces | None:
        """Collect opposite vertex positions in stroke order.

        Parameters
        ----------
        coordinates
            Lookup of vertex positions by key in the desired coordinate system.

        Returns
        -------
        EdgeSurfaces | None
            Packed triangle support positions if any of the drawn strokes meet a filled face.

        Examples
        --------
        >>> incidence = EdgeIncidence([(0, 1)])
        >>> incidence.add_face([0, 1, 2], [(0, 1, 2)])
        >>> supports = incidence.pack([[0, 0, 0], [1, 0, 0], [0, 1, 0]].__getitem__)
        >>> supports is not None and supports.points.tolist() == [[0.0, 1.0, 0.0]]
        True

        """
        points = []
        offsets = [0]
        for edge in self._edges:
            points.extend(coordinates(key) for key in self._opposite[edge])
            offsets.append(len(points))
        return EdgeSurfaces(np.asarray(points, dtype=np.float64), tuple(offsets)) if points else None
