"""Draw unique topological vertices, edges, and faces of Core volumetric meshes."""

from collections.abc import Iterable
from dataclasses import replace
from functools import partial
from itertools import chain
from itertools import pairwise
from typing import TYPE_CHECKING
from typing import cast

import numpy as np

from compas.colors import Color
from compas.colors import ColorDict
from compas.geometry import triangulate_polygon
from compas.scene import VolMeshObject

from .edge_surfaces import EdgeIncidence
from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive
from .snap_query import AnchorPoints

if TYPE_CHECKING:
    from compas.typing import RealNumber

type Edge = tuple[int, int]
type Face = tuple[list[int], Color]


def draw_volmesh(target: VolMeshObject) -> ObjectDrawing:
    """Draw selected components with edge support, vertex identities, and snap points.

    Parameters
    ----------
    target
        The occurrence supplying topology, selection, placement, and appearance.

    Returns
    -------
    ObjectDrawing
        Shaded face sheets, unique edge strokes and vertex markers, and any remaining Wireframe outlines.

    Examples
    --------
    >>> from compas.datastructures import VolMesh
    >>> grid = VolMesh.from_meshgrid(2, 1, 1, 2, 1, 1)
    >>> drawing = draw_volmesh(VolMeshObject(item=grid))
    >>> len(drawing.faces) // 3, len(drawing.components[0].rows) // 2
    (22, 20)

    """
    volmesh = target.volmesh
    faces = _selected_faces(target)
    edges: dict[Edge, Edge] = {}
    if target.show_edges and target.edge_width > 0:
        selected = ((u, v) for u, v in target.edge_keys if volmesh.has_edge((u, v)) or volmesh.has_edge((v, u))) if target.edge_keys else volmesh.edges()
        for u, v in selected:
            edges.setdefault((min(u, v), max(u, v)), (u, v))

    vertices: tuple[int, ...] = ()
    if target.show_vertices and target.vertex_size > 0:
        selected_vertices = (key for key in target.vertex_keys if volmesh.has_vertex(key)) if target.vertex_keys else volmesh.vertices()
        vertices = tuple(dict.fromkeys(selected_vertices))

    positions = target.vertex_xyz if faces or edges or vertices else {}
    incidence = EdgeIncidence(edges) if edges and faces else None
    vertex_colors = cast(ColorDict, target.vertex_color)
    rows = []
    face_vertex_keys = []
    for keys, color in faces:
        triangles = [(0, 1, 2)] if len(keys) == 3 else triangulate_polygon([volmesh.vertex_coordinates(key) for key in keys])
        if incidence is not None:
            incidence.add_face(keys, triangles)
        if vertices:
            face_vertex_keys.extend((tuple(keys),) * len(triangles))
        for triangle in triangles:
            for index in triangle:
                key = keys[index]
                shade = vertex_colors[key] if target.use_vertex_colors else color
                rows.append((*positions[key], *shade.rgb))
    batch = _edge_batch(target, edges.values(), positions)
    if batch is not None and incidence is not None:
        batch = replace(batch, edge_surfaces=incidence.pack(positions.__getitem__))
    components = [batch] if batch is not None else []
    if vertices:
        markers = [(*positions[key], *vertex_colors[key].rgb) for key in vertices]
        components.append(ComponentDrawing(target.guid, Primitive.POINTS, np.asarray(markers, dtype=np.float32), target.vertex_size, vertex_keys=vertices))
    outline = partial(_face_outline, target, faces, edges, positions) if faces else None
    triangles = np.asarray(rows, dtype=np.float32).reshape(-1, 6)
    snap_points = (triangles[:, :3],) if batch is None else (triangles[:, :3], batch.rows[:, :3])
    keys = tuple(dict.fromkeys(chain(vertices, (key for loop, _ in faces for key in loop), (key for edge in edges.values() for key in edge))))
    anchors = AnchorPoints(target.guid, "vertex", np.asarray([positions[key] for key in keys], dtype=np.float32), keys) if keys else None
    return ObjectDrawing(triangles, tuple(components), outline, snap_points=snap_points, face_vertex_keys=tuple(face_vertex_keys), anchors=anchors)


