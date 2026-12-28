"""Measure bound geometry in scene coordinates."""

from typing import TYPE_CHECKING

import numpy as np

from compas.datastructures import Mesh
from compas.datastructures import VolMesh
from compas.geometry import Box
from compas.geometry import Brep
from compas.geometry import Circle
from compas.geometry import ConicalSurface
from compas.geometry import CylindricalSurface
from compas.geometry import Ellipse
from compas.geometry import PlanarRegion
from compas.geometry import PlanarSurface
from compas.geometry import Polygon
from compas.geometry import PolygonalSurface
from compas.geometry import Polyhedron
from compas.geometry import Shape
from compas.geometry import SphericalSurface
from compas.geometry import Surface
from compas.geometry import ToroidalSurface
from compas.geometry import Transformation
from compas.geometry import area_polygon

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from compas.data import Data
    from compas.geometry import Frame
    from compas.geometry import Tessellation
    from compas.scene import SceneObject


def object_area(occurrence: "SceneObject") -> tuple[float, bool]:
    """Measure the bound object's surface or planar area in scene coordinates.

    Parameters
    ----------
    occurrence
        The scene object to measure independently of its displayed components.

    Returns
    -------
    tuple[float, bool]
        The area in squared scene units and whether it was estimated by sampling.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> occurrence = Scene().add(Box(2, 3, 4))
    >>> object_area(occurrence)
    (52.0, False)

    """
    return geometry_area(occurrence.item, occurrence.worldtransformation)


def geometry_area(item: "Data | None", transformation: Transformation) -> tuple[float, bool]:
    """Measure a geometry surface or planar area after an affine transformation.

    Parameters
    ----------
    item
        The source geometry in its own coordinates.
    transformation
        The mapping from the source coordinates to the measurement coordinates.

    Returns
    -------
    tuple[float, bool]
        The transformed area and whether it was estimated by sampling.

    Examples
    --------
    >>> geometry_area(Box(2, 3, 4), Transformation())
    (52.0, False)

    """
    linear = _linear_transform(transformation)
    if isinstance(item, (Circle, Ellipse)):
        return item.area * _plane_area_scale(item.frame, linear), False
    if isinstance(item, PlanarSurface):
        umin, umax = item.domain_u
        vmin, vmax = item.domain_v
        return abs((umax - umin) * (vmax - vmin)) * item.xsize * item.ysize * _plane_area_scale(item.frame, linear), False
    gram = linear.T @ linear
    area_scale = float(np.trace(gram) / 3)
    similarity = area_scale == 0 or np.allclose(gram / area_scale, np.eye(3), rtol=1e-12, atol=1e-12)
    if isinstance(item, PlanarRegion):
        return (item.area * area_scale if similarity else _triangle_area(item.triangulated(), linear)), False
    if isinstance(item, Polyhedron):
        item = item.boundary
    if isinstance(item, VolMesh):
        boundary = item.halffaces_on_boundaries()
        if similarity:
            return sum(item.face_area(face) for face in boundary) * area_scale, False
        polygons = ([item.vertex_coordinates(key) for key in item.halfface_vertices(face)] for face in boundary)
        return sum(area_polygon((np.asarray(points) @ linear.T).tolist()) for points in polygons), False
    if isinstance(item, (Mesh, Polygon, PolygonalSurface)):
        if similarity:
            return item.area * area_scale, False
        matrix = np.eye(4)
        matrix[:3, :3] = linear
        return item.transformed(Transformation.from_matrix(matrix.tolist())).area, False
    if isinstance(item, Brep):
        if similarity:
            return item.area * area_scale, False
        return _triangle_area(item.to_tessellation(), linear), True
    if similarity and isinstance(item, (Shape, ConicalSurface, CylindricalSurface, SphericalSurface, ToroidalSurface)):
        return item.area * area_scale, False
    if isinstance(item, (Shape, Surface)):
        return _triangle_area(item.to_tessellation(), linear), not isinstance(item, Box)
    raise ValueError("Area is available for objects with a surface or a supported planar boundary.")


def object_volume(occurrence: "SceneObject") -> float:
    """Measure the enclosed volume using the bound solid's scene placement.

    Parameters
    ----------
    occurrence
        The scene object to measure independently of its displayed components.

    Returns
    -------
    float
        The enclosed volume in cubed scene units.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> occurrence = Scene().add(Box(2, 3, 4))
    >>> object_volume(occurrence)
    24.0

    """
    return geometry_volume(occurrence.item, occurrence.worldtransformation)


