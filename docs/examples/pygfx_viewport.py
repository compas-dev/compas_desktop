"""Try the PyGfx viewport with the stock Viewer layout."""

from compas.geometry import Box
from compas.geometry import Circle
from compas.geometry import Frame
from compas.geometry import Point
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

scene = Scene()
scene.add(Box(1.6, 1.4, 1.2, frame=Frame([0, 0, 0.6])), name="Box", color="5C92C9", show_edges=True)
scene.add(Circle(0.85, frame=Frame([2, 0, 0])), name="Circle", color="B05C47", linewidth=3)
scene.add(Point(2, 0, 0), name="Survey point", color="B05C47", pointsize=10)

config = ViewerConfig(viewport=ViewportConfig(backend="pygfx"))
viewer = Viewer(SceneDocument(scene), config=config)
viewer.window.setWindowTitle("COMPAS Desktop | PyGfx Trial")
viewer.show()
