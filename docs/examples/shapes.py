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
    edgecolor="F5CC9A",
    show_vertices=True,
    vertexcolor="F5CC9A",
)
scene.add(
    Cylinder(0.72, 1.4, frame=Frame([0, -1.5, 0.7])),
    name="Cylinder",
    color="459F91",
    edgecolor="B7F3DF",
    uresolution=48,
)
scene.add(
    Cone(0.8, 1.65, frame=Frame([2.9, -1.5, 0])),
    name="Cone",
    color="BF717A",
    edgecolor="F7BCB9",
    uresolution=48,
)
scene.add(
    Sphere(0.85, frame=Frame([-2.9, 1.5, 0.85])),
    name="Sphere",
    color="597FB4",
    edgecolor="BDCFFF",
    uresolution=48,
    vresolution=32,
)
scene.add(
    Capsule(0.58, 0.9, frame=Frame([0, 1.5, 1.03])),
    name="Capsule",
    color="B29254",
    edgecolor="F4DB9F",
    uresolution=48,
    vresolution=32,
)
scene.add(
    Torus(0.81, 0.34, frame=Frame([2.9, 1.5, 0.34])),
    name="Torus",
    color="818ED0",
    edgecolor="CED9FF",
    uresolution=48,
    vresolution=32,
)

Viewer(SceneDocument(scene)).show()
