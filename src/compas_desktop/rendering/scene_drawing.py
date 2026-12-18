"""Drawing data and the scene objects that own it."""

from collections.abc import Callable
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from dataclasses import replace
from enum import IntEnum
from itertools import chain
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

from .arrowheads import ProjectedArrowhead
from .arrowheads import project_arrowheads
from .snap_query import SnapQuery
from .window_picking import WindowPicker

if TYPE_CHECKING:
    from compas.geometry import Transformation

    from ..config import GridSettings
    from .edge_surfaces import EdgeSurfaces
    from .gaussian_drawing import GaussianDrawing
    from .snap_query import AnchorLine
    from .snap_query import AnchorPoints

type VertexRows = NDArray[np.float32]
type FaceVertexKeys = tuple[tuple[int, ...], ...]
type ObjectPlacement = Callable[["Transformation"], ObjectDrawing]

_LINE_PICK_RADIUS = 4.0  # Logical pixels from the projected centerline.


class Primitive(IntEnum):
    """The number of rows that form a component primitive.

    Examples
    --------
    >>> int(Primitive.LINES)
    2

    """

    POINTS = 1
    LINES = 2
    TRIANGLES = 3


@dataclass(frozen=True, slots=True)
class ComponentDrawing:
    """A styled batch of points, strokes, or unlit section fills.

    Parameters
    ----------
    guid
        The scene occurrence that owns this drawing batch.
    primitive
        The drawing mode for the component rows.
    rows
        Packed world-space XYZ and RGB vertex rows.
    size
        Point diameter or line width in logical pixels. Unused for triangles.
    arrowhead
        Whether each line ends in a screen-space arrowhead.
    vertex_keys
        Optional source vertex key for each row, used for topology-aware marker overlays.
    snap_enabled
        Whether point markers participate in distance measurement snapping.
    round_points
        Whether point markers are circular. The default marker is square.
    round_caps
        Whether strokes have round ends that overlap at adjacent section segments.
    edge_surfaces
        Optional support points from the incident triangles of each stroke segment.

    Examples
    --------
    >>> from uuid import uuid4
    >>> rows = np.array([[0, 0, 0, 1, 0, 0]], dtype=np.float32)
    >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, rows, 6.0)
    >>> batch.size
    6.0

    """

    guid: UUID
    primitive: Primitive
    rows: VertexRows
    size: float
    arrowhead: bool = False
    vertex_keys: tuple[int, ...] | None = None
    snap_enabled: bool = True
    round_points: bool = False
    round_caps: bool = False
    edge_surfaces: "EdgeSurfaces | None" = field(default=None, compare=False, repr=False)

    def has_same_layout(self, other: "ComponentDrawing") -> bool:
        """Check whether a batch can reuse the same buffer ranges and draw state.

        Parameters
        ----------
        other
            The batch whose layout is being compared.

        Returns
        -------
        bool
            Whether the layouts agree, independent of vertex and support point values.

        Examples
        --------
        >>> batch = ComponentDrawing(UUID(int=1), Primitive.POINTS, np.zeros((2, 6), dtype=np.float32), 6.0)
        >>> batch.has_same_layout(replace(batch, rows=np.ones_like(batch.rows)))
        True
        >>> batch.has_same_layout(replace(batch, size=8.0))
        False
        >>> batch.has_same_layout(replace(batch, rows=batch.rows[:1]))
        False

        """
        offsets = self.edge_surfaces.offsets if self.edge_surfaces is not None else ()
        other_offsets = other.edge_surfaces.offsets if other.edge_surfaces is not None else ()
        return (
            type(self) is type(other)
            and self.rows.shape == other.rows.shape
            and self.guid == other.guid
            and self.primitive == other.primitive
            and self.size == other.size
            and self.arrowhead == other.arrowhead
            and self.vertex_keys == other.vertex_keys
            and self.snap_enabled == other.snap_enabled
            and self.round_points == other.round_points
            and self.round_caps == other.round_caps
            and offsets == other_offsets
        )

    def pick_depth(self, matrix: VertexRows, screen: NDArray[np.float64], viewport: NDArray[np.float64]) -> float:
        """Return the closest projected depth of a direct hit, or infinity.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        screen
            The cursor position in normalized device coordinates.
        viewport
            Half the viewport width and height in logical pixels.

        Returns
        -------
        float
            The normalized depth of the frontmost hit, or infinity.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[0, 0, 0, 1, 0, 0]], dtype=np.float32)
        >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, rows, 6.0)
        >>> batch.pick_depth(np.eye(4, dtype=np.float32), np.zeros(2), np.array([400, 300]))
        0.0

        """
        depth, _ = self._pick_hit(matrix, screen, viewport)
        return depth

    def _pick_hit(self, matrix: VertexRows, screen: NDArray[np.float64], viewport: NDArray[np.float64]) -> tuple[float, float]:
        """Return the nearest direct hit depth and the distance to the nearest line.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        screen
            The cursor position in normalized device coordinates.
        viewport
            Half the viewport width and height in logical pixels.

        Returns
        -------
        tuple[float, float]
            The direct-hit depth and the distance to the nearest line, or infinity for either missing result.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[0, 0, 0, 1, 0, 0]], dtype=np.float32)
        >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, rows, 6.0)
        >>> depth, distance = batch._pick_hit(np.eye(4, dtype=np.float32), np.zeros(2), np.array([400, 300]))
        >>> depth, distance
        (0.0, inf)

        """
        if self.primitive is Primitive.TRIANGLES:
            _, depth = _pick_triangles(self.rows, matrix, *screen)
            return depth, np.inf
        points = np.column_stack((self.rows[:, :3], np.ones(len(self.rows)))) @ matrix.T
        points = points.reshape(-1, int(self.primitive), 4)
        if self.primitive is Primitive.LINES:
            for sign in (-1, 1):
                depth = points[:, :, 3] + sign * points[:, :, 2]
                points, depth = points[(depth >= 0).any(axis=1)], depth[(depth >= 0).any(axis=1)]
                for end in (0, 1):
                    outside = depth[:, end] < 0
                    a, b = points[outside, end], points[outside, 1 - end]
                    fraction = depth[outside, end] / (depth[outside, end] - depth[outside, 1 - end])
                    points[outside, end] = a + fraction[:, None] * (b - a)
        points = points[(points[:, :, 3] > 0).all(axis=1)]
        projected = points[:, :, :3] / points[:, :, 3:]
        start = projected[:, 0]
        offset = (screen - start[:, :2]) * viewport
        if self.primitive is Primitive.POINTS:
            distance = np.linalg.norm(offset, axis=1) if self.round_points else np.max(np.abs(offset), axis=1)
            depths = start[:, 2]
            hits = distance <= self.size / 2
            line_distance = np.inf
        else:
            direction = projected[:, 1] - start
            pixels = direction[:, :2] * viewport
            lengths = np.einsum("ij,ij->i", pixels, pixels)
            fraction = np.divide(np.einsum("ij,ij->i", offset, pixels), lengths, out=np.zeros_like(lengths), where=lengths > 0)
            on_segment = (fraction >= 0) & (fraction <= 1)
            fraction = np.clip(fraction, 0, 1)
            distance = np.linalg.norm(offset - fraction[:, None] * pixels, axis=1)
            depths = start[:, 2] + fraction * direction[:, 2]
            valid = (lengths > 0) & (np.abs(depths) <= 1)
            hits = (distance <= self.size / 2) & (on_segment | self.round_caps) & valid
            line_distance = np.min(distance[valid], initial=np.inf)
        depth = np.min(depths[hits & (np.abs(depths) <= 1)], initial=np.inf)
        return float(depth), float(line_distance)


