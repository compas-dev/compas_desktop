"""Place shared geometry and add a spare item to the data inventory."""

from compas.geometry import Box
from compas.geometry import Point
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene("Shared and unplaced data")
box = Box(1, 1, 1, name="Shared box")
scene.add(box, name="Left box")
scene.add(
    box,
    name="Right box",
    transformation=Translation.from_vector([2, 0, 0]),
)

viewer = Viewer(SceneDocument(scene))
spare = Point(1, 1, 0, name="Spare point")
viewer.add_data([spare])
viewer.select_items([box.guid])
viewer.show()
