"""Open a scene containing two placements of one analytic box."""

from compas.geometry import Box
from compas.geometry import Translation
from compas.scene import Scene
from compas_viewer_prototype import SceneDocument
from compas_viewer_prototype import Viewer


def build_viewer() -> Viewer:
    """Create the Viewer for the first scene tutorial.

    Returns
    -------
    Viewer
        A Viewer with two placements of the same box data.

    Examples
    --------
    In a Qt desktop session, create and show the Viewer.

    >>> viewer = build_viewer()  # doctest: +SKIP
    >>> viewer.show()  # doctest: +SKIP

    """
    scene = Scene("Shared geometry")
    box = Box(1, 1, 1, name="Shared box")
    scene.add(box, name="Original", color="3B82B4", show_vertices=True)
    scene.add(box, name="Second placement", color="C47C42", transformation=Translation.from_vector([2, 0, 0]))
    return Viewer(SceneDocument(scene))


if __name__ == "__main__":
    build_viewer().show()
