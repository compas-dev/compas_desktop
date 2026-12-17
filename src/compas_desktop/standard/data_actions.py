"""Stock actions for creating and exchanging document data."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QMessageBox

from compas.data import DecoderError
from compas.geometry import BrepError
from compas.plugins import PluginNotInstalledError
from compas.scene.exceptions import SceneObjectNotRegisteredError

from ..extensions import Action
from ..extensions import ExtensionRegistry
from ..extensions import Menu
from .geometry_dialog import GEOMETRY_MENUS
from .geometry_dialog import GeometryDialog

if TYPE_CHECKING:
    from ..viewer import Viewer
    from .geometry_dialog import GeometryForm


_DATA_FILTER = "COMPAS Data JSON (*.json)"
_IMPORT_FILTER = f"{_DATA_FILTER};;Gaussian Splats (*.ply *.spz)"


def register_data_actions(registry: ExtensionRegistry) -> Menu:
    """Register data exchange and creation actions and return their menu.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    Menu
        The Data menu with geometry creation grouped by type.

    Examples
    --------
    >>> menu = register_data_actions(ExtensionRegistry())
    >>> menu.title
    'Data'
    >>> "viewer.add_point" in tuple(menu.action_ids())
    True

    """
    actions = (
        Action("viewer.export_data", "Export…", partial(_export_data, selected=False)),
        Action("viewer.export_selected_data", "Export Selected…", partial(_export_data, selected=True), enabled=lambda viewer: bool(viewer.selected_item_guids)),
        Action("viewer.import_data", "Import…", _import_data),
        Action("viewer.add_selected_data_to_scene", "Add to Scene", add_selected_data_to_scene, enabled=lambda viewer: bool(viewer.selected_item_guids)),
    )
    for action in actions:
        registry.add_action(action)
    submenus = []
    for title, forms in GEOMETRY_MENUS:
        ids = []
        for form in forms:
            action_id = f"viewer.add_{form.key}"
            registry.add_action(Action(action_id, f"{form.title}…", partial(_add_geometry, geometry=form)))
            ids.append(action_id)
        submenus.append(Menu(title, tuple(ids)))
    return Menu("Data", (*(action.id for action in actions), None, *submenus))


def add_selected_data_to_scene(viewer: "Viewer") -> None:
    """Place selected inventory items at scene level with their existing bindings.

    Parameters
    ----------
    viewer
        The Viewer that owns the inventory and scene.

    Examples
    --------
    >>> viewer.select_items([item.guid])  # doctest: +SKIP
    >>> viewer.run_action("viewer.add_selected_data_to_scene")  # doctest: +SKIP

    """
    store = viewer.editor.document.item_store
    try:
        viewer.add_items(store[guid] for guid in viewer.selected_item_guids)
    except (LookupError, TypeError, ValueError, SceneObjectNotRegisteredError) as error:
        QMessageBox.critical(viewer.window, "Could not add scene objects", str(error))


def _export_data(viewer: "Viewer", *, selected: bool) -> None:
    """Choose a file and export all or selected document items to COMPAS JSON.

    Parameters
    ----------
    viewer
        The Viewer whose document supplies the data.
    selected
        Whether to limit export to the current data selection.

    Examples
    --------
    >>> viewer.run_action("viewer.export_selected_data")  # doctest: +SKIP

    """
    title = "Export Selected Data" if selected else "Export Data"
    filename, _ = QFileDialog.getSaveFileName(viewer.window, title, filter=_DATA_FILTER)
    if filename:
        try:
            viewer.export_data(Path(filename), selected=selected)
        except (OSError, TypeError, ValueError, LookupError, NotImplementedError, BrepError, PluginNotInstalledError) as error:
            QMessageBox.critical(viewer.window, "Could not export data", str(error))


def _import_data(viewer: "Viewer") -> None:
    """Import COMPAS JSON data or splats into the document inventory.

    Parameters
    ----------
    viewer
        The Viewer whose document receives the data.

    Examples
    --------
    >>> viewer.run_action("viewer.import_data")  # doctest: +SKIP

    """
    filename, _ = QFileDialog.getOpenFileName(viewer.window, "Import Data", filter=_IMPORT_FILTER)
    if not filename:
        return
    try:
        viewer.import_data(Path(filename))
    except (ImportError, OSError, TypeError, ValueError, LookupError, DecoderError, NotImplementedError, BrepError, PluginNotInstalledError) as error:
        QMessageBox.critical(viewer.window, "Could not import data", str(error))


def _add_geometry(viewer: "Viewer", *, geometry: "GeometryForm") -> None:
    """Prompt for geometry parameters and add the accepted item to the document.

    Parameters
    ----------
    viewer
        The Viewer whose document receives the new geometry.
    geometry
        The constructor and form fields for the requested geometry.

    Examples
    --------
    >>> viewer.run_action("viewer.add_point")  # doctest: +SKIP

    """
    dialog = GeometryDialog(viewer.window, geometry)
    try:
        if dialog.exec() and dialog.item is not None:
            viewer.add_data((dialog.item,))
    finally:
        dialog.deleteLater()
