"""Render analytic solids with smooth lighting and their defining linework."""

from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from compas.colors import Color
from compas.geometry import Box
from compas.geometry import Capsule
from compas.geometry import Cone
from compas.geometry import Cylinder
from compas.geometry import Frame
from compas.geometry import Sphere
from compas.geometry import SphericalSurface
from compas.geometry import ToroidalSurface
from compas.geometry import Torus
from compas.linalg import transform_points

from .box_renderer import draw_box
from .sampled_drawing import sampled_strokes
from .sampled_drawing import transform_normals
from .scene_colors import channel_color
from .scene_drawing import ObjectDrawing

if TYPE_CHECKING:
    from compas.geometry import Shape
    from compas.geometry import Tessellation
    from compas.scene import ShapeObject


def draw_shape(target: "ShapeObject") -> ObjectDrawing:
    """Draw an analytic solid and its geometric edges.

    Parameters
    ----------
    target
        The occurrence supplying the solid, placement, and display settings.

    Returns
    -------
    ObjectDrawing
        The shaded exterior and optional edge strokes for the occurrence.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> occurrence = Scene().add(Cylinder(1, 2), u_resolution=12)
    >>> drawing = draw_shape(occurrence)
    >>> drawing.faces.shape
    (144, 6)
    >>> drawing.wireframe()[0].rows.shape
    (50, 6)

    """
    shape = target.shape
    if isinstance(shape, Box):
        return draw_box(target)
    nu, nv = target.u_resolution, target.v_resolution
    transformation = target.worldtransformation
    faces = np.empty((0, 6), dtype=np.float32)
    normals = None
    if target.show_fill and (tessellation := _shape_tessellation(shape, nu, nv)) is not None and len(tessellation.triangles):
        vertices = np.asarray(tessellation.vertices, dtype=np.float64)
        indices = np.asarray(tessellation.triangles, dtype=np.intp)
        corners = transform_points(vertices, transformation, use_numpy=True)[indices.ravel()]
        color = target.color or Color.white()
        faces = np.column_stack((corners, np.broadcast_to(color.rgb, corners.shape))).astype(np.float32)
        if tessellation.vertex_normals is not None:
            corner_normals = np.asarray(tessellation.vertex_normals, dtype=np.float64)[indices.ravel()]
        else:
            corner_normals = _shape_normals(shape, vertices[indices])
        if corner_normals is not None:
            normals = transform_normals(corner_normals, transformation)

    edges = None
    if (target.show_edges or target.show_fill) and target.edge_width > 0:
        edges = sampled_strokes(target, _shape_paths(shape, nu, nv), channel_color(target, "edge_color"), target.edge_width)
    components = (edges,) if target.show_edges and edges is not None else ()
    outline = (lambda: edges) if edges is not None and target.show_fill and not target.show_edges else None
    return ObjectDrawing(faces, components, outline, normals)


def _shape_tessellation(shape: "Shape", nu: int, nv: int) -> "Tessellation | None":
    """Use the resolution axes supported by the shape's tessellation producer.

    Parameters
    ----------
    shape
        The bound solid in item coordinates.
    nu
        The first parameter interval count.
    nv
        The second parameter interval count.

    Returns
    -------
    Tessellation | None
        The fill triangles, if the shape spans an area.

    Examples
    --------
    >>> _shape_tessellation(Cylinder(1, 2), 16, 16).number_of_triangles
    64

    """
    if isinstance(shape, Capsule):
        if shape.radius == 0:
            return None
        if shape.height == 0:
            return Sphere(shape.radius, frame=shape.frame).to_tessellation(nu=nu, nv=nv)
    if isinstance(shape, (Capsule, Sphere, Torus)):
        return shape.to_tessellation(nu=nu, nv=nv)
    if isinstance(shape, (Cone, Cylinder)):
        return shape.to_tessellation(nu=nu)
    return shape.to_tessellation()


