"""Draw Core parametric surfaces and their sampled linework."""

from typing import TYPE_CHECKING

import numpy as np

from compas.colors import Color
from compas.linalg import transform_points

from .sampled_drawing import sampled_strokes
from .sampled_drawing import transform_normals
from .scene_colors import channel_color
from .scene_drawing import ObjectDrawing

if TYPE_CHECKING:
    from compas.scene import SurfaceObject


def draw_surface(target: "SurfaceObject") -> ObjectDrawing:
    """Sample a smoothly shaded fill, boundary and seam strokes, and interior isocurves.

    Parameters
    ----------
    target
        The Core occurrence supplying the surface, placement, and display settings.

    Returns
    -------
    ObjectDrawing
        The authored drawing channels and any boundary strokes for Wireframe.

    Examples
    --------
    >>> from compas.geometry import PlanarSurface
    >>> from compas.scene import Scene
    >>> occurrence = Scene().add(PlanarSurface(), u_resolution=2, v_resolution=3, show_boundary=False)
    >>> drawing = draw_surface(occurrence)
    >>> drawing.faces.shape
    (36, 6)
    >>> drawing.normals[0].tolist()
    [0.0, 0.0, 1.0]
    >>> drawing.wireframe()[0].rows.shape
    (20, 6)

    """
    surface = target.surface
    faces = np.empty((0, 6), dtype=np.float32)
    if not (target.show_fill or target.show_boundary or target.show_isocurves):
        return ObjectDrawing(faces, ())

    periodic_u, periodic_v = surface.is_periodic_u, surface.is_periodic_v
    nu, nv = target.u_resolution, target.v_resolution
    if periodic_u or periodic_v:
        # Keep a complete ring and an intermediate row between possible poles.
        nu = max(nu, 3 if periodic_u else 2)
        nv = max(nv, 3 if periodic_v else 2)

    normals = None
    if target.show_fill:
        tessellation = surface.to_tessellation(nu=nu, nv=nv)
        vertices = np.asarray(tessellation.vertices, dtype=np.float64)
        transformation = target.worldtransformation
        indices = np.asarray(tessellation.triangles, dtype=np.intp).reshape(-1)
        corners = transform_points(vertices, transformation, use_numpy=True)[indices]
        color = target.color or Color.white()
        faces = np.column_stack((corners, np.broadcast_to(color.rgb, corners.shape))).astype(np.float32)
        if len(indices) and tessellation.vertex_normals is not None:
            world_normals = transform_normals(np.asarray(tessellation.vertex_normals, dtype=np.float64), transformation)
            if world_normals is not None:
                normals = world_normals[indices]
    else:
        vertices = np.asarray(surface.pointgrid(nu=nu + 1, nv=nv + 1), dtype=np.float64)

    grid = vertices.reshape(nu + 1, nv + 1, 3)
    boundary = None
    if target.show_boundary or target.show_fill:
        # The first and last paths coincide in each periodic direction.
        sides = [grid[0, :]]
        if not periodic_u:
            sides.append(grid[-1, :])
        sides.append(grid[:, 0])
        if not periodic_v:
            sides.append(grid[:, -1])
        boundary = sampled_strokes(target, sides, channel_color(target, "boundary_color"), target.boundary_width)

    components = []
    if target.show_boundary and boundary is not None:
        components.append(boundary)
    if target.show_isocurves:
        u_curves = grid[1:-1]
        v_curves = grid.swapaxes(0, 1)[1:-1]
        isocurves = sampled_strokes(target, [*u_curves, *v_curves], channel_color(target, "isocurve_color"), target.isocurve_width)
        if isocurves is not None:
            components.append(isocurves)
    outline = (lambda: boundary) if boundary is not None and target.show_fill and not target.show_boundary else None
    return ObjectDrawing(faces, tuple(components), outline, normals)
