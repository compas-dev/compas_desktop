"""Color a mesh by a numeric vertex attribute and show its color scale."""

from math import cos
from math import pi
from math import sin

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QImage
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QVBoxLayout

from compas.colors import ColorMap
from compas.datastructures import Mesh
from compas.scene import Scene
from compas_desktop import RenderMode
from compas_desktop import SceneDocument
from compas_desktop import View
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

minimum, maximum = 20.0, 80.0
palette = ColorMap.from_mpl("viridis")
mesh = Mesh.from_meshgrid(dx=10, nx=32, dy=6, ny=20)
for key in mesh.vertices():
    x, y, _ = mesh.vertex_coordinates(key)
    fraction = 0.5 + 0.5 * sin(pi * x / 10) * cos(pi * y / 6)
    mesh.vertex_attribute(key, "temperature", minimum + fraction * (maximum - minimum))

scene = Scene("Temperature")
occurrence = scene.add(mesh, name="Temperature field", show_edges=False, show_vertices=False)
config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
viewer = Viewer(SceneDocument(scene), config=config, extensions=())
viewer.color_mesh_vertices(occurrence.guid, "temperature", colormap=palette, value_range=(minimum, maximum))

viewport = viewer.window.centralWidget()
assert viewport is not None
overlay = QHBoxLayout(viewport)
overlay.setContentsMargins(12, 12, 12, 12)

legend = QFrame(viewport)
legend.setFrameShape(QFrame.Shape.StyledPanel)
legend.setAutoFillBackground(True)
legend.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
label_layout = QVBoxLayout(legend)
label_layout.addWidget(QLabel("Temperature (°C)"))

image = QImage(192, 12, QImage.Format.Format_RGB32)
for column in range(image.width()):
    color = QColor.fromRgbF(*palette(column / (image.width() - 1)).rgb)
    for row in range(image.height()):
        image.setPixelColor(column, row, color)
ramp = QLabel()
ramp.setPixmap(QPixmap.fromImage(image))
label_layout.addWidget(ramp)

bounds = QHBoxLayout()
bounds.addWidget(QLabel(f"{minimum:g}"))
bounds.addStretch()
bounds.addWidget(QLabel(f"{maximum:g}"))
label_layout.addLayout(bounds)
overlay.addWidget(legend, alignment=Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
viewer.show()