def _selected_faces(target: VolMeshObject) -> list[Face]:
    """Resolve selected half-faces and cells to one sheet per topological face.

    Parameters
    ----------
    target
        The occurrence supplying the explicit faces, selected cells, and colors.

    Returns
    -------
    list[Face]
        Ordered vertex loops and colors. An explicit face takes precedence, then the lowest selected cell key.

    Examples
    --------
    >>> from compas.datastructures import VolMesh
    >>> len(_selected_faces(VolMeshObject(item=VolMesh.from_meshgrid(nx=1))))
    6

    """
    volmesh = target.volmesh
    face_colors = cast(ColorDict, target.face_color)
    cell_colors = cast(ColorDict, target.cell_color)
    face_keys = (key for key in target.face_keys if volmesh.has_halfface(key)) if target.face_keys else volmesh.faces()
    cell_keys = (key for key in target.cell_keys if volmesh.has_cell(key)) if target.cell_keys else volmesh.cells()
    explicit = ((face, face_colors[face]) for face in face_keys) if target.show_faces else ()
    cells = ((face, cell_colors[cell]) for cell in sorted(set(cell_keys)) for face in volmesh.cell_faces(cell)) if target.show_cells else ()
    faces = {}
    for face, color in chain(explicit, cells):
        keys = volmesh.halfface_vertices(face)
        # Core identifies a face by its vertex keys, independent of half-face orientation.
        faces.setdefault(tuple(sorted(keys)), (keys, color))
    return list(faces.values())


def _edge_batch(target: VolMeshObject, edges: Iterable[Edge], positions: dict[int, list["RealNumber"]]) -> ComponentDrawing | None:
    """Pack unique edges and retain the endpoint keys when markers are enabled.

    Parameters
    ----------
    target
        The occurrence supplying the draw owner, edge colors, and width.
    edges
        The unique edges, retaining their requested orientation for color lookup.
    positions
        World-space vertex coordinates by key.

    Returns
    -------
    ComponentDrawing | None
        The line batch, if there are edges to draw.

    Examples
    --------
    >>> _edge_batch(VolMeshObject(edge_width=3), [(0, 1)], {0: [0, 0, 0], 1: [1, 0, 0]}).size
    3

    """
    colors = cast(ColorDict, target.edge_color)
    rows = []
    vertex_keys = []
    track_markers = target.show_vertices and target.vertex_size > 0
    for edge in edges:
        reverse = edge[::-1]
        color = colors[reverse] if edge not in colors and reverse in colors else colors[edge]
        rows.extend((*positions[key], *color.rgb) for key in edge)
        if track_markers:
            vertex_keys.extend(edge)
    if not rows:
        return None
    width = target.edge_width if target.edge_width > 0 else 1.0
    return ComponentDrawing(target.guid, Primitive.LINES, np.asarray(rows, dtype=np.float32), width, vertex_keys=tuple(vertex_keys) if track_markers else None)


def _face_outline(target: VolMeshObject, faces: list[Face], drawn: dict[Edge, Edge], positions: dict[int, list["RealNumber"]]) -> ComponentDrawing | None:
    """Draw remaining face-loop edges when the viewport uses Wireframe mode.

    Parameters
    ----------
    target
        The occurrence supplying the edge appearance.
    faces
        The unique face loops with their fill colors.
    drawn
        The canonical edges already drawn in the independent edge channel.
    positions
        World-space vertex coordinates by key.

    Returns
    -------
    ComponentDrawing | None
        Any face perimeter strokes not already provided by the edge channel.

    Examples
    --------
    >>> from compas.datastructures import VolMesh
    >>> grid = VolMesh.from_meshgrid(nx=1)
    >>> target = VolMeshObject(item=grid, show_edges=False)
    >>> len(draw_volmesh(target).wireframe()[0].rows)
    24

    """
    edges = {}
    for loop, _ in faces:
        for u, v in pairwise([*loop, loop[0]]):
            key = min(u, v), max(u, v)
            if key not in drawn:
                edges.setdefault(key, (u, v))
    return _edge_batch(target, edges.values(), positions)
