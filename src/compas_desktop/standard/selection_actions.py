"""Match and edit scene occurrences through the shared Viewer selection."""

from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QInputDialog

from compas.scene import Group

from ..assets import icon_resource
from ..editor import DeleteObjects
from ..editor import SetObjectAttribute
from ..extensions import Action
from ..extensions import ExtensionRegistry
from .dialogs import color_swatch
from .dialogs import dialog_buttons

if TYPE_CHECKING:
    from ..viewer import Viewer


def register_selection_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register selection queries and inversion.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    tuple[str, ...]
        The menu action IDs for selection queries and inversion.

    Examples
    --------
    >>> from compas_desktop.extensions import Menu
    >>> registry = ExtensionRegistry()
    >>> select_menu = Menu("Select", register_selection_actions(registry))
    >>> next(select_menu.action_ids())
    'viewer.select_by_name'

    """
    actions = (
        Action("viewer.select_by_name", "Select by Name…", _by_name, icon_resource("text")),
        Action("viewer.select_by_color", "Select by Color…", _by_color, icon_resource("palette")),
        Action("viewer.select_by_type", "Select by Type…", _by_type, icon_resource("type")),
        Action("viewer.invert_selection", "Invert Selection", _invert, icon_resource("invert")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def register_object_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register reversible edits of selected objects and scene visibility.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    tuple[str, ...]
        The IDs for Delete Selected and the visibility commands.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> delete_action, *visibility_actions = register_object_actions(registry)
    >>> delete_action
    'viewer.delete_selected'

    """
    actions = (
        Action("viewer.delete_selected", "Delete Selected", _delete, icon_resource("delete")),
        Action("viewer.show_selected", "Show Selected", partial(_set_selected_visibility, True), icon_resource("show"), enabled=lambda viewer: bool(viewer.selected_object_guids)),
        Action("viewer.hide_selected", "Hide Selected", partial(_set_selected_visibility, False), icon_resource("hide")),
        Action("viewer.show_all", "Show All", _show_all, icon_resource("show")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _by_name(viewer: "Viewer") -> None:
    """Select occurrences by a user-entered name substring.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.select_by_name")  # doctest: +SKIP

    """
    query, accepted = QInputDialog.getText(viewer.window, "Select by Name", "Name contains")
    query = query.strip().casefold()
    if accepted and query:
        viewer.select_objects(obj.guid for obj in viewer.scene.objects if query in obj.name.casefold())


def _by_color(viewer: "Viewer") -> None:
    """Select occurrences with the user-chosen base color.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.select_by_color")  # doctest: +SKIP

    """
    color_by_object = {obj.guid: obj.color.hex for obj in viewer.scene.objects if not isinstance(obj, Group) and obj.color is not None}
    colors = sorted(set(color_by_object.values()))
    if not colors:
        return

    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Select by Color")
    form = QFormLayout(dialog)
    combo = QComboBox()
    for color in colors:
        combo.addItem(color_swatch(QColor(color)), color)
    form.addRow("Base color", combo)
    form.addRow(dialog_buttons(dialog))
    if dialog.exec() == QDialog.DialogCode.Accepted:
        chosen = combo.currentText()
        viewer.select_objects(guid for guid, value in color_by_object.items() if value == chosen)


def _by_type(viewer: "Viewer") -> None:
    """Select occurrences of the chosen exact scene-object type.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.select_by_type")  # doctest: +SKIP

    """
    objects = viewer.scene.objects
    types = dict.fromkeys(type(obj) for obj in objects)
    choices = {cls.__name__ if sum(other.__name__ == cls.__name__ for other in types) == 1 else f"{cls.__module__}.{cls.__qualname__}": cls for cls in types}
    if choices:
        label, accepted = QInputDialog.getItem(viewer.window, "Select by Type", "Scene object type", sorted(choices), 0, False)
        if accepted:
            viewer.select_objects(obj.guid for obj in objects if type(obj) is choices[label])


def _invert(viewer: "Viewer") -> None:
    """Replace the selection with its complement.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.invert_selection")  # doctest: +SKIP

    """
    selected = set(viewer.selected_object_guids)
    viewer.select_objects(obj.guid for obj in viewer.scene.objects if obj.guid not in selected)


def _delete(viewer: "Viewer") -> None:
    """Remove selected branches with a reversible editor command.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.delete_selected")  # doctest: +SKIP

    """
    viewer.editor.execute(DeleteObjects(viewer.selected_object_guids), label="Delete Selected")


def _set_selected_visibility(show: bool, viewer: "Viewer") -> None:
    """Set visibility for the selected occurrences in one undoable edit.

    Parameters
    ----------
    show
        The new visibility value.
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.hide_selected")  # doctest: +SKIP

    """
    viewer.editor.execute(SetObjectAttribute("show", dict.fromkeys(viewer.selected_object_guids, show)), label="Show Selected" if show else "Hide Selected")


def _show_all(viewer: "Viewer") -> None:
    """Restore visibility for all occurrences and end viewport isolation.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.show_all")  # doctest: +SKIP

    """
    viewer.editor.execute(SetObjectAttribute("show", {obj.guid: True for obj in viewer.scene.objects}), label="Show All")
    viewer.end_isolation()