def geometry_volume(item: "Data | None", transformation: Transformation) -> float:
    """Measure a solid's volume after an affine transformation.

    Parameters
    ----------
    item
        The source geometry in its own coordinates.
    transformation
        The mapping from the source coordinates to the measurement coordinates.

    Returns
    -------
    float
        The transformed enclosed volume.

    Examples
    --------
    >>> geometry_volume(Box(2, 3, 4), Transformation())
    24.0

    """
    if isinstance(item, (Polyhedron, Shape, SphericalSurface, ToroidalSurface)):
        volume = float(item.volume)
    elif isinstance(item, Brep):
        solids = [item] if item.is_solid else item.solids
        if not solids:
            raise ValueError("Volume requires geometry that encloses a solid.")
        volume = sum(abs(solid.volume) for solid in solids)
    elif isinstance(item, Mesh):
        volume = _mesh_volume(item)
    elif isinstance(item, PolygonalSurface) and item.is_closed and item.is_manifold and item.is_orientable:
        volume = _mesh_volume(item.to_mesh())
    elif isinstance(item, VolMesh) and item.number_of_cells():
        volume = sum(_mesh_volume(item.cell_to_mesh(cell)) for cell in item.cells())
    else:
        raise ValueError("Volume requires geometry that encloses a solid.")
    return volume * abs(float(np.linalg.det(_linear_transform(transformation))))


def _mesh_volume(mesh: Mesh) -> float:
    """Measure a closed manifold mesh using the Core volume operation.

    Unify face winding for connected meshes. Disconnected meshes retain their
    existing face winding.

    Parameters
    ----------
    mesh
        The mesh in item coordinates.

    Returns
    -------
    float
        The enclosed volume.

    Examples
    --------
    >>> _mesh_volume(Box(2, 3, 4).to_polygonal_surface().to_mesh())
    24.0

    >>> from compas.geometry import Frame
    >>> first = Box(2, 3, 4).to_polygonal_surface().to_mesh()
    >>> second = Box(2, 3, 4, frame=Frame([5, 0, 0], [1, 0, 0], [0, 1, 0])).to_polygonal_surface().to_mesh()
    >>> first.join(second)
    >>> _mesh_volume(first)
    48.0

    """
    if mesh.is_closed() and mesh.is_manifold():
        volume = mesh.compute_volume(unify_cycles=mesh.is_connected())
        if volume is not None:
            return float(volume)
    raise ValueError("Volume requires a closed, manifold mesh.")


def _linear_transform(transformation: Transformation) -> "NDArray[np.float64]":
    """Extract the linear part of the affine transformation to scene coordinates.

    Parameters
    ----------
    transformation
        The affine transformation applied to the measured geometry.

    Returns
    -------
    NDArray[np.float64]
        The scale, rotation, and shear matrix.

    Examples
    --------
    >>> _linear_transform(Transformation()).tolist()
    [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]

    """
    matrix = np.asarray(transformation.matrix, dtype=np.float64)
    if not np.isfinite(matrix).all() or not np.array_equal(matrix[3], [0, 0, 0, 1]):
        raise ValueError("Measurement requires a finite, affine scene transformation.")
    return matrix[:3, :3]


def _plane_area_scale(frame: "Frame", linear: "NDArray[np.float64]") -> float:
    """Find the change in area of a unit parallelogram in the item's plane.

    Parameters
    ----------
    frame
        The frame of the measured planar geometry.
    linear
        The linear transformation into scene coordinates.

    Returns
    -------
    float
        The area of the transformed unit parallelogram.

    Examples
    --------
    >>> from compas.geometry import Frame
    >>> _plane_area_scale(Frame.worldXY(), np.diag([2.0, 3.0, 4.0]))
    6.0

    """
    xaxis = linear @ np.asarray(list(frame.xaxis))
    yaxis = linear @ np.asarray(list(frame.yaxis))
    return float(np.linalg.norm(np.cross(xaxis, yaxis)))


def _triangle_area(tessellation: "Tessellation", linear: "NDArray[np.float64]") -> float:
    """Sum the areas of transformed triangles.

    Parameters
    ----------
    tessellation
        The triangulation of the measured geometry.
    linear
        The linear transformation into scene coordinates.

    Returns
    -------
    float
        The sum of the transformed triangle areas.

    Examples
    --------
    >>> _triangle_area(Box(2, 3, 4).to_tessellation(), np.eye(3))
    52.0

    """
    vertices = np.asarray(tessellation.vertices, dtype=np.float64).reshape(-1, 3) @ linear.T
    indices = np.asarray(tessellation.triangles, dtype=np.intp).reshape(-1, 3)
    start, end, other = vertices[indices].transpose(1, 0, 2)
    return float(np.linalg.norm(np.cross(end - start, other - start), axis=1).sum() / 2)
