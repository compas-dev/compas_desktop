"""Open a Viewer window with a single box."""

from compas.geometry import Box
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene("Hello World")
scene.add(Box(1, 1, 1))
Viewer(SceneDocument(scene)).show()