@dataclass(frozen=True, slots=True)
class ObjectDrawing:
    """Face triangles and optional component batches from one renderer.

    Parameters
    ----------
    faces
        The packed XYZ and RGB rows for face triangles.
    components
        The batches of styled point and line geometry.
    face_outline
        Optional factory for source geometry edges, evaluated in Wireframe mode.
    normals
        Optional world-space normal for each face row, for smooth lighting.
    snap_points
        World-space XYZ rows for visible geometric vertices without point markers.
    face_vertex_keys
        Source polygon vertex keys for each drawn triangle that can receive marker overlays.
    anchors
        Displayed points with semantic identities for associative dimensions.
    anchor_line
        The displayed segment of a source line, if applicable.
    splats
        The occurrence's world-space Gaussian kernels.

    Examples
    --------
    >>> from uuid import uuid4
    >>> rows = np.array([[0, 0, 0, 1, 0, 0]], dtype=np.float32)
    >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, rows, 6.0)
    >>> drawing = ObjectDrawing(np.empty((0, 6), dtype=np.float32), (batch,))
    >>> drawing.components[0] is batch
    True

    """

    faces: VertexRows
    components: tuple[ComponentDrawing, ...]
    face_outline: Callable[[], ComponentDrawing | None] | None = None
    normals: VertexRows | None = None
    snap_points: tuple[VertexRows, ...] = ()
    face_vertex_keys: FaceVertexKeys = ()
    anchors: "AnchorPoints | None" = None
    anchor_line: "AnchorLine | None" = None
    splats: tuple["GaussianDrawing", ...] = ()

    def wireframe(self) -> tuple[ComponentDrawing, ...]:
        """Combine native channels and source edges for display without their incident faces.

        Returns
        -------
        tuple[ComponentDrawing, ...]
            Point and line batches for Wireframe mode.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[0, 0, 0, 1, 0, 0]], dtype=np.float32)
        >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, rows, 6.0)
        >>> drawing = ObjectDrawing(np.empty((0, 6), dtype=np.float32), (batch,))
        >>> drawing.wireframe() == (batch,)
        True

        """
        outline = self.face_outline() if self.face_outline is not None else None
        components = tuple(replace(batch, edge_surfaces=None) if batch.edge_surfaces is not None else batch for batch in self.components)
        return (outline, *components) if outline is not None else components


