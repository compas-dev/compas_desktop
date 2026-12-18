"""Render trimmed faces and topological overlays for bound BReps."""

import numpy as np
from numpy.typing import NDArray

from compas.colors import Color
from compas.geometry import Brep
from compas.linalg import transform_points
from compas.scene import BrepObject
from compas.scene import GeometryObject

from .point_renderer import point_component
from .sampled_drawing import sampled_strokes
from .sampled_drawing import transform_normals
from .scene_colors import channel_color
from .scene_drawing import ObjectDrawing


def draw_brep(target: GeometryObject) -> ObjectDrawing:
    """Draw trimmed faces and edges and expose the BRep vertices for snapping.

    Parameters
    ----------
    target
        The typed BRep occurrence or a binding made by an older generic scene object.

    Returns
    -------
    ObjectDrawing
        World-space faces and enabled topology overlays.

    Examples
    --------
    >>> target = BrepObject(Brep(), show_fill=False)
    >>> draw_brep(target).faces.shape
    (0, 6)

    """
    brep = target.geometry
    if not isinstance(brep, Brep):
        raise TypeError(f"BRep rendering requires a Brep binding for {target.name!r}. Received {type(brep).__name__}.")
    settings = target if isinstance(target, BrepObject) else None
    show_fill = settings is None or settings.show_fill
    show_edges = settings is not None and settings.show_edges
    faces = np.empty((0, 6), dtype=np.float32)
    normals = edges = None
    if show_fill or show_edges:
        tessellation = brep.to_tessellation()
        if show_fill and len(tessellation.triangles):
            positions = np.asarray(tessellation.vertices, dtype=np.float64)
            triangles = np.asarray(tessellation.triangles, dtype=np.intp)
            transformation = target.worldtransformation
            corners = transform_points(positions, transformation, use_numpy=True)[triangles.ravel()]
            color = target.color or Color.white()
            faces = np.column_stack((corners, np.broadcast_to(color.rgb, corners.shape))).astype(np.float32)
            if tessellation.vertex_normals is not None:
                vertex_normals = np.asarray(tessellation.vertex_normals, dtype=np.float64)
            else:
                vertex_normals = _indexed_vertex_normals(positions, triangles)
            world_normals = transform_normals(vertex_normals, transformation)
            if world_normals is not None:
                normals = world_normals[triangles.ravel()]
        width = settings.edge_width if settings is not None else 1.0
        if width > 0:
            paths = [np.asarray(path, dtype=np.float64).reshape(-1, 3) for path in tessellation.polylines]
            edges = sampled_strokes(target, paths, channel_color(target, "edge_color"), width)

    components = [edges] if show_edges and edges is not None else []
    if settings is not None and settings.show_vertices and settings.vertex_size > 0:
        if points := brep.points:
            components.append(point_component(target, points, settings.vertex_size, color=channel_color(target, "vertex_color")))
    outline = (lambda: edges) if edges is not None and show_fill and not show_edges else None
    snap_points = ()
    if (len(faces) or (show_edges and edges is not None)) and (points := brep.points):
        vertices = transform_points([tuple(point) for point in points], target.worldtransformation, use_numpy=True)
        snap_points = (vertices.astype(np.float32),)
    return ObjectDrawing(faces, tuple(components), outline, normals, snap_points)


def _indexed_vertex_normals(positions: NDArray[np.float64], triangles: NDArray[np.intp]) -> NDArray[np.float64]:
    """Average normals at shared indices, preserving breaks between native faces.

    Parameters
    ----------
    positions
        Item-space tessellation vertices.
    triangles
        Oriented triangle indices into the vertex rows.

    Returns
    -------
    NDArray[np.float64]
        Angle-weighted normal directions aligned with the positions.

    Examples
    --------
    >>> points = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    >>> triangles = np.array([[0, 1, 2]], dtype=np.intp)
    >>> normals = _indexed_vertex_normals(points, triangles)
    >>> bool(np.all(normals[:, :2] == 0) and np.all(normals[:, 2] > 0))
    True

    """
    corners = positions[triangles]
    edges = np.roll(corners, -1, axis=1) - corners
    faces = np.cross(edges[:, 0], -edges[:, 2])
    areas = np.linalg.norm(faces, axis=1)
    valid = areas > 0
    edges, areas = edges[valid], areas[valid]
    dots = -np.einsum("ijk,ijk->ij", edges, np.roll(edges, 1, axis=1))
    angles = np.arctan2(areas[:, None], dots)
    unit_faces = faces[valid] / areas[:, None]
    contributions = angles[:, :, None] * unit_faces[:, None, :]
    normals = np.zeros_like(positions)
    np.add.at(normals, triangles[valid].ravel(), contributions.reshape(-1, 3))
    return normals
