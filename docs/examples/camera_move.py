"""Open a scene with two saved perspective views for a camera move."""

from compas.geometry import Box
from compas.geometry import Frame
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene("Camera move")
scene.add(Box(1.4, 1.4, 3.0, frame=Frame([0, 0, 1.5])), name="Tower", color="5C92C9")
scene.add(Box(2.4, 0.9, 0.8, frame=Frame([1.5, 1.2, 0.4])), name="Wing", color="C47C42")
scene.add(Box(0.9, 0.9, 1.2, frame=Frame([-1.4, 1.5, 0.6])), name="Pavilion", color="5E9A83")

viewer = Viewer(SceneDocument(scene))
viewer.window.setWindowTitle("COMPAS Desktop | Camera Move")
target = (0.3, 0.5, 1.2)
viewer.set_camera_position((6, -7, 4), target)
viewer.save_view("Start")
viewer.set_camera_position((8, 5, 5), target)
viewer.save_view("End")
viewer.restore_view("Start")
viewer.show()
