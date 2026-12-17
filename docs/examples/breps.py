"""Open a capped cylinder and a trimmed planar face with a circular hole."""

from math import sqrt

from compas.geometry import Brep
from compas.geometry import Cylinder
from compas.geometry import Frame
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

diagonal = sqrt(0.5)
frame = Frame([0, 0, 0], [diagonal, 0, diagonal], [0, 1, 0])
solid = Brep.from_cylinder(Cylinder(1.25, 3.6, frame=frame))
solid.units = "mm"

# Bore a hole through a cylinder and keep its top cap at z = 0.
outer = Brep.from_cylinder(Cylinder(1.75, 2, frame=Frame([0, 0, -1])))
bore = Brep.from_cylinder(Cylinder(0.65, 4, frame=Frame([0, 0, -1])))
ring = Brep.from_boolean_difference(outer, bore)
cap = max((face for face in ring.faces if face.is_plane), key=lambda face: face.to_plane().point.z)
trimmed = Brep.from_native(cap.native_face)
trimmed.units = "mm"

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

Viewer(SceneDocument(scene)).show()
