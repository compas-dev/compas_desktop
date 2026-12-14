"""Choose the shared type icon used in the Scene and Data tabs."""

from typing import TYPE_CHECKING

from compas.datastructures import Graph
from compas.datastructures import Mesh
from compas.datastructures import VolMesh
from compas.geometry import Arc
from compas.geometry import Brep
from compas.geometry import Circle
from compas.geometry import Curve
from compas.geometry import Ellipse
from compas.geometry import Frame
from compas.geometry import Hyperbola
from compas.geometry import Line
from compas.geometry import LineCurve
from compas.geometry import Parabola
from compas.geometry import PlanarRegion
from compas.geometry import Plane
from compas.geometry import Point
from compas.geometry import Pointcloud
from compas.geometry import Polygon
from compas.geometry import PolygonalSurface
from compas.geometry import Polyhedron
from compas.geometry import Polyline
from compas.geometry import Shape
from compas.geometry import Surface
from compas.geometry import Vector

if TYPE_CHECKING:
    from compas.data import Data


_GEOMETRY_ICONS = {
    Mesh: "type",
    Graph: "geometry_graph",
    VolMesh: "geometry_volmesh",
    Point: "geometry_point",
    Pointcloud: "geometry_pointcloud",
    Line: "geometry_line",
    LineCurve: "geometry_line",
    Arc: "geometry_arc",
    Circle: "geometry_circle",
    Ellipse: "geometry_ellipse",
    Hyperbola: "geometry_hyperbola",
    Parabola: "geometry_parabola",
    Frame: "geometry_frame",
    Plane: "geometry_plane",
    Vector: "geometry_vector",
    Polygon: "geometry_polygon",
    PlanarRegion: "geometry_planar_region",
    Polyhedron: "geometry_polyhedron",
    PolygonalSurface: "geometry_polygonal_surface",
    Polyline: "geometry_polyline",
    Curve: "geometry_curve",
    Surface: "geometry_surface",
    Shape: "geometry_shape",
    Brep: "geometry_brep",
}


def item_icon_name(item: "Data | None") -> str:
    """Choose the icon resource for a COMPAS data item.

    Parameters
    ----------
    item
        The data item whose type is represented.

    Returns
    -------
    str
        The icon resource name, with a generic icon for other data types.

    Examples
    --------
    >>> item_icon_name(Point(1, 2, 3))
    'geometry_point'

    """
    return next((name for kind, name in _GEOMETRY_ICONS.items() if isinstance(item, kind)), "geometry_generic")
