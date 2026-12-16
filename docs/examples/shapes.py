"""Open a scene of analytic solids in the Viewer."""

from compas.geometry import Box
from compas.geometry import Capsule
from compas.geometry import Cone
from compas.geometry import Cylinder
from compas.geometry import Frame
from compas.geometry import Sphere
from compas.geometry import Torus
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene()
scene.add(
    Box(1.5, 1.1, 1.15, frame=Frame([-2.9, -1.5, 0.575])),
    name="Box",
    color="BE8856",
    edge_color="F5CC9A",
    show_vertices=True,
    vertex_color="F5CC9A",
)
scene.add(
    Cylinder(0.72, 1.4, frame=Frame([0, -1.5, 0.7])),
    name="Cylinder",
    color="459F91",
    edge_color="B7F3DF",
    u_resolution=48,
)
scene.add(
    Cone(0.8, 1.65, frame=Frame([2.9, -1.5, 0])),
    name="Cone",
    color="BF717A",
    edge_color="F7BCB9",
    u_resolution=48,
)
scene.add(
    Sphere(0.85, frame=Frame([-2.9, 1.5, 0.85])),
    name="Sphere",
    color="597FB4",
    edge_color="BDCFFF",
    u_resolution=48,
    v_resolution=32,
)
scene.add(
    Capsule(0.58, 0.9, frame=Frame([0, 1.5, 1.03])),
    name="Capsule",
    color="B29254",
    edge_color="F4DB9F",
    u_resolution=48,
    v_resolution=32,
)
scene.add(
    Torus(0.81, 0.34, frame=Frame([2.9, 1.5, 0.34])),
    name="Torus",
    color="818ED0",
    edge_color="CED9FF",
    u_resolution=48,
    v_resolution=32,
)

Viewer(SceneDocument(scene)).show()
