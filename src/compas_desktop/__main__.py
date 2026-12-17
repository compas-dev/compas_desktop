"""Open the prototype with a small scene."""

import argparse
from math import pi
from pathlib import Path

from compas.colors import Color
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
from compas.geometry import Translation
from compas.geometry import Vector
from compas.scene import Scene

from . import SceneDocument
from . import Viewer
from .persistence import SceneFileStore


def main() -> None:
    """Run the standard Viewer or its bare viewport.

    Examples
    --------
    ```sh
    python -m compas_desktop
    ```
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bare", action="store_true", help="Open a viewport without window contributions.")
    parser.add_argument("--brep-backend", help="Override the default receiving codec for BRep items.")
    parser.add_argument("document", nargs="?", type=Path, help="Open a .compasscene document.")
    args = parser.parse_args()
    store = SceneFileStore() if args.brep_backend is None else SceneFileStore(brep_backend=args.brep_backend)
    document = store.load(args.document) if args.document else _example_document()
    Viewer(document, store=store, document_path=args.document, extensions=() if args.bare else None).show()


def _example_document() -> SceneDocument:
    """Build the sample scene shown by the launcher.

    Returns
    -------
    SceneDocument
        The sample document with editable geometry.

    Examples
    --------
    >>> document = _example_document()
    >>> names = [obj.name for obj in document.scene.objects if obj.name.startswith("Survey")]
    >>> names[:-3]
    ['Survey point', 'Survey line', 'Survey circle', 'Survey ellipse', 'Survey arc', 'Survey parabola', 'Survey hyperbola', 'Survey polyline', 'Survey polygon']
    >>> names[-3:]
    ['Survey polygonal surface', 'Survey Bézier', 'Survey line curve']

    """
    scene = Scene()
    mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
    blocks = scene.add_group("Blocks")
    blocks.add(mesh, name="Blue block", color=Color.from_hex("#3A709C"))
    second = blocks.add(mesh, name="Clay block", color=Color.from_hex("#BB7654"))
    second.transformation = Translation.from_vector([1.4, 0.4, 0.3])
    scene.add(Point(-0.9, 0.5, 0.7), name="Survey point", color=Color.from_hex("#D94683"), point_size=12.0)
    scene.add(Line([-0.9, -0.55, 0.7], [0.8, -0.55, 0.7]), name="Survey line", color=Color.from_hex("#8F541B"), stroke_width=1.0)
    circle = Circle(0.55)
    circle.center = [0.1, 1.6, 0.55]
    scene.add(circle, name="Survey circle", color=Color.from_hex("#008C82"), stroke_width=3.0)
    ellipse = Ellipse(0.85, 0.4, frame=Frame([2.05, 1.7, 0.35], [2, 1, 0], [-1, 2, 0]))
    scene.add(ellipse, name="Survey ellipse", color=Color.from_hex("#3C6BAA"), stroke_width=3.0)
    scene.add(
        Arc(0.6, pi / 5, 7 * pi / 5, frame=Frame([-1.9, 0.75, 0.3])),
        name="Survey arc",
        color=Color.from_hex("#9C426C"),
        stroke_width=3.0,
        show_endpoints=True,
        endpoint_size=9,
    )
    parabola = Parabola(0.5, frame=Frame([-1.45, 1.7, 0.25]))
    scene.add(parabola, name="Survey parabola", color=Color.from_hex("#AF7631"), stroke_width=3, show_endpoints=True, endpoint_size=8)
    hyperbola = Hyperbola(0.5, 0.33, frame=Frame([0.5, -1.65, 0.25]))
    scene.add(hyperbola, name="Survey hyperbola", color=Color.from_hex("#8357AC"), stroke_width=3)
    scene.add(
        Polyline([[-2.0, -0.7, 0.3], [-1.5, -1.2, 0.3], [-0.7, -0.95, 0.3], [-0.15, -1.25, 0.3]]),
        name="Survey polyline",
        color=Color.from_hex("#C27528"),
        stroke_width=3.0,
    )
    scene.add(
        Polygon([[2.1, -0.45, 0.2], [3.2, -0.45, 0.2], [3.2, 0.1, 0.2], [2.7, 0.1, 0.2], [2.7, 0.7, 0.2], [2.1, 0.7, 0.2]]),
        name="Survey polygon",
        color=Color.from_hex("#97A7DC"),
        boundary_color=Color.from_hex("#475986"),
        boundary_width=2.0,
    )
    surface = PolygonalSurface(
        [[0.2, 2.35, 0], [0.9, 2.35, 0.3], [1.6, 2.35, 0], [0.2, 3.15, 0], [0.9, 3.15, 0.3], [1.6, 3.15, 0]],
        [[0, 1, 4, 3], [1, 2, 5, 4]],
    )
    scene.add(surface, name="Survey polygonal surface", color=Color.from_hex("#719D71"), show_edges=True, edge_width=2)
    curves = scene.add_group("Parametric curves")
    bezier = Bezier([[-2.6, 2.65, 0.2], [-2.3, 3.65, 0.6], [-1.7, 2.2, 0.25], [-0.7, 3.15, 0.5]])
    curves.add(bezier, name="Survey Bézier", color=Color.from_hex("#4BADAB"), resolution=32, stroke_width=3, show_endpoints=True, endpoint_size=8)
    line_curve = LineCurve([2.15, 2.45, 0.2], [3.25, 2.95, 0.55])
    curves.add(line_curve, name="Survey line curve", color=Color.from_hex("#BB70A4"), resolution=1, stroke_width=2, show_endpoints=True)
    surfaces = scene.add_group("Parametric surfaces")
    patch = PlanarSurface(1.2, 0.8, frame=Frame([-3.1, 3.75, 0.35]))
    surfaces.add(patch, name="Planar patch", color=Color.from_hex("#586CB1"), boundary_color=Color.from_hex("#B5C7FF"), boundary_width=2, u_resolution=3, v_resolution=2)
    cylinder = CylindricalSurface(0.48, frame=Frame([4.15, 1.75, 0.1]))
    surfaces.add(
        cylinder,
        name="Cylinder surface",
        color=Color.from_hex("#368E84"),
        boundary_color=Color.from_hex("#93DBCE"),
        isocurve_color=Color.from_hex("#70BDB2"),
        u_resolution=48,
        v_resolution=3,
    )
    references = scene.add_group("Reference geometry")
    frame = Frame([-2.35, -1.7, 0.15], [2, 1, 0], [-1, 2, 0])
    references.add(frame, name="Reference frame", axis_length=0.65, axis_width=3, show_origin=True, origin_size=7)
    plane = Plane([2.5, -1.45, 0.15], [0.2, 0.35, 1])
    references.add(
        plane,
        name="Reference plane",
        base_size=1,
        boundary_color=Color.from_hex("#80ACC7"),
        normal_color=Color.from_hex("#80ACC7"),
        color=Color.from_hex("#506D86"),
        boundary_width=2,
        normal_width=2,
        show_normal=True,
    )
    references.add(
        Vector(0.7, 0.3, 0.35),
        name="Reference vector",
        anchor=Point(-0.8, 2.5, 0.15),
        color=Color.from_hex("#E7A94C"),
        stroke_width=3,
        show_anchor=True,
        anchor_size=7,
    )
    return SceneDocument(scene)


if __name__ == "__main__":
    main()
