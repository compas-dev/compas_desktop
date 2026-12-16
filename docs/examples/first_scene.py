"""Open a scene containing two placements of one analytic box."""

from compas.geometry import Box
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

scene = Scene("Shared geometry")
box = Box(1, 1, 1, name="Shared box")
scene.add(box, name="Original", color="3B82B4", show_vertices=True)
scene.add(
    box,
    name="Second placement",
    color="C47C42",
    transformation=Translation.from_vector([2, 0, 0]),
)

Viewer(SceneDocument(scene)).show()