def _shape_normals(shape: "Shape", triangles: NDArray[np.float64]) -> NDArray[np.float64] | None:
    """Compute the analytic normal direction at each curved or cap triangle corner.

    Parameters
    ----------
    shape
        The solid whose exterior was sampled.
    triangles
        The triangle corner coordinates, grouped by triangle in item coordinates.

    Returns
    -------
    NDArray[np.float64] | None
        Unnormalized normal directions in face row order, or None for flat lighting.

    Examples
    --------
    >>> triangle = np.array([[[1, 0, 0], [0, 1, 0], [0, 0, 1]]], dtype=np.float64)
    >>> _shape_normals(Sphere(1), triangle).tolist()
    [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]

    """
    if not isinstance(shape, (Sphere, Capsule, Cone, Cylinder, Torus)):
        return None

    offsets = triangles - np.asarray(shape.frame.point, dtype=np.float64)
    axis = np.asarray(shape.frame.zaxis, dtype=np.float64)
    z = offsets @ axis
    if isinstance(shape, Sphere):
        normals = offsets
    elif isinstance(shape, Capsule):
        half_height = 0.5 * shape.height
        normals = offsets - np.clip(z, -half_height, half_height)[..., None] * axis
    else:
        radial = offsets - z[..., None] * axis
        if isinstance(shape, Torus):
            normals = offsets - shape.radius_axis * radial / np.linalg.norm(radial, axis=2, keepdims=True)
        else:
            caps = np.ptp(z, axis=1) < 0.5 * shape.height
            if isinstance(shape, Cylinder):
                normals = radial
                normals[caps] = np.sign(z[caps, :1, None]) * axis
            else:
                # At the singular apex use the limiting normal at the middle of the sector.
                sides = radial[~caps]
                apex = z[~caps] > 0.5 * shape.height
                sides[apex] = sides.sum(axis=1)[np.nonzero(apex)[0]]
                sides /= np.linalg.norm(sides, axis=2, keepdims=True)
                normals = np.empty_like(radial)
                normals[~caps] = shape.height * sides + shape.radius * axis
                normals[caps] = -axis
    return normals.reshape(-1, 3)


def _shape_paths(shape: "Shape", nu: int, nv: int) -> list[NDArray[np.float64]]:
    """Sample the geometric edges and the distinct periodic seams.

    Parameters
    ----------
    shape
        The solid in item coordinates.
    nu
        The circumferential interval count, where applicable.
    nv
        The second parameter interval count, where applicable.

    Returns
    -------
    list[NDArray[np.float64]]
        Ordered point paths for the edge channel.

    Examples
    --------
    >>> [len(path) for path in _shape_paths(Cone(1, 2), 16, 16)]
    [17, 2]

    """
    if isinstance(shape, (Cone, Cylinder)):
        bottom = np.asarray(shape.circle.to_polyline(n=nu).points, dtype=np.float64)
        if isinstance(shape, Cone):
            return [bottom, np.array([bottom[0], list(shape.axis.end)], dtype=np.float64)]
        top = bottom + np.asarray(shape.frame.zaxis) * shape.height
        return [bottom, top, np.stack((bottom[0], top[0]))]
    if isinstance(shape, Sphere):
        seam = SphericalSurface(shape.radius, frame=shape.frame).isocurve_u(0)
        return [np.asarray(seam.to_polyline(n=nv).points, dtype=np.float64)]
    if isinstance(shape, Capsule):
        if shape.radius == 0:
            return [np.asarray([shape.start, shape.end], dtype=np.float64)]
        frame = shape.frame
        upper = SphericalSurface(shape.radius, frame=Frame(shape.end, frame.xaxis, frame.yaxis)).isocurve_u(0)
        lower = SphericalSurface(shape.radius, frame=Frame(shape.start, frame.xaxis, frame.yaxis)).isocurve_u(0)
        north = upper.to_polyline(n=nv // 2, domain=(0, 0.5)).points
        south = lower.to_polyline(n=nv // 2, domain=(0.5, 1)).points
        return [np.asarray([*north, *south], dtype=np.float64)]
    if isinstance(shape, Torus):
        surface = ToroidalSurface(shape.radius_axis, shape.radius_pipe, frame=shape.frame)
        return [
            np.asarray(surface.isocurve_u(0).to_polyline(n=nv).points, dtype=np.float64),
            np.asarray(surface.isocurve_v(0).to_polyline(n=nu).points, dtype=np.float64),
        ]
    return []
