"""Capture a camera orbit and the viewport overlays as a five-second MP4."""

from math import cos
from math import sin
from math import tau
from pathlib import Path

from compas.geometry import Box
from compas.scene import Scene
from compas_desktop import RenderMode
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

scene = Scene("Capture animation")
mesh = Box(2, 1, 1.4).to_polygonal_surface().to_mesh()
occurrence = scene.add(mesh, name="Box", show_vertices=False)
config = ViewerConfig(viewport=ViewportConfig(initial_render_mode=RenderMode.FLAT, show_grid=False))
viewer = Viewer(SceneDocument(scene), config=config)
viewer.color_mesh_vertices(occurrence.guid, "z", colormap="viridis", show_legend=True)
frame_count = 120
fps = 24


@viewer.on(interval=42, frames=frame_count, capture=Path("captured-orbit.mp4"), fps=fps)
def update_frame(frame: int) -> None:
    """Move the Viewer camera around the scene center.

    Parameters
    ----------
    frame
        The zero-based frame number in the orbit.

    Examples
    --------
    Move to the first camera position in the Viewer.

    >>> update_frame(0)  # doctest: +SKIP

    """
    angle = tau * frame / frame_count
    viewer.set_camera_position((4 * cos(angle), 4 * sin(angle), 2.4), (0, 0, 0))


update_frame(0)
viewer.show()
