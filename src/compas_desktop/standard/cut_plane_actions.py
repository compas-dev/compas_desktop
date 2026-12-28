"""Register controls for a viewport section or clip."""

from collections.abc import Callable
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QTabWidget
from PySide6.QtWidgets import QVBoxLayout

from compas.geometry import Plane

from ..config import CutMode
from ..config import CuttingPlane
from ..extensions import Action
from ..extensions import ExtensionRegistry
from ..extensions import Menu
from .cut_plane_panel import CutPlanePanel
from .cut_plane_settings import CutPlaneSettings
from .dialogs import dialog_buttons

if TYPE_CHECKING:
    from ..viewer import Viewer


CUTTING_PLANES_MENU = Menu(
    "Cutting Planes",
    (
        "viewer.edit_cut_plane",
        None,
        "viewer.add_section_plane",
        "viewer.add_clip_plane",
        None,
        "viewer.cut_plane_settings",
        "viewer.reverse_cut_plane",
        "viewer.apply_cut_plane",
        "viewer.remove_cut_plane",
        "viewer.show_cut_plane",
        "viewer.hide_cut_plane",
        "viewer.clear_cut_plane",
        None,
        "viewer.export_cut_plane",
    ),
)
"""The standard menu for layouts with the Cutting Planes tab."""


def register_cut_plane_actions(registry: ExtensionRegistry, *, include_panel_actions: bool = False) -> tuple[str, ...]:
    """Register cutting plane operations for a layout with or without the tab.

    Parameters
    ----------
    registry
        The registry for the current Viewer.
    include_panel_actions
        Include commands that act on the selected row and settings draft.

    Returns
    -------
    tuple[str, ...]
        The cutting plane action IDs in menu order.

    Examples
    --------
    >>> register_cut_plane_actions(ExtensionRegistry())
    ('viewer.edit_cut_plane', 'viewer.clear_cut_plane')

    """
    edit = Action("viewer.edit_cut_plane", "Show Cutting Planes" if include_panel_actions else "Cutting Planes…", _edit_cut_plane)
    clear = Action("viewer.clear_cut_plane", "Hide All Cutting Planes", _hide_cutting_planes, enabled=lambda viewer: viewer.cut_mode is not None)
    actions = [edit]
    if include_panel_actions:
        actions.extend(
            (
                Action("viewer.add_section_plane", "Add Section", partial(_run_panel_action, lambda panel: panel.add_plane(CutMode.SECTION), reveal=True)),
                Action("viewer.add_clip_plane", "Add Clip", partial(_run_panel_action, lambda panel: panel.add_plane(CutMode.CLIP), reveal=True)),
                Action("viewer.cut_plane_settings", "Edit Settings…", partial(_run_panel_action, CutPlanePanel.focus_settings, reveal=True), enabled=_has_selection),
                Action("viewer.reverse_cut_plane", "Reverse Normal", partial(_run_panel_action, CutPlanePanel.reverse_normal, reveal=True), enabled=_has_selection),
                Action(
                    "viewer.apply_cut_plane",
                    "Apply Settings",
                    partial(_run_panel_action, CutPlanePanel.apply_settings),
                    enabled=lambda viewer: (panel := _plane_panel(viewer)) is not None and panel.can_apply,
                ),
                Action("viewer.remove_cut_plane", "Remove Selected Plane", partial(_run_panel_action, CutPlanePanel.remove_selected), enabled=_has_selection),
                Action("viewer.show_cut_plane", "Show Selected Plane", partial(_set_visibility, True), enabled=partial(_can_set_visibility, True)),
                Action("viewer.hide_cut_plane", "Hide Selected Plane", partial(_set_visibility, False), enabled=partial(_can_set_visibility, False)),
                Action("viewer.export_cut_plane", "Export Selected Plane…", _export_selected, enabled=_has_selection),
            )
        )
    actions.append(clear)
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _plane_panel(viewer: "Viewer", *, reveal: bool = False) -> CutPlanePanel | None:
    """Find the mounted cutting plane tab and optionally bring it into view.

    Parameters
    ----------
    viewer
        The Viewer whose layout may contain the standard tab.
    reveal
        Whether to show the dock and select the tab.

    Returns
    -------
    CutPlanePanel | None
        The mounted panel, if available.

    Examples
    --------
    >>> _plane_panel(viewer, reveal=True)  # doctest: +SKIP

    """
    dock = viewer.window.panel_dock("viewer.scene")
    tabs = dock.findChild(QTabWidget, "viewerSidebarTabs") if dock is not None else None
    if dock is None or tabs is None:
        return None
    panel = tabs.findChild(CutPlanePanel)
    if reveal and panel is not None:
        viewer.window.show_panel("viewer.scene")
        tabs.setCurrentWidget(panel)
    return panel


