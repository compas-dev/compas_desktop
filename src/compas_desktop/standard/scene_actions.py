"""Scene exchange, insertion, and sidebar actions for the stock Viewer."""

from collections import Counter
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QTabWidget
from PySide6.QtWidgets import QTreeWidget

from compas.scene import Group
from compas.scene.exceptions import SceneObjectNotRegisteredError

from ..editor import InsertObjects
from ..editor import MoveObjects
from ..editor import RenameObject
from ..extensions import Action
from ..extensions import ExtensionRegistry
from .mesh_colormap_dialog import selected_mesh
from .mesh_colormap_dialog import show_mesh_colormap
from .object_settings import ObjectSettings
from .transformation_settings import TransformationSettings

if TYPE_CHECKING:
    from PySide6.QtWidgets import QDockWidget

    from ..viewer import Viewer

_EXPORT_FORMATS = {
    "COMPAS Scene JSON (*.json)": "json",
    "Universal Scene Description (*.usda *.usd)": "usda",
    "glTF (*.gltf)": "gltf",
}


def register_scene_creation_action(registry: ExtensionRegistry) -> str:
    """Register creation of an additional scene over the document's data.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    str
        The action ID for menus and shortcuts.

    Examples
    --------
    >>> register_scene_creation_action(ExtensionRegistry())
    'viewer.new_scene'

    """
    action = Action("viewer.new_scene", "New Scene…", _new_scene)
    registry.add_action(action)
    return action.id


