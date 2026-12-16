"""Open a capped cylinder and a trimmed face using Open CASCADE."""

from math import sqrt

from compas_occ import brep  # pyright: ignore[reportMissingImports]

from compas.geometry import Brep
from compas.geometry import Circle
from compas.geometry import Cylinder
from compas.geometry import Frame
from compas.geometry import Plane
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop.persistence import SceneFileStore

diagonal = sqrt(0.5)
frame = Frame([0, 0, 0], [diagonal, 0, diagonal], [0, 1, 0])
solid = Brep.from_cylinder(Cylinder(1.25, 3.6, frame=frame))
solid.units = "mm"
outer = brep.OCCBrepLoop.from_edges(
    [brep.OCCBrepEdge.from_circle(Circle(1.75))],
)
inner = brep.OCCBrepLoop.from_edges(
    [brep.OCCBrepEdge.from_circle(Circle(0.65))],
)
face = brep.OCCBrepFace.from_plane(
    Plane.worldXY(),
    boundary=outer,
    holes=[inner],
)
trimmed = Brep(face.native_face, units="mm")

scene = Scene("Boundary representations")
scene.add(
    solid,
    name="Capped cylinder",
    transformation=Translation.from_vector([-3, 0, 0]),
    color="D78C5F",
    edge_color="F2BA98",
    edge_width=2,
)
scene.add(
    trimmed,
    name="Trimmed face with a hole",
    transformation=Translation.from_vector([3, 0, 0]),
    color="419E93",
    edge_color="9ADFD6",
    edge_width=3,
    vertex_color="FFCC80",
    vertex_size=9,
)

Viewer(
    SceneDocument(scene),
    store=SceneFileStore(brep_backend="occ"),
).show()