@dataclass(frozen=True, slots=True)
class SceneDrawing:
    """World-space triangle rows and their per-object vertex ranges.

    Parameters
    ----------
    vertices
        The packed world-space XYZ and RGB rows for scene triangles.
    ranges
        The triangle row range owned by each scene occurrence.
    components
        The batches of styled point and line geometry.
    normals
        World-space normals aligned with `vertices`, with zeros for flat-shaded faces.
        None when no occurrence supplies normals.
    snap_points
        World-space XYZ batches for geometry vertices eligible for distance measurement.
    face_vertex_keys
        Source polygon vertex keys for indexed face batches, keyed by occurrence.
    anchors
        Displayed point batches with stable identities.
    anchor_lines
        Displayed source lines and their parameter ranges.
    splats
        The scene's visible Gaussian drawing batches.

    Examples
    --------
    >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
    >>> drawing.pick(np.eye(4, dtype=np.float32), 50, 50, 100, 100) is None
    True

    """

    vertices: VertexRows
    ranges: Mapping[UUID, range]
    components: tuple[ComponentDrawing, ...] = ()
    normals: VertexRows | None = None
    snap_points: tuple[VertexRows, ...] = ()
    face_vertex_keys: Mapping[UUID, FaceVertexKeys] = field(default_factory=dict)
    anchors: tuple["AnchorPoints", ...] = ()
    anchor_lines: tuple["AnchorLine", ...] = ()
    splats: tuple["GaussianDrawing", ...] = ()

    @property
    def object_guids(self) -> frozenset[UUID]:
        """Return the scene objects with visible drawing batches.

        Returns
        -------
        frozenset[UUID]
            The identifiers of the objects that contribute drawing batches.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[0, 0, 0, 1, 0, 0]], dtype=np.float32)
        >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, rows, 6.0)
        >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {}, (batch,))
        >>> drawing.object_guids == frozenset({batch.guid})
        True

        """
        return frozenset(self.ranges).union(batch.guid for batch in chain(self.components, self.splats))

    def positions(self, guids: frozenset[UUID] | None = None) -> VertexRows:
        """Return the positions used to fit and clip the enabled drawing channels.

        Parameters
        ----------
        guids
            The scene occurrence identifiers.

        Returns
        -------
        VertexRows
            The XYZ coordinates to include when framing the selected geometry.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[0, 0, 0, 1, 0, 0]], dtype=np.float32)
        >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, rows, 6.0)
        >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {}, (batch,))
        >>> drawing.positions(frozenset({batch.guid})).tolist()
        [[0.0, 0.0, 0.0]]

        """
        positions = [self.vertices[:, :3]] if guids is None else [self.vertices[span.start : span.stop, :3] for guid, span in self.ranges.items() if guid in guids]
        positions.extend(batch.rows[:, :3] for batch in self.components if guids is None or batch.guid in guids)
        positions.extend(batch.bounds() for batch in self.splats if guids is None or batch.guid in guids)
        return np.concatenate(positions) if positions else self.vertices[:0, :3]

    def pick(self, matrix: NDArray[np.float32], x: float, y: float, width: int, height: int) -> UUID | None:
        """Pick visible faces, fills, and components before looking for a nearby line.

        Projected bounds filter component batches before exact depth and distance tests.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        x
            The horizontal cursor coordinate in logical pixels.
        y
            The vertical cursor coordinate in logical pixels.
        width
            The width in pixels.
        height
            The height in pixels.

        Returns
        -------
        UUID | None
            The GUID of the picked occurrence, or None when there is no hit.

        Examples
        --------
        >>> from uuid import uuid4
        >>> rows = np.array([[0, 0, 0, 1, 0, 0]], dtype=np.float32)
        >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, rows, 6.0)
        >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {}, (batch,))
        >>> drawing.pick(np.eye(4, dtype=np.float32), 400, 300, 800, 600) == batch.guid
        True

        """
        if width <= 0 or height <= 0 or not (0 <= x < width and 0 <= y < height):
            return None

        for head in reversed(self.arrowheads(matrix, (width, height))):
            if head.contains(x, y):
                return head.guid

        screen = np.array([2 * x / width - 1, 1 - 2 * y / height])
        viewport = np.array([width / 2, height / 2])
        guid, depth = self._pick_triangle(matrix, *screen)
        priority = 0
        nearby_guid, nearby_distance = None, np.inf
        components = [batch for batch in self.components if len(batch.rows)]
        if len(components) > 1:
            picker = WindowPicker(matrix, (width, height), ((x, y), (x, y)), crossing=True)
            padding = np.array(
                [
                    max(abs(batch.size) / 2 if batch.primitive is not Primitive.TRIANGLES else 0.0, _LINE_PICK_RADIUS if batch.primitive is Primitive.LINES else 0.0)
                    for batch in components
                ]
            )
            overlaps = picker.overlaps_batches([batch.rows[:, :3] for batch in components], padding)
            components = [batch for batch, overlap in zip(components, overlaps, strict=True) if overlap]
        for component in components:
            candidate, line_distance = component._pick_hit(matrix, screen, viewport)
            candidate_priority = {Primitive.TRIANGLES: 0, Primitive.LINES: 1, Primitive.POINTS: 2}[component.primitive]
            if np.isfinite(candidate) and (candidate < depth - 1e-7 or (candidate <= depth + 1e-7 and candidate_priority >= priority)):
                guid, depth = component.guid, candidate
                priority = candidate_priority
            if line_distance <= _LINE_PICK_RADIUS and line_distance < nearby_distance:
                nearby_guid, nearby_distance = component.guid, line_distance
        for batch in self.splats:
            candidate = batch.pick_depth(matrix, screen, (width, height))
            if candidate < depth:
                guid, depth = batch.guid, candidate
        return nearby_guid if guid is None else guid

    def snap_point(self, matrix: VertexRows, position: tuple[float, float], viewport: tuple[int, int], grid: "GridSettings") -> tuple[float, float, float] | None:
        """Resolve the nearest visible measurement point within the click tolerance.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        position
            The pointer position in logical pixels.
        viewport
            The viewport width and height in logical pixels.
        grid
            The XY grid settings.

        Returns
        -------
        tuple[float, float, float] | None
            The world-space point, or None if no candidate is close enough.

        Examples
        --------
        >>> from compas_desktop.config import GridSettings
        >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
        >>> drawing.snap_point(np.eye(4, dtype=np.float32), (50, 50), (100, 100), GridSettings())
        (0.0, 0.0, 0.0)

        """
        return self.snap_query(matrix, viewport).point_at(position, grid)

    def snap_query(self, matrix: VertexRows, viewport: tuple[int, int], *, associative: bool = False) -> SnapQuery:
        """Index eligible snap targets, occluding faces, and section fills for the view.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        viewport
            The viewport dimensions in logical pixels.
        associative
            Whether to index only geometry that can supply a stable component anchor.

        Returns
        -------
        SnapQuery
            The indexed scene points and nearby occluding faces for the fixed view.

        Examples
        --------
        >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
        >>> drawing.snap_query(np.eye(4, dtype=np.float32), (100, 100)).viewport
        (100, 100)

        """
        fills = tuple(batch.rows[:, :3] for batch in self.components if batch.primitive is Primitive.TRIANGLES)
        positions = np.concatenate((self.vertices[:, :3], *fills)) if fills else self.vertices[:, :3]
        triangles = positions.reshape(-1, 3, 3)
        empty = np.empty((0, 3), dtype=np.float32)
        if associative:
            points = np.concatenate((empty, *(batch.positions for batch in self.anchors)))
            return SnapQuery(points, triangles, matrix, viewport, anchors=self.anchors, lines=self.anchor_lines)
        markers = (batch.rows[:, :3] for batch in self.components if batch.primitive is Primitive.POINTS and batch.snap_enabled)
        points = np.concatenate((empty, *self.snap_points, *markers))
        return SnapQuery(points, triangles, matrix, viewport)

    def arrowheads(self, matrix: VertexRows, viewport: tuple[int, int]) -> tuple[ProjectedArrowhead, ...]:
        """Project the arrowheads of the drawn scene into the viewport.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        viewport
            The logical viewport width and height.

        Returns
        -------
        tuple[ProjectedArrowhead, ...]
            The viewport glyphs in drawing order.

        Examples
        --------
        >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
        >>> drawing.arrowheads(np.eye(4, dtype=np.float32), (100, 100))
        ()

        """
        return tuple(head for batch in self.components if batch.arrowhead for head in project_arrowheads(batch, matrix, viewport))

    def pick_window(self, matrix: NDArray[np.float32], start: tuple[float, float], end: tuple[float, float], width: int, height: int) -> tuple[UUID, ...]:
        """Select drawn occurrences, including their section fills, with a window.

        Accept fully contained batches with a drawable primitive before testing other candidates.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        start
            The starting cursor position in logical pixels.
        end
            The ending cursor position in logical pixels.
        width
            The logical viewport width.
        height
            The logical viewport height.

        Returns
        -------
        tuple[UUID, ...]
            The matching occurrence GUIDs, including those behind other drawn objects.

        Examples
        --------
        >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
        >>> drawing.pick_window(np.eye(4, dtype=np.float32), (10, 10), (80, 80), 100, 100)
        ()

        """
        x0, y0 = start
        x1, y1 = end
        lower = (max(0.0, min(x0, x1)), max(0.0, min(y0, y1)))
        upper = (min(width, max(x0, x1)), min(height, max(y0, y1)))
        if lower[0] >= upper[0] or lower[1] >= upper[1]:
            return ()

        picker = WindowPicker(matrix, (width, height), (lower, upper), crossing=x1 < x0)
        faces = ((guid, self.vertices[span.start : span.stop, :3], 3, None, False, False) for guid, span in self.ranges.items())
        components = (
            (batch.guid, batch.rows[:, :3], int(batch.primitive), None if batch.primitive is Primitive.TRIANGLES else batch.size, batch.round_points, batch.round_caps)
            for batch in self.components
        )
        batches = [batch for batch in chain(faces, components) if len(batch[1])]
        heads = self.arrowheads(matrix, (width, height))
        candidates = None
        contained = np.zeros(len(batches), dtype=bool)
        if len(batches) > 1:
            padding = np.array([size / 2 if size is not None else 0.0 for _, _, _, size, _, _ in batches])
            overlaps, contained = picker.classify_batches([batch[1] for batch in batches], padding, [batch[2] for batch in batches])
            candidates = {batch[0] for batch, overlap in zip(batches, overlaps, strict=True) if overlap}
            candidates.update(head.guid for head in heads)
            candidates.update(batch.guid for batch in self.splats)
        matches: dict[UUID, list[bool]] = {}
        # Keep every batch of a candidate occurrence so its exact contour and selection order are preserved.
        for index, (guid, positions, count, size, round_points, round_caps) in enumerate(batches):
            if candidates is not None and guid not in candidates:
                continue
            match = True if contained[index] else picker.matches(positions, count, size=size, round_points=round_points, round_caps=round_caps)
            if match is not None:
                matches.setdefault(guid, []).append(match)
        for head in heads:
            matches.setdefault(head.guid, []).append(picker.matches_polygon(head.polygon))
        for batch in self.splats:
            match = batch.matches_window(matrix, (width, height), lower, upper, crossing=picker.crossing)
            if match is not None:
                matches.setdefault(batch.guid, []).append(match)
        accepts = any if picker.crossing else all
        return tuple(guid for guid, batches in matches.items() if accepts(batches))

    def _pick_triangle(self, matrix: VertexRows, clip_x: float, clip_y: float) -> tuple[UUID | None, float]:
        """Find the nearest intersected face inside the clip volume.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        clip_x
            The horizontal normalized device coordinate of the pick.
        clip_y
            The vertical normalized device coordinate of the pick.

        Returns
        -------
        tuple[UUID | None, float]
            The hit occurrence GUID and clip-space depth, or None and infinity for a miss.

        Examples
        --------
        >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
        >>> drawing._pick_triangle(np.eye(4, dtype=np.float32), 0.0, 0.0)
        (None, inf)

        """
        nearest, depth = _pick_triangles(self.vertices, matrix, clip_x, clip_y)
        if nearest is None:
            return None, depth
        guid = next((guid for guid, span in self.ranges.items() if nearest * 3 in span), None)
        return guid, depth


