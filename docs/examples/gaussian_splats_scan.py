"""Open the bundled CC0 cat-figurine splat from SharedTestModels."""

from pathlib import Path

from compas.geometry import GaussianSplats
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

path = Path(__file__).with_name("assets") / "cat-figurine.spz"
splats = GaussianSplats.from_spz(path)

scene = Scene("Cat figurine scan")
scene.add(splats, name="Cat figurine")
viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(show_grid=False)))
viewer.show()
