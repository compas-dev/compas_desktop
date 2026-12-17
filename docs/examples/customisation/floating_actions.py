"""Place camera action buttons over a bare viewport."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QPushButton

from compas.geometry import Box
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import View
from compas_desktop import Viewer

scene = Scene("Floating actions")
scene.add(Box(2, 1, 1), color="#487DAC")
viewer = Viewer(SceneDocument(scene), extensions=())

viewport = viewer.window.centralWidget()
assert viewport is not None
overlay = QHBoxLayout(viewport)
overlay.setContentsMargins(12, 12, 12, 12)
overlay.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)

top = QPushButton("Top View", viewport)
top.clicked.connect(lambda: viewer.set_view(View.TOP))
fit = QPushButton("Fit Scene", viewport)
fit.clicked.connect(viewer.fit_scene)
for button in (top, fit):
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    overlay.addWidget(button)

viewer.show()