def _pick_triangles(rows: VertexRows, matrix: VertexRows, clip_x: float, clip_y: float) -> tuple[int | None, float]:
    """Find the nearest ray hit among ordinary faces or section fill triangles.

    Parameters
    ----------
    rows
        Packed XYZ and RGB rows for the triangle batch.
    matrix
        The world-to-clip transform.
    clip_x, clip_y
        The pick point in normalized device coordinates.

    Returns
    -------
    tuple[int | None, float]
        The hit triangle index and clip-space depth, or None and infinity.

    Examples
    --------
    >>> _pick_triangles(np.empty((0, 6), dtype=np.float32), np.eye(4, dtype=np.float32), 0, 0)
    (None, inf)

    """
    if not len(rows):
        return None, np.inf
    clip = np.array([[clip_x, clip_y, -1, 1], [clip_x, clip_y, 1, 1]])
    world = np.linalg.solve(matrix.astype(np.float64), clip.T).T
    near, far = world[:, :3] / world[:, 3:]
    direction = far - near
    triangles = rows[:, :3].reshape(-1, 3, 3).astype(np.float64)
    start, end, other = triangles.transpose(1, 0, 2)
    edge1, edge2 = end - start, other - start

    # Möller–Trumbore intersection, with the ray limited to the clip volume.
    cross = np.cross(direction, edge2)
    determinant = np.einsum("ij,ij->i", edge1, cross)
    threshold = np.finfo(float).eps * np.linalg.norm(edge1, axis=1) * np.linalg.norm(cross, axis=1)
    valid = np.abs(determinant) > threshold
    inverse = np.divide(1.0, determinant, out=np.zeros_like(determinant), where=valid)
    offset = near - start
    u = np.einsum("ij,ij->i", offset, cross) * inverse
    cross = np.cross(offset, edge1)
    v = (cross @ direction) * inverse
    distance = np.einsum("ij,ij->i", edge2, cross) * inverse
    valid &= (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (distance >= 0) & (distance <= 1)
    if not valid.any():
        return None, np.inf
    nearest = int(np.where(valid, distance, np.inf).argmin())
    hit = matrix @ np.append(near + distance[nearest] * direction, 1)
    return nearest, float(hit[2] / hit[3])