def _run_panel_action(action: Callable[[CutPlanePanel], None], viewer: "Viewer", *, reveal: bool = False) -> None:
    """Use the same plane operation as the sidebar controls.

    Parameters
    ----------
    action
        The operation on the mounted panel.
    viewer
        The Viewer that owns the panel.
    reveal
        Whether to display the panel before running the operation.

    Examples
    --------
    >>> viewer.run_action("viewer.apply_cut_plane")  # doctest: +SKIP

    """
    if (panel := _plane_panel(viewer, reveal=reveal)) is not None:
        action(panel)


def _has_selection(viewer: "Viewer") -> bool:
    """Check whether there is a plane to edit or remove.

    Parameters
    ----------
    viewer
        The Viewer that owns the plane list.

    Returns
    -------
    bool
        Whether a cutting plane row is selected.

    Examples
    --------
    >>> _has_selection(viewer)  # doctest: +SKIP
    True

    """
    return (panel := _plane_panel(viewer)) is not None and panel.selected_plane is not None


def _can_set_visibility(enabled: bool, viewer: "Viewer") -> bool:
    """Check whether the requested visibility differs from the selected plane's state.

    Parameters
    ----------
    enabled
        The target visibility.
    viewer
        The Viewer that owns the plane list.

    Returns
    -------
    bool
        Whether a selected plane can be shown or hidden by this command.

    Examples
    --------
    >>> _can_set_visibility(False, viewer)  # doctest: +SKIP
    True

    """
    panel = _plane_panel(viewer)
    return panel is not None and (plane := panel.selected_plane) is not None and plane.enabled != enabled


def _set_visibility(enabled: bool, viewer: "Viewer") -> None:
    """Set the visibility of the selected cutting plane from the menu.

    Parameters
    ----------
    enabled
        The target visibility.
    viewer
        The Viewer that owns the plane list.

    Examples
    --------
    >>> viewer.run_action("viewer.hide_cut_plane")  # doctest: +SKIP

    """
    if (panel := _plane_panel(viewer)) is not None and (plane := panel.selected_plane) is not None:
        panel.set_visibility(plane.guid, enabled)


def _edit_cut_plane(viewer: "Viewer") -> None:
    """Reveal the sidebar, or open the plane dialog in layouts without the tab.

    Parameters
    ----------
    viewer
        The Viewer that owns the viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.edit_cut_plane")  # doctest: +SKIP

    """
    if _plane_panel(viewer, reveal=True) is not None:
        return

    entries = viewer.cutting_planes
    current = next((entry for entry in entries if entry.enabled), None)
    initial = current or CuttingPlane(Plane((0, 0, 0), (1, 0, 0)), CutMode.CLIP, "Clip")
    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Cutting Plane")
    layout = QVBoxLayout(dialog)
    fields = CutPlaneSettings()
    layout.addWidget(fields)
    buttons = dialog_buttons(dialog)
    layout.addWidget(buttons)
    accept = buttons.button(buttons.StandardButton.Ok)

    def update_acceptance() -> None:
        """Enable OK when the settings specify a valid plane.

        Examples
        --------
        >>> fields.load(initial)  # doctest: +SKIP

        """
        accept.setEnabled(fields.value is not None)

    fields.edited.connect(update_acceptance)
    fields.load(initial)
    if dialog.exec() == QDialog.DialogCode.Accepted and (value := fields.value) is not None:
        updated = (*entries, value) if current is None else tuple(value if entry.guid == value.guid else entry for entry in entries)
        viewer.set_cutting_planes(updated)


def _hide_cutting_planes(viewer: "Viewer") -> None:
    """Disable all cutting planes while keeping their settings in the sidebar.

    Parameters
    ----------
    viewer
        The Viewer that owns the viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.clear_cut_plane")  # doctest: +SKIP

    """
    viewer.set_cutting_planes(replace(entry, enabled=False) for entry in viewer.cutting_planes)


def _export_selected(viewer: "Viewer") -> None:
    """Choose a destination and export the selected section or clip.

    Parameters
    ----------
    viewer
        The Viewer that owns the cutting plane tab and scene.

    Examples
    --------
    >>> viewer.run_action("viewer.export_cut_plane")  # doctest: +SKIP

    """
    panel = _plane_panel(viewer)
    if panel is None or (entry := panel.selected_plane) is None:
        return
    perspective = False
    if entry.mode is CutMode.CLIP:
        projection, accepted = QInputDialog.getItem(viewer.window, "Export Clip", "Projection", ["Orthographic", "Perspective"], editable=False)
        if not accepted:
            return
        perspective = projection == "Perspective"
        suffix, file_filter = ".png", "PNG image (*.png)"
    else:
        suffix, file_filter = ".svg", "SVG line drawing (*.svg)"

    name = Path(entry.name).name.removesuffix(suffix) or entry.mode.value
    filename, _ = QFileDialog.getSaveFileName(viewer.window, f"Export {entry.mode.value}", f"{name}{suffix}", file_filter)
    if filename:
        try:
            viewer.export_cutting_plane(entry.guid, Path(filename), perspective=perspective)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            QMessageBox.critical(viewer.window, f"Could not export {entry.mode.value.lower()}", str(error))
