"""Display Core geometry with the stock Viewer layout."""

from math import pi

from compas.geometry import Arc
from compas.geometry import Bezier
from compas.geometry import Box
from compas.geometry import Circle
from compas.geometry import CylindricalSurface
from compas.geometry import Ellipse
from compas.geometry import Frame
from compas.geometry import Hyperbola
from compas.geometry import Line
from compas.geometry import LineCurve
from compas.geometry import Parabola
from compas.geometry import PlanarSurface
from compas.geometry import Plane
from compas.geometry import Point
from compas.geometry import Polygon
from compas.geometry import PolygonalSurface
from compas.geometry import Polyline
from compas.geometry import Vector
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene()

scene.add(
    Box(1, 1, 1).to_polygonal_surface().to_mesh(),
    color="ff0000",
    show_vertices=True,
)

scene.add(Point(3, 0, 0), point_size=10)

scene.add(
    Line([-1, -1, 0], [2, -1, 0]),
    name="Survey line",
    stroke_width=1,
)

scene.add(Circle(2.0, frame=Frame([2, 1, 0])))

ellipse = Ellipse(
    0.85,
    0.4,
    frame=Frame([-0.9, 1.75, 0.15], [2, 1, 0], [-1, 2, 0]),
)
scene.add(
    ellipse,
    name="Survey ellipse",
    color="3C6BAA",
    stroke_width=3,
)

scene.add(
    Arc(0.65, pi / 6, 4 * pi / 3, frame=Frame([-1.9, -1.5, 0])),
    name="Survey arc",
    color="9C426C",
    stroke_width=3,
    show_endpoints=True,
    endpoint_size=9,
)

parabola = Parabola(0.45, frame=Frame([-3.3, -2.4, 0]))
scene.add(
    parabola,
    name="Survey parabola",
    color="AF7631",
    stroke_width=3,
    show_endpoints=True,
    endpoint_size=8,
)

hyperbola = Hyperbola(
    0.5,
    0.35,
    branch=-1,
    frame=Frame([2.25, -1.75, 0]),
)
scene.add(
    hyperbola,
    name="Survey hyperbola",
    color="8357AC",
    stroke_width=3,
    start_parameter=-1.4,
    end_parameter=1.4,
)

scene.add(
    Polyline([[-3.5, -1, 0], [-3, 0, 0], [-2, -0.5, 0]]),
    name="Survey polyline",
    color="D18A34",
    stroke_width=3,
)

scene.add(
    Polygon(
        [
            [-3.5, 1, 0],
            [-1.5, 1, 0],
            [-1.5, 1.7, 0],
            [-2.5, 1.7, 0],
            [-2.5, 2.6, 0],
            [-3.5, 2.6, 0],
        ],
    ),
    name="Survey polygon",
    color="97A7DC",
    boundary_color="475986",
    boundary_width=2,
)

surface = PolygonalSurface(
    [
        [-0.6, 2.55, 0],
        [0.1, 2.55, 0.3],
        [0.8, 2.55, 0],
        [-0.6, 3.35, 0],
        [0.1, 3.35, 0.3],
        [0.8, 3.35, 0],
    ],
    [[0, 1, 4, 3], [1, 2, 5, 4]],
)
scene.add(
    surface,
    name="Survey polygonal surface",
    color="719D71",
    show_edges=True,
    edge_width=2,
)

curves = scene.add_group("Parametric curves")
bezier = Bezier(
    [
        [-2.6, 2.65, 0.2],
        [-2.3, 3.65, 0.6],
        [-1.7, 2.2, 0.25],
        [-0.7, 3.15, 0.5],
    ],
)
curves.add(
    bezier,
    name="Survey Bézier",
    color="4BADAB",
    resolution=32,
    stroke_width=3,
    show_endpoints=True,
    endpoint_size=8,
)
line_curve = LineCurve([2.15, 2.45, 0.2], [3.25, 2.95, 0.55])
curves.add(
    line_curve,
    name="Survey line curve",
    color="BB70A4",
    resolution=1,
    stroke_width=2,
    show_endpoints=True,
)

surfaces = scene.add_group("Parametric surfaces")
patch = PlanarSurface(1.2, 0.8, frame=Frame([-3.1, 3.75, 0.35]))
surfaces.add(
    patch,
    name="Planar patch",
    color="586CB1",
    boundary_color="B5C7FF",
    boundary_width=2,
    u_resolution=3,
    v_resolution=2,
)
cylinder = CylindricalSurface(0.48, frame=Frame([4.15, 1.75, 0.1]))
surfaces.add(
    cylinder,
    name="Cylinder surface",
    color="368E84",
    boundary_color="93DBCE",
    isocurve_color="70BDB2",
    u_resolution=48,
    v_resolution=3,
)

references = scene.add_group("Reference geometry")
references.add(
    Frame([-2, -2.4, 0]),
    name="Reference frame",
    axis_length=0.8,
    axis_width=3,
    show_origin=True,
    origin_size=7,
)
references.add(
    Plane([0, -2.55, 0], [0, 0.25, 1]),
    name="Reference plane",
    base_size=1.1,
    boundary_color="80ACC7",
    normal_color="80ACC7",
    color="506D86",
    boundary_width=2,
    normal_width=2,
    show_normal=True,
)
references.add(
    Vector(0.9, 0.3, 0.45),
    name="Reference vector",
    anchor=Point(3.4, -1.55, 0),
    color="E7A94C",
    stroke_width=3,
    show_anchor=True,
    anchor_size=7,
)

Viewer(SceneDocument(scene)).show()
