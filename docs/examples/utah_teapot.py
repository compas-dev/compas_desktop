"""Display the triangulated Utah Teapot with its mesh edges visible."""

from math import pi
from pathlib import Path

from compas.datastructures import Mesh
from compas.geometry import Rotation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

asset = Path(__file__).with_name("assets") / "utah-teapot.obj"
teapot = Mesh.from_obj(asset, precision=6)
y_to_z = Rotation.from_axis_and_angle([1, 0, 0], pi / 2)

scene = Scene("Utah Teapot")
scene.add(teapot, name="Utah Teapot", transformation=y_to_z, color="79A7BF", show_edges=True, edge_color="3A637B", show_vertices=False)

config = ViewerConfig(viewport=ViewportConfig(show_grid=False))
Viewer(SceneDocument(scene), config=config).show()
