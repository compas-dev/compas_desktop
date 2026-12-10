"""Scene exchange and insertion actions for the default Viewer extension."""

from collections import Counter
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QMessageBox

from compas.scene import Group
from compas.scene.exceptions import SceneObjectNotRegisteredError

from ..editor import InsertObjects
from ..extensions import Action
from ..extensions import ExtensionRegistry

if TYPE_CHECKING:
    from ..viewer import Viewer

_EXPORT_FORMATS = {
    "COMPAS Scene JSON (*.json)": "json",
    "Universal Scene Description (*.usda *.usd)": "usda",
    "glTF (*.gltf)": "gltf",
}


def register_scene_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register scene operations and return their IDs in menu order.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    tuple[str, ...]
        The scene action IDs in menu order.

    Examples
    --------
    >>> register_scene_actions(ExtensionRegistry())
    ('viewer.export_scene', 'viewer.export_selected', 'viewer.add_group', 'viewer.add_object')

    """
    actions = (
        Action("viewer.export_scene", "Export…", partial(_export, selected=False)),
        Action("viewer.export_selected", "Export Selected…", partial(_export, selected=True), enabled=lambda viewer: bool(viewer.selected_object_guids)),
        Action("viewer.add_group", "Add Group…", _add_group),
        Action("viewer.add_object", "Add Object…", _add_object, enabled=lambda viewer: bool(viewer.editor.document.item_store)),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _export(viewer: "Viewer", *, selected: bool) -> None:
    """Choose an exchange format and export the scene or selection.

    Parameters
    ----------
    viewer
        The Viewer whose scene will be written.
    selected
        Whether to export only the selected branches.

    Examples
    --------
    >>> viewer.run_action("viewer.export_selected")  # doctest: +SKIP

    """
    dialog = QFileDialog(viewer.window, "Export Selected" if selected else "Export Scene")
    dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialog.setNameFilters(list(_EXPORT_FORMATS))
    dialog.setDefaultSuffix("json")
    dialog.filterSelected.connect(lambda name_filter: dialog.setDefaultSuffix(_EXPORT_FORMATS.get(name_filter, "json")))
    if not dialog.exec():
        return
    path = Path(dialog.selectedFiles()[0])
    if not path.suffix:
        path = path.with_suffix("." + dialog.defaultSuffix())
    try:
        viewer.export_scene(path, selected=selected)
    except (OSError, TypeError, ValueError, LookupError) as error:
        QMessageBox.critical(viewer.window, "Could not export scene", str(error))


def _add_group(viewer: "Viewer") -> None:
    """Prompt for a group name and insert it into the selected group or root.

    Parameters
    ----------
    viewer
        The Viewer that owns the working scene.

    Examples
    --------
    >>> viewer.run_action("viewer.add_group")  # doctest: +SKIP

    """
    name, accepted = QInputDialog.getText(viewer.window, "Add Group", "Name", text="Group")
    name = name.strip()
    if accepted and name:
        group = Group(name=name)
        viewer.editor.execute(InsertObjects((group,), _selected_group(viewer)), label="Add group")
        viewer.select_object(group.guid)


def _add_object(viewer: "Viewer") -> None:
    """Place a selected document item under the active group or scene root.

    Parameters
    ----------
    viewer
        The Viewer that owns the working scene and data inventory.

    Examples
    --------
    >>> viewer.run_action("viewer.add_object")  # doctest: +SKIP

    """
    items = [item for item in viewer.editor.document.item_store.values() if viewer.can_place_data(item)]
    if not items:
        QMessageBox.information(viewer.window, "Add Object", "The document has no data items with a Viewer renderer.")
        return
    labels = [f"{item.name} ({type(item).__name__})" for item in items]
    counts = Counter(labels)
    choices = {f"{label} — {item.guid}" if counts[label] > 1 else label: item for label, item in zip(labels, items, strict=True)}
    selected = set(viewer.selected_item_guids)
    current = next((index for index, item in enumerate(items) if item.guid in selected), 0)
    parent = _selected_group(viewer)
    choice, accepted = QInputDialog.getItem(viewer.window, "Add Object", "Data item", list(choices), current=current, editable=False)
    if not accepted:
        return
    try:
        viewer.add_items((choices[choice],), parent=parent)
    except (TypeError, ValueError, LookupError, SceneObjectNotRegisteredError) as error:
        QMessageBox.critical(viewer.window, "Could not add scene object", str(error))


def _selected_group(viewer: "Viewer") -> UUID | None:
    """Choose the destination for new items from the current group selection.

    Parameters
    ----------
    viewer
        The Viewer whose selection determines the destination group.

    Returns
    -------
    UUID | None
        The GUID of the sole selected group, or None for scene level.

    Examples
    --------
    >>> viewer.select_object(group.guid)  # doctest: +SKIP
    >>> _selected_group(viewer) == group.guid  # doctest: +SKIP
    True

    """
    selection = viewer.selected_object_guids
    return selection[0] if len(selection) == 1 and isinstance(viewer.scene.object(selection[0]), Group) else None
