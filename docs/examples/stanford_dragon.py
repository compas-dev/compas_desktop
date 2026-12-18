"""Display the Stanford Dragon reconstruction at its third sample resolution."""

from math import pi
from pathlib import Path

from compas.datastructures import Mesh
from compas.geometry import Rotation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

asset = Path(__file__).with_name("assets") / "stanford-dragon.ply"
dragon = Mesh.from_ply(asset)
y_to_z = Rotation.from_axis_and_angle([1, 0, 0], pi / 2)

scene = Scene("Stanford Dragon")
scene.add(dragon, name="Stanford Dragon", transformation=y_to_z, color="518B79", show_edges=False, show_vertices=False)

config = ViewerConfig(viewport=ViewportConfig(show_grid=False))
Viewer(SceneDocument(scene), config=config).show()
