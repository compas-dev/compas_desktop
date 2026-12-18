"""Cut world-space drawing primitives with oriented planes."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from numpy.typing import NDArray
from shapely import Polygon
from shapely import constrained_delaunay_triangles

from ..config import CutMode
from ..config import CuttingPlane
from ..interaction.plane_projection import plane_view_matrix
from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive
from .scene_drawing import VertexRows
from .section_areas import section_areas

if TYPE_CHECKING:
    from .snap_query import AnchorLine


def cut_object_drawing(drawing: ObjectDrawing, guid: UUID, cuts: tuple[CuttingPlane, ...], *, wireframe: bool) -> ObjectDrawing:
    """Clip an occurrence to the retained volume and draw styled sections.

    Parameters
    ----------
    drawing
        The enabled channels of the occurrence, in world coordinates.
    guid
        The owner of the section lines.
    cuts
        The active world-space cutting planes and their drawing styles.
    wireframe
        Whether to use the source edges in place of filled faces.

    Returns
    -------
    ObjectDrawing
        The retained drawing primitives and section lines.

    Examples
    --------
    >>> from compas.geometry import Plane
    >>> from uuid import uuid4
    >>> owner = uuid4()
    >>> faces = np.array([[-1, 0, -1, 1, 0, 0], [1, 0, 1, 1, 0, 0], [1, 1, 1, 1, 0, 0]], dtype=np.float32)
    >>> cuts = (CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Section"),)
    >>> result = cut_object_drawing(ObjectDrawing(faces, ()), owner, cuts, wireframe=False)
    >>> result.faces.shape, result.components[0].rows.shape
    ((0, 6), (2, 6))

    """
    clips = tuple(entry for entry in cuts if entry.mode is CutMode.CLIP)
    source = drawing
    if clips and wireframe:
        source = replace(drawing, components=drawing.wireframe(), face_outline=None, normals=None)
    for entry in clips:
        source = _cut_at_plane(source, guid, entry)

    result = source if clips else ObjectDrawing(drawing.faces[:0], ())
    components = list(result.components)
    snap_points = list(result.snap_points)
    for entry in cuts:
        if entry.mode is CutMode.SECTION:
            section = _cut_at_plane(source, guid, entry)
            components.extend(section.components)
            snap_points.extend(section.snap_points)
    fills = tuple(fill for entry in cuts if (fill := _filled_section(drawing.faces, guid, entry, clips)) is not None)
    return replace(result, components=(*fills, *components), snap_points=tuple(snap_points))


def _cut_at_plane(drawing: ObjectDrawing, guid: UUID, entry: CuttingPlane) -> ObjectDrawing:
    """Generate an outline and trim geometry and anchors on the positive side in Clip mode.

    Parameters
    ----------
    drawing
        The current world-space drawing channels.
    guid
        The occurrence that owns the generated outline.
    entry
        The oriented plane, its display mode, and the outline style.

    Returns
    -------
    ObjectDrawing
        The outline and any retained geometry, with its source attributes.

    Examples
    --------
    >>> from compas.geometry import Plane
    >>> from uuid import uuid4
    >>> drawing = ObjectDrawing(np.empty((0, 6), dtype=np.float32), ())
    >>> clip = CuttingPlane(Plane.worldXY(), CutMode.CLIP, "Clip")
    >>> _cut_at_plane(drawing, uuid4(), clip).faces.shape
    (0, 6)

    """
    point = np.asarray(list(entry.plane.point), dtype=np.float64)
    normal = np.asarray(list(entry.plane.normal), dtype=np.float64)
    keep_faces = entry.mode is CutMode.CLIP

    rows = drawing.faces if drawing.normals is None or not keep_faces else np.column_stack((drawing.faces, drawing.normals))
    distances = _distances(rows, point, normal).reshape(-1, 3)
    faces, indices, section = _cut_triangles(rows, distances, keep_faces)
    normals = faces[:, 6:] if faces.shape[1] > 6 else None
    keys = tuple(drawing.face_vertex_keys[index] for index in indices) if drawing.face_vertex_keys else ()
    components: tuple[ComponentDrawing, ...] = ()
    snap_points: tuple[VertexRows, ...] = ()
    anchors, anchor_line = None, None
    splats = ()
    if keep_faces:
        components = tuple(retained for batch in drawing.components for retained in _clip_component(batch, _distances(batch.rows, point, normal)))
        snap_points = tuple(points[_distances(points, point, normal) <= 0] for points in drawing.snap_points)
        splats = tuple(replace(batch, rows=batch.rows[keep]) for batch in drawing.splats if np.any(keep := _distances(batch.rows, point, normal) <= 0))
        if drawing.anchors is not None:
            source = drawing.anchors
            keep = _distances(source.positions, point, normal) <= 0
            anchor_keys = tuple(key for key, visible in zip(source.keys, keep, strict=True) if visible) if source.keys else ()
            anchors = replace(source, positions=source.positions[keep], keys=anchor_keys)
        if drawing.anchor_line is not None:
            anchor_line = _clip_anchor_line(drawing.anchor_line, _distances(drawing.anchor_line.positions, point, normal))

    if len(section):
        positions = section.reshape(-1, 3)
        section_rows = np.empty((len(positions), 6), dtype=np.float32)
        section_rows[:, :3] = positions
        section_rows[:, 3:] = entry.line_color
        components += (ComponentDrawing(guid, Primitive.LINES, section_rows, entry.line_weight, round_caps=True),)
        snap_points += (positions,)
    return ObjectDrawing(faces[:, :6], components, normals=normals, snap_points=snap_points, face_vertex_keys=keys, anchors=anchors, anchor_line=anchor_line, splats=splats)


def _filled_section(faces: VertexRows, guid: UUID, entry: CuttingPlane, clips: tuple[CuttingPlane, ...]) -> ComponentDrawing | None:
    """Fill the closed contours, then trim the fill against the other active clips.

    Parameters
    ----------
    faces
        World-space surface triangles before clipping.
    guid
        The scene occurrence supplying the surface.
    entry
        The plane and fill color.
    clips
        The active clipping planes, including the current entry if it is a clip.

    Returns
    -------
    ComponentDrawing | None
        The styled fill triangles when the section encloses an area.

    Examples
    --------
    >>> from compas.geometry import Plane
    >>> from uuid import uuid4
    >>> triangle = np.array([[0, 0, 0, 1, 1, 1], [1, 0, 0, 1, 1, 1], [0, 1, 0, 1, 1, 1]], dtype=np.float32)
    >>> entry = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Top", fill_color=(1, 0, 0))
    >>> _filled_section(triangle, uuid4(), entry, ()).rows[:, 3:].tolist()
    [[1.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.0, 0.0]]

    """
    if entry.fill_color is None or not len(faces):
        return None
    point = np.array(list(entry.plane.point))
    normal = np.array(list(entry.plane.normal))
    _, _, section = _cut_triangles(faces, _distances(faces, point, normal).reshape(-1, 3), False)
    axes = plane_view_matrix(entry.plane)[:2, :3]
    areas = section_areas((section - point) @ axes.T)
    if not areas:
        return None
    xy = np.array([triangle.exterior.coords[:-1] for area in areas for triangle in constrained_delaunay_triangles(area).geoms if isinstance(triangle, Polygon)]).reshape(-1, 2)
    rows = np.empty((len(xy), 6), dtype=np.float32)
    rows[:, :3] = xy @ axes + point
    rows[:, 3:] = entry.fill_color
    for clip in clips:
        if clip is not entry and len(rows):
            distances = _distances(rows, np.array(list(clip.plane.point)), np.array(list(clip.plane.normal)))
            rows, _, _ = _cut_triangles(rows, distances.reshape(-1, 3), True)
    return ComponentDrawing(guid, Primitive.TRIANGLES, rows, 0.0) if len(rows) else None


def _clip_anchor_line(line: "AnchorLine", distances: NDArray[np.float64]) -> "AnchorLine | None":
    """Clip an associative line and retain the source parameter at the cut.

    Parameters
    ----------
    line
        The displayed line segment and its source parameter interval.
    distances
        The signed plane distances of the endpoints.

    Returns
    -------
    AnchorLine | None
        The retained segment with updated parameters, if any.

    Examples
    --------
    >>> from uuid import uuid4
    >>> from .snap_query import AnchorLine
    >>> line = AnchorLine(uuid4(), np.array([[0, 0, 0], [1, 0, 0]], dtype=np.float32))
    >>> _clip_anchor_line(line, np.array([-1.0, 1.0])).parameters
    (0.0, 0.5)

    """
    outside = distances > 0
    if outside.all():
        return None
    if not outside.any():
        return line
    fraction = float(distances[0] / (distances[0] - distances[1]))
    positions = line.positions.copy()
    positions[outside] = line.positions[0] + fraction * (line.positions[1] - line.positions[0])
    first, last = line.parameters
    parameter = first + fraction * (last - first)
    return replace(line, positions=positions, parameters=(parameter, last) if outside[0] else (first, parameter))


def _distances(rows: VertexRows, point: NDArray[np.float64], normal: NDArray[np.float64]) -> NDArray[np.float64]:
    """Calculate signed distances and zero out near-plane roundoff.

    Parameters
    ----------
    rows
        Rows starting with world XYZ coordinates.
    point
        A point on the plane.
    normal
        The unit plane normal.

    Returns
    -------
    NDArray[np.float64]
        One signed distance per row.

    Examples
    --------
    >>> rows = np.array([[0, 0, -1], [0, 0, 0], [0, 0, 1]], dtype=np.float32)
    >>> _distances(rows, np.zeros(3), np.array([0.0, 0.0, 1.0])).tolist()
    [-1.0, 0.0, 1.0]

    """
    distances = (rows[:, :3] - point) @ normal
    distances[np.abs(distances) <= 1e-9] = 0.0
    return distances


def _intersection(first: VertexRows, second: VertexRows, first_distance: NDArray[np.float64], second_distance: NDArray[np.float64]) -> VertexRows:
    """Interpolate the coordinates and attributes of crossing edges.

    Parameters
    ----------
    first
        The first endpoint of every crossing edge.
    second
        The second endpoint of every crossing edge.
    first_distance
        Signed distances of the first endpoints.
    second_distance
        Signed distances of the second endpoints.

    Returns
    -------
    VertexRows
        One interpolated row per edge.

    Examples
    --------
    >>> first = np.array([[0, 0, -1]], dtype=np.float32)
    >>> second = np.array([[2, 0, 1]], dtype=np.float32)
    >>> np.array_equal(_intersection(first, second, np.array([-1.0]), np.array([1.0])), [[1, 0, 0]])
    True

    """
    # The symmetric expression gives shared edges the same cut vertex in either direction.
    return ((second * first_distance[:, None] - first * second_distance[:, None]) / (first_distance - second_distance)[:, None]).astype(np.float32)


def _cut_triangles(rows: VertexRows, distances: NDArray[np.float64], keep_faces: bool) -> tuple[VertexRows, NDArray[np.intp], VertexRows]:
    """Split partial triangles and collect the section of the drawn surface.

    Parameters
    ----------
    rows
        Triangle rows with XYZ and any interpolated attributes.
    distances
        Signed distances grouped by triangle.
    keep_faces
        Whether the result needs filled triangles on the retained side.

    Returns
    -------
    tuple[VertexRows, NDArray[np.intp], VertexRows]
        Retained rows, source indices per retained triangle, and section segments.

    Examples
    --------
    >>> triangle = np.array([[-1, 0, -1], [1, 0, 1], [1, 1, 1]], dtype=np.float32)
    >>> faces, source, section = _cut_triangles(triangle, np.array([[-1.0, 1.0, 1.0]]), True)
    >>> source.tolist(), np.array_equal(section, [[[0, 0, 0], [0, 0.5, 0]]])
    ([0], True)

    """
    triangles = rows.reshape(-1, 3, rows.shape[1])
    inside = distances <= 0
    counts = np.count_nonzero(inside, axis=1)
    mixed = np.flatnonzero((counts == 1) | (counts == 2))
    one_inside = counts[mixed] == 1

    # Rotate mixed triangles to start at the vertex on its own side of the plane.
    first = np.argmax(inside[mixed] == one_inside[:, None], axis=1)
    following, preceding = (first + 1) % 3, (first + 2) % 3
    a, b, c = triangles[mixed, first], triangles[mixed, following], triangles[mixed, preceding]
    da, db, dc = distances[mixed, first], distances[mixed, following], distances[mixed, preceding]
    ab, ac = _intersection(a, b, da, db), _intersection(a, c, da, dc)

    crossing = (distances[mixed] < 0).any(axis=1)
    section = _section_segments(triangles[:, :, :3], distances, np.stack((ab[crossing, :3], ac[crossing, :3]), axis=1))
    if not keep_faces:
        return rows[:0], np.empty(0, dtype=np.intp), section

    two_inside = ~one_inside
    pieces = np.concatenate(
        (
            np.stack((a[one_inside], ab[one_inside], ac[one_inside]), axis=1),
            np.stack((ab[two_inside], b[two_inside], c[two_inside]), axis=1),
            np.stack((ab[two_inside], c[two_inside], ac[two_inside]), axis=1),
        )
    )
    # A vertex already on the plane can produce a zero-length edge during a split.
    positions = pieces[:, :, :3]
    valid = (positions != np.roll(positions, 1, axis=1)).any(axis=2).all(axis=1)
    sources = np.concatenate((mixed[one_inside], mixed[two_inside], mixed[two_inside]))
    whole = np.flatnonzero(counts == 3)
    retained = np.concatenate((triangles[whole], pieces[valid])).reshape(-1, rows.shape[1])
    return retained, np.concatenate((whole, sources[valid])), section


def _section_segments(positions: VertexRows, distances: NDArray[np.float64], crossings: VertexRows) -> VertexRows:
    """Collect unique intersections and the perimeter of coplanar patches.

    Parameters
    ----------
    positions
        Triangle positions grouped as three XYZ rows per face.
    distances
        The signed distances grouped by triangle.
    crossings
        Section segments from triangles spanning both sides.

    Returns
    -------
    VertexRows
        A pair of world-space endpoints per section segment.

    Examples
    --------
    >>> triangle = np.array([[[0, 0, 0], [1, 0, 0], [0, 1, 0]]], dtype=np.float32)
    >>> _section_segments(triangle, np.zeros((1, 3)), np.empty((0, 2, 3), dtype=np.float32)).shape
    (3, 2, 3)

    """
    on_plane = distances == 0
    has_plane_edge = on_plane.sum(axis=1) >= 2
    coplanar = on_plane[has_plane_edge].all(axis=1)
    endpoints = positions[has_plane_edge]
    starts, ends = np.nonzero(on_plane[has_plane_edge] & np.roll(on_plane[has_plane_edge], -1, axis=1))
    boundary_edges = np.stack((endpoints[starts, ends], endpoints[starts, (ends + 1) % 3]), axis=1)

    edges = np.concatenate((boundary_edges, crossings))
    # Compare unordered endpoint pairs while retaining the original coordinates.
    order = np.lexsort((edges[:, :, 2], edges[:, :, 1], edges[:, :, 0]), axis=1)
    edges = np.take_along_axis(edges, order[:, :, None], axis=1).reshape(-1, 6)
    is_patch = np.concatenate((coplanar[starts], np.zeros(len(crossings), dtype=bool)))
    patch_edges, counts = np.unique(edges[is_patch], axis=0, return_counts=True)
    edges = np.unique(np.concatenate((patch_edges[counts == 1], edges[~is_patch])), axis=0).reshape(-1, 2, 3)
    return edges[(edges[:, 0] != edges[:, 1]).any(axis=1)]


def _clip_component(batch: ComponentDrawing, distances: NDArray[np.float64]) -> tuple[ComponentDrawing, ...]:
    """Trim a point or segment batch and preserve the retained rows' styling and face support.

    Parameters
    ----------
    batch
        A drawing batch containing points or independent segments.
    distances
        The signed distance from the cutting plane for each vertex row.

    Returns
    -------
    tuple[ComponentDrawing, ...]
        Retained batches, with arrowheads omitted at trimmed tips.

    Examples
    --------
    >>> from uuid import uuid4
    >>> rows = np.array([[-1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 0, 0]], dtype=np.float32)
    >>> batch = ComponentDrawing(uuid4(), Primitive.LINES, rows, 2, arrowhead=True)
    >>> (clipped,) = _clip_component(batch, np.array([-1.0, 1.0]))
    >>> clipped.rows[:, 0].tolist(), clipped.arrowhead
    ([-1.0, 0.0], False)

    """
    if (distances <= 0).all():
        return (batch,)

    count = int(batch.primitive)
    signed = distances.reshape(-1, count)
    keep = (signed <= 0).any(axis=1)
    rows = batch.rows.reshape(-1, count, 6)[keep]
    signed = signed[keep]
    keys = np.asarray(batch.vertex_keys).reshape(-1, count)[keep] if batch.vertex_keys is not None else None
    surfaces = batch.edge_surfaces
    segments = np.flatnonzero(keep) if surfaces is not None else None
    if batch.primitive is Primitive.LINES:
        for end in (0, 1):
            trim = signed[:, end] > 0
            rows[trim, end] = _intersection(rows[trim, end], rows[trim, 1 - end], signed[trim, end], signed[trim, 1 - end])
        keep = (rows[:, 0, :3] != rows[:, 1, :3]).any(axis=1)
        rows, signed = rows[keep], signed[keep]
        keys = keys[keep] if keys is not None else None
        segments = segments[keep] if segments is not None else None

    heads = (signed[:, -1] <= 0) & batch.arrowhead
    return tuple(
        replace(
            batch,
            rows=rows[mask].reshape(-1, 6),
            vertex_keys=tuple(keys[mask].flat) if keys is not None else None,
            arrowhead=arrowhead,
            edge_surfaces=surfaces.take(segments[mask]) if surfaces is not None and segments is not None else None,
        )
        for arrowhead, mask in ((False, ~heads), (True, heads))
        if mask.any()
    )
