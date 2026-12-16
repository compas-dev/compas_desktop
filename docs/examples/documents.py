"""Save and reopen a working scene document."""

from pathlib import Path
from tempfile import mkdtemp

from compas.geometry import Box
from compas.geometry import Point
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene("Survey document")
scene.add(Box(2, 1, 1), name="Survey block")
spare = Point(2, 1, 0, name="Spare point")
document = SceneDocument(scene, item_store={spare.guid: spare})
viewer = Viewer(document)

folder = Path(mkdtemp(prefix="compas-document-"))
archive = folder / "survey.compasscene"
viewer.save_document(archive)
viewer.new_document()
viewer.open_document(archive)
print(f"Opened {archive}")
viewer.show()
