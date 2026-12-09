"""Compare a volumetric grid and its middle slice in the Viewer."""

from compas.colors import Color
from compas.datastructures import VolMesh
from compas.geometry import Translation
from compas.scene import Scene
from compas_viewer_prototype import RenderMode
from compas_viewer_prototype import SceneDocument
from compas_viewer_prototype import Viewer
from compas_viewer_prototype import ViewerConfig
from compas_viewer_prototype import ViewportConfig

grid = VolMesh.from_meshgrid(3, 2, 2, 3, 2, 2)
middle_cells = [cell for cell in grid.cells() if 1 < grid.cell_centroid(cell).x < 2]
middle_edges = [edge for cell in middle_cells for edge in grid.cell_edges(cell)]

scene = Scene("Volumetric grid and slice")
scene.add(grid, name="Full grid", color="4D9DAD", edge_color=Color.from_hex("#A3D9DD"), edge_width=2)
scene.add(
    grid,
    name="Middle slice",
    transformation=Translation.from_vector([3.5, 0, 0]),
    cell_keys=middle_cells,
    edge_keys=middle_edges,
    color="DF935F",
    edge_color=Color.from_hex("#F7CB93"),
    edge_width=2,
)

if __name__ == "__main__":
    config = ViewerConfig(viewport=ViewportConfig(initial_render_mode=RenderMode.GHOSTED, show_grid=False))
    Viewer(SceneDocument(scene), config=config).show()
