"""Open a scene in a bare viewport."""

from compas.geometry import Box
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene("Bare viewport")
scene.add(Box(2, 1, 1), color="#487DAC")
Viewer(SceneDocument(scene), extensions=()).show()
