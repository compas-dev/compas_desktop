"""Open a Viewer with an elevation action and a live selection panel."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from compas.geometry import Box
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import View
from compas_desktop import Viewer
from compas_desktop.assets import icon_resource
from compas_desktop.extensions import Action
from compas_desktop.extensions import ExtensionRegistry
from compas_desktop.extensions import Menu
from compas_desktop.extensions import Panel
from compas_desktop.extensions import WindowLayout
from compas_desktop.standard import register_view_actions
from compas_desktop.standard import scene_panel


# --8<-- [start:elevation]
def show_elevation(viewer: Viewer) -> None:
    """Switch to the front view and fit the visible scene.

    Parameters
    ----------
    viewer
        The Viewer that invoked the action.

    Examples
    --------
    With the inspection Viewer open, run the action from the View menu or Python.

    >>> viewer.run_action("inspection.elevation")  # doctest: +SKIP

    """
    viewer.set_view(View.FRONT)
    viewer.fit_scene()


# --8<-- [end:elevation]


# --8<-- [start:selection]
def selection_summary(viewer: Viewer) -> QLabel:
    """Build a label that follows selection and document edits.

    Parameters
    ----------
    viewer
        The Viewer whose active scene and selection the label reads.

    Returns
    -------
    QLabel
        The widget for the Selection Summary dock.

    Examples
    --------
    With a Viewer open, create the widget for the sidebar.

    >>> label = selection_summary(viewer)  # doctest: +SKIP

    """
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    label.setMinimumWidth(168)
    label.setMargin(12)

    def update() -> None:
        """Display the names of the currently selected objects.

        Examples
        --------
        Selecting an object in the Viewer calls this function.

        >>> update()  # doctest: +SKIP

        """
        names = [viewer.scene.object(guid).name for guid in viewer.selected_object_guids]
        label.setText("\n".join(names) if names else "Select an object in the scene.")

    viewer.selection_changed.connect(update)
    viewer.scene_refreshed.connect(update)
    update()
    return label


# --8<-- [end:selection]


# --8<-- [start:layout]
class InspectionUI:
    """Register and place the inspection Viewer's controls.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> InspectionUI().register(registry)
    >>> registry.resolve_layout().toolbar
    ('inspection.elevation', 'viewer.fit')

    """

    def register(self, registry: ExtensionRegistry) -> None:
        """Add the inspection actions, panels, and layout to one Viewer.

        Parameters
        ----------
        registry
            The registry supplied by the Viewer at startup.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> InspectionUI().register(registry)
        >>> registry.resolve_layout().left_panel
        'inspection.selection'

        """
        register_view_actions(registry)
        # --8<-- [start:action]
        registry.add_action(
            Action(
                "inspection.elevation",
                "Elevation",
                show_elevation,
                icon=icon_resource("front"),
                enabled=lambda viewer: bool(viewer.scene.objects),
                shortcut="Shift+E",
            )
        )
        # --8<-- [end:action]
        registry.add_panel(Panel("inspection.selection", "Selection Summary", selection_summary))
        registry.add_panel(scene_panel())
        registry.set_layout(
            WindowLayout(
                title="Inspection Viewer",
                menus=(Menu("View", ("inspection.elevation", None, "viewer.fit")),),
                toolbar=("inspection.elevation", "viewer.fit"),
                left_panel="inspection.selection",
                right_panel="viewer.scene",
            )
        )


# --8<-- [end:layout]


scene = Scene("Inspection")
scene.add(Box(2.4, 1.2, 0.65), name="Base", color="#5787AB")
scene.add(
    Box(1.2, 1.0, 1.2),
    name="Upright",
    color="#C66F49",
    transformation=Translation.from_vector([0.4, 0, 0.925]),
)
Viewer(SceneDocument(scene), extensions=(InspectionUI(),)).show()
