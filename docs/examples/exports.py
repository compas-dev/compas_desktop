"""Export a full scene, selected geometry, and document data."""

from pathlib import Path
from tempfile import mkdtemp

from compas.geometry import Box
from compas.geometry import Point
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene("Export survey")
box = Box(1, 1, 1, name="Shared box")
left = scene.add(box, name="Left box")
scene.add(
    box,
    name="Right box",
    transformation=Translation.from_vector([2, 0, 0]),
)
spare = Point(1, 1, 0, name="Spare point")
viewer = Viewer(SceneDocument(scene, item_store={spare.guid: spare}))

folder = Path(mkdtemp(prefix="compas-exports-"))
viewer.export_scene(folder / "survey.json")
viewer.select_object(left.guid)
viewer.export_scene(folder / "left-box.gltf", selected=True)
viewer.export_data(folder / "items.json")
print(f"Exported files to {folder}")
viewer.show()
