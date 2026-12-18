"""Display the full Stanford Bunny reconstruction from a bundled PLY mesh."""

from math import pi
from pathlib import Path

from compas.datastructures import Mesh
from compas.geometry import Rotation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

asset = Path(__file__).with_name("assets") / "stanford-bunny.ply"
bunny = Mesh.from_ply(asset)
y_to_z = Rotation.from_axis_and_angle([1, 0, 0], pi / 2)

scene = Scene("Stanford Bunny")
scene.add(bunny, name="Stanford Bunny", transformation=y_to_z, color="BF896E", show_edges=False, show_vertices=False)

config = ViewerConfig(viewport=ViewportConfig(show_grid=False))
Viewer(SceneDocument(scene), config=config).show()
