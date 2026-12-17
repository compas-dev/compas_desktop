"""Append a menu that reuses commands from the standard Viewer."""

from functools import partial

from compas.geometry import Box
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene("Additional menu")
scene.add(Box(2, 1, 1), color="#487DAC")
viewer = Viewer(SceneDocument(scene))

menu = viewer.window.menuBar().addMenu("Inspection")
menu.addAction("Top View", partial(viewer.run_action, "viewer.top"))
menu.addAction("Fit Scene", partial(viewer.run_action, "viewer.fit"))
viewer.show()