def register_scene_actions(registry: ExtensionRegistry, *, include_insertion: bool = True) -> tuple[str, ...]:
    """Register scene operations and return their IDs in menu order.

    Parameters
    ----------
    registry
        The registry for the current Viewer.
    include_insertion
        Offer insertion of groups and document items into the active scene.

    Returns
    -------
    tuple[str, ...]
        The scene action IDs in menu order.

    Examples
    --------
    >>> register_scene_actions(ExtensionRegistry())
    ('viewer.export_scene', 'viewer.export_selected', 'viewer.add_group', 'viewer.add_object')

    """
    actions = [
        Action("viewer.export_scene", "Export…", partial(_export, selected=False)),
        Action("viewer.export_selected", "Export Selected…", partial(_export, selected=True), enabled=lambda viewer: bool(viewer.selected_object_guids)),
    ]
    if include_insertion:
        actions.extend(
            (
                Action("viewer.add_group", "Add Group…", _add_group),
                Action("viewer.add_object", "Add Object…", _add_object, enabled=lambda viewer: bool(viewer.editor.document.item_store)),
            )
        )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def register_scene_sidebar_actions(registry: ExtensionRegistry, *, allow_reparenting: bool = True) -> tuple[str, ...]:
    """Register menu access to scene tree and Object Settings commands.

    Parameters
    ----------
    registry
        The registry for a layout with the stock Scene sidebar.
    allow_reparenting
        Allow the move command to change the scene hierarchy.

    Returns
    -------
    tuple[str, ...]
        Scene sidebar action IDs in menu order.

    Examples
    --------
    >>> "viewer.move_selected_objects" in register_scene_sidebar_actions(ExtensionRegistry())
    True

    """
    actions = (
        Action("viewer.rename_object", "Rename Selected…", _rename_selected, enabled=lambda viewer: len(viewer.selected_object_guids) == 1),
        Action(
            "viewer.move_selected_objects",
            "Move Selected…",
            lambda viewer: _move_selected(viewer) if allow_reparenting else None,
            enabled=lambda viewer: allow_reparenting and bool(viewer.selected_object_guids),
        ),
        Action("viewer.expand_scene_tree", "Expand All", partial(_set_tree_expanded, True)),
        Action("viewer.collapse_scene_tree", "Collapse All", partial(_set_tree_expanded, False)),
        Action("viewer.object_settings", "Edit Object Settings…", _show_object_settings, enabled=lambda viewer: bool(viewer.selected_object_guids)),
        Action("viewer.mesh_colormap", "Color Mesh by Vertex Data…", show_mesh_colormap, enabled=lambda viewer: selected_mesh(viewer) is not None),
        Action(
            "viewer.edit_transformation_matrix",
            "Edit Transformation Matrix…",
            partial(_run_transformation_action, TransformationSettings.edit_matrix),
            enabled=lambda viewer: bool(viewer.selected_object_guids),
        ),
        Action(
            "viewer.reset_transformation",
            "Reset Transformation",
            partial(_run_transformation_action, TransformationSettings.reset),
            enabled=lambda viewer: bool(viewer.selected_object_guids),
        ),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _rename_selected(viewer: "Viewer") -> None:
    """Prompt for a new name and use the same edit as the Scene tree.

    Parameters
    ----------
    viewer
        The Viewer that owns the selected occurrence.

    Examples
    --------
    >>> viewer.run_action("viewer.rename_object")  # doctest: +SKIP

    """
    selection = viewer.selected_object_guids
    if len(selection) != 1:
        return
    guid = selection[0]
    name, accepted = QInputDialog.getText(viewer.window, "Rename Scene Object", "Name", text=viewer.scene.object(guid).name)
    if accepted and name.strip():
        viewer.editor.execute(RenameObject(guid, name.strip()))


def _move_selected(viewer: "Viewer") -> None:
    """Offer the same parent and sibling positions as dragging in the Scene tree.

    Parameters
    ----------
    viewer
        The Viewer that owns the scene and selection.

    Examples
    --------
    >>> viewer.run_action("viewer.move_selected_objects")  # doctest: +SKIP

    """
    selection = viewer.selected_object_guids
    if not selection:
        return
    selected = set(selection)
    scene = viewer.scene
    destinations: list[tuple[str, UUID | None, int | None]] = []
    for group in (scene.root, *(obj for obj in scene.objects if isinstance(obj, Group))):
        ancestors = tuple(group.ancestors)
        if selected.intersection((group.guid, *(ancestor.guid for ancestor in ancestors))):
            continue
        parents = (ancestor.name for ancestor in reversed(ancestors) if ancestor is not scene.root)
        path = " / ".join((*parents, group.name))
        parent = None if group is scene.root else group.guid
        destinations.append((f"End of {path}", parent, None))
        destinations.extend((f"Before {child.name} in {path}", parent, index) for index, child in enumerate(group.children) if child.guid not in selected)
    counts = Counter(label for label, _, _ in destinations)
    choices = {f"{label} ({index + 1})" if counts[label] > 1 else label: (parent, gap) for index, (label, parent, gap) in enumerate(destinations)}
    choice, accepted = QInputDialog.getItem(viewer.window, "Move Scene Objects", "Destination", list(choices), editable=False)
    if accepted:
        parent, gap = choices[choice]
        viewer.editor.execute(MoveObjects(selection, parent, gap))


def _show_scene_dock(viewer: "Viewer") -> "QDockWidget | None":
    """Reveal the stock Scene tab or standalone Scene panel.

    Parameters
    ----------
    viewer
        The Viewer with the mounted sidebar.

    Returns
    -------
    QDockWidget | None
        The Scene dock, when mounted.

    Examples
    --------
    >>> _show_scene_dock(viewer)  # doctest: +SKIP

    """
    dock = viewer.window.show_panel("viewer.scene")
    if dock is not None and isinstance(tabs := dock.widget(), QTabWidget):
        tabs.setCurrentIndex(0)
    return dock


def _set_tree_expanded(expanded: bool, viewer: "Viewer") -> None:
    """Change the disclosure state of all Scene tree branches.

    Parameters
    ----------
    expanded
        Whether the tree branches should be expanded.
    viewer
        The Viewer that owns the Scene sidebar.

    Examples
    --------
    >>> viewer.run_action("viewer.expand_scene_tree")  # doctest: +SKIP

    """
    dock = _show_scene_dock(viewer)
    if dock is not None and (tree := dock.findChild(QTreeWidget, "viewerSceneTree")) is not None:
        if expanded:
            tree.expandAll()
        else:
            tree.collapseAll()


def _show_object_settings(viewer: "Viewer") -> ObjectSettings | None:
    """Reveal Object Settings and focus the name field when available.

    Parameters
    ----------
    viewer
        The Viewer with the object selection and sidebar.

    Returns
    -------
    ObjectSettings | None
        The mounted inspector, if available.

    Examples
    --------
    >>> viewer.run_action("viewer.object_settings")  # doctest: +SKIP

    """
    dock = _show_scene_dock(viewer)
    settings = dock.findChild(ObjectSettings) if dock is not None else None
    if settings is not None and (name := settings.findChild(QLineEdit, "object.name")) is not None:
        name.setFocus()
        name.selectAll()
    return settings


def _run_transformation_action(action: Callable[[TransformationSettings], None], viewer: "Viewer") -> None:
    """Run the same transformation operation as the Object Settings button.

    Parameters
    ----------
    action
        The operation on the selected objects' transformation controls.
    viewer
        The Viewer with the scene selection and sidebar.

    Examples
    --------
    >>> viewer.run_action("viewer.reset_transformation")  # doctest: +SKIP

    """
    if viewer.selected_object_guids and (settings := _show_object_settings(viewer)) is not None:
        if (transformation := settings.findChild(TransformationSettings)) is not None:
            action(transformation)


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


def _new_scene(viewer: "Viewer") -> None:
    """Ask for a name and create an additional scene in the active document.

    Parameters
    ----------
    viewer
        The Viewer that supplies the shared document inventory.

    Examples
    --------
    >>> viewer.run_action("viewer.new_scene")  # doctest: +SKIP

    """
    name, accepted = QInputDialog.getText(viewer.window, "New Scene", "Name", text="Scene")
    if accepted and name.strip():
        viewer.add_scene(name)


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
