"""Open a scene with text, an arrow, and two distance dimensions."""

from PySide6.QtWidgets import QTabWidget

from compas.colors import Color
from compas.geometry import Box
from compas.geometry import Point
from compas.geometry import Vector
from compas.scene import ArrowAnnotation
from compas.scene import ComponentAnchor
from compas.scene import DimensionStyle
from compas.scene import DistanceDimension
from compas.scene import DistanceDimensionLayout
from compas.scene import PointAnchor
from compas.scene import Scene
from compas.scene import TextAnnotation
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig
from compas_desktop.interaction import View


def build_viewer() -> Viewer:
    """Create a Desktop preview with the Annotations tab open.

    Returns
    -------
    Viewer
        A viewer for the annotated assembly.

    Examples
    --------
    Run the example from a desktop Python session.

    >>> viewer = build_viewer()  # doctest: +SKIP
    >>> viewer.show()  # doctest: +SKIP

    """
    scene = Scene(name="Assembly annotations")
    scene.add(Box(4, 2, 0.5), name="Panel", color=Color.from_hex("#718BA4"))
    start = scene.add(Point(-2, -1, 0.25), name="Left corner")
    end = scene.add(Point(2, -1, 0.25), name="Right corner")
    title = scene.add_annotation(
        TextAnnotation("Panel A", (-1.8, 0.8, 0.25), height=18),
        name="Panel label",
        label_background=Color(0.10, 0.13, 0.18, 0.9),
        label_background_padding=5,
    )
    direction = scene.add_annotation(ArrowAnnotation((0.6, 0.3, 0.25), (1.8, 0.3, 0.25)), name="Assembly direction")
    width = scene.add_annotation(
        DistanceDimension(ComponentAnchor(start.guid, "point"), ComponentAnchor(end.guid, "point"), unit="m"),
        name="Associative width",
        style=DimensionStyle(color=Color.from_hex("#73E2BE"), label_offset=-11),
        layout=DistanceDimensionLayout(0.45, Vector(0, 0, -1)),
    )
    height = scene.add_annotation(
        DistanceDimension(PointAnchor((-2, -1, 0.25)), PointAnchor((-2, 1, 0.25)), unit="m"),
        name="Fixed height",
        style=DimensionStyle(color=Color.from_hex("#F7BE74"), label_offset=28),
        layout=DistanceDimensionLayout(0.3, Vector(0, 0, 1)),
    )
    add_group = getattr(scene, "add_annotation_group", None)
    if add_group is not None:
        add_group("Panel notes", (title.guid, direction.guid))
        add_group("Dimensions", (width.guid, height.guid))
    config = ViewerConfig(appearance="dark", viewport=ViewportConfig(initial_view=View.TOP, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    tabs = viewer.window.findChild(QTabWidget, "viewerSidebarTabs")
    if tabs is not None:
        tabs.setCurrentIndex(2)
    return viewer


if __name__ == "__main__":
    build_viewer().show()
