"""Expose annotation operations through the standard menu and sidebar."""

from collections import Counter
from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDockWidget
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QTabWidget
from PySide6.QtWidgets import QTreeWidget
from PySide6.QtWidgets import QWidget

from compas import scene as core_scene

from ..editor.annotation_commands import DeleteAnnotations
from ..editor.annotation_commands import SetAnnotationGroups
from ..editor.annotation_commands import SetAnnotationPresentation
from ..editor.annotation_commands import SetAnnotationVisibility
from ..extensions import Action
from ..extensions import ExtensionRegistry
from ..extensions import Menu
from .annotation_creation import add_annotation

if TYPE_CHECKING:
    from uuid import UUID

    from ..editor.annotation_commands import AnnotationGroup
    from ..viewer import Viewer


def register_annotation_actions(registry: ExtensionRegistry) -> Menu:
    """Register the annotation commands and place them in a menu.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    Menu
        The annotation menu and its commands.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> register_annotation_actions(registry).title
    'Annotations'

    """
    actions = (
        Action("annotations.open", "Show Annotations", _show_tab),
        Action("annotations.add_text", "Add Text…", partial(add_annotation, "text")),
        Action("annotations.add_arrow", "Add Arrow…", partial(add_annotation, "arrow")),
        Action("annotations.add_fixed", "Add Fixed Distance Dimension", lambda viewer: viewer.add_fixed_distance_dimension()),
        Action(
            "annotations.add_associative",
            "Add Associative Distance Dimension",
            lambda viewer: viewer.add_associative_distance_dimension(),
            enabled=lambda viewer: viewer.can_add_associative_distance_dimension,
        ),
        Action("annotations.settings", "Edit Settings…", partial(_show_tab, edit=True), enabled=lambda viewer: len(viewer.selected_annotation_guids) == 1),
        Action("annotations.rename", "Rename…", _rename_selected, enabled=lambda viewer: len(viewer.selected_annotation_guids) == 1),
        Action(
            "annotations.select_all",
            "Select All",
            lambda viewer: viewer.select_annotations(entry.guid for entry in viewer.scene.annotations),
            enabled=lambda viewer: bool(viewer.scene.annotations),
        ),
        Action("annotations.clear_selection", "Clear Selection", lambda viewer: viewer.select_annotations(()), enabled=lambda viewer: bool(viewer.selected_annotation_guids)),
        Action("annotations.delete", "Delete Selected Annotations", _delete_selected, enabled=lambda viewer: bool(_selected_entries(viewer))),
        Action("annotations.show", "Show Selected", partial(_set_visibility, True), enabled=lambda viewer: bool(viewer.selected_annotation_guids)),
        Action("annotations.hide", "Hide Selected", partial(_set_visibility, False), enabled=lambda viewer: bool(viewer.selected_annotation_guids)),
        Action(
            "annotations.group",
            "Group Selected…",
            group_selected_annotations,
            enabled=lambda viewer: hasattr(viewer.scene, "annotation_groups") and bool(_selected_entries(viewer)),
        ),
        Action("annotations.move_to_group", "Move to Group…", _choose_group, enabled=lambda viewer: bool(_groups(viewer) and _selected_entries(viewer))),
        Action("annotations.remove_from_group", "Remove from Group", partial(move_selected_annotations, target=None), enabled=_has_grouped_selection),
        Action(
            "annotations.ungroup", "Ungroup", ungroup_selected_annotations, enabled=lambda viewer: any(group.guid in viewer.selected_annotation_guids for group in _groups(viewer))
        ),
        Action("annotations.expand_groups", "Expand All Groups", partial(_set_groups_expanded, True), enabled=lambda viewer: bool(_groups(viewer))),
        Action("annotations.collapse_groups", "Collapse All Groups", partial(_set_groups_expanded, False), enabled=lambda viewer: bool(_groups(viewer))),
    )
    for action in actions:
        registry.add_action(action)
    return Menu(
        "Annotations",
        (
            "annotations.open",
            "annotations.add_text",
            "annotations.add_arrow",
            "annotations.add_fixed",
            "annotations.add_associative",
            None,
            "annotations.settings",
            "annotations.rename",
            "annotations.show",
            "annotations.hide",
            "annotations.delete",
            None,
            "annotations.select_all",
            "annotations.clear_selection",
            Menu(
                "Groups",
                (
                    "annotations.group",
                    "annotations.move_to_group",
                    "annotations.remove_from_group",
                    "annotations.ungroup",
                    None,
                    "annotations.expand_groups",
                    "annotations.collapse_groups",
                ),
            ),
        ),
    )


def _show_tab(viewer: "Viewer", *, edit: bool = False) -> QWidget | None:
    """Reveal the dock and annotation tab, and optionally focus the inspector.

    Parameters
    ----------
    viewer
        The Viewer with the standard sidebar.
    edit
        Whether to move keyboard focus to the selected annotation's name field.

    Returns
    -------
    QWidget | None
        The mounted annotation panel, if there is one.

    Examples
    --------
    >>> viewer.run_action("annotations.settings")  # doctest: +SKIP

    """
    dock = viewer.window.findChild(QDockWidget, "viewer.scene")
    if dock is None:
        return None
    tabs = dock.findChild(QTabWidget, "viewerSidebarTabs")
    panel = tabs.findChild(QWidget, "viewerAnnotations") if tabs is not None else None
    if tabs is not None and panel is not None:
        dock.show()
        tabs.setCurrentWidget(panel)
        if edit:
            name = panel.findChild(QLineEdit, "annotation.name")
            if name is not None:
                name.setFocus()
                name.selectAll()
    return panel


def _groups(viewer: "Viewer") -> "tuple[AnnotationGroup, ...]":
    """Read the available Core annotation group records.

    Parameters
    ----------
    viewer
        The Viewer supplying the current scene.

    Returns
    -------
    tuple[AnnotationGroup, ...]
        The named groups in display order.

    Examples
    --------
    >>> _groups(viewer)  # doctest: +SKIP

    """
    return getattr(viewer.scene, "annotation_groups", ())


def _selected_entries(viewer: "Viewer") -> "tuple[UUID, ...]":
    """Read the selected annotation entries by their row identifiers.

    Parameters
    ----------
    viewer
        The Viewer supplying annotation selection.

    Returns
    -------
    tuple[UUID, ...]
        The selected annotation entries in selection order.

    Examples
    --------
    >>> _selected_entries(viewer)  # doctest: +SKIP

    """
    groups = {group.guid for group in _groups(viewer)}
    return tuple(guid for guid in viewer.selected_annotation_guids if guid not in groups)


def _has_grouped_selection(viewer: "Viewer") -> bool:
    """Check whether selected rows contain an annotation belonging to a group.

    Parameters
    ----------
    viewer
        The Viewer with the current annotation selection.

    Returns
    -------
    bool
        Whether a selected entry can be removed from its group.

    Examples
    --------
    >>> _has_grouped_selection(viewer)  # doctest: +SKIP

    """
    selected = set(viewer.selected_annotation_guids)
    return any(selected.intersection(group.members) for group in _groups(viewer))


def _rename_selected(viewer: "Viewer") -> None:
    """Prompt for an annotation or group name and record the edit.

    Parameters
    ----------
    viewer
        The Viewer owning the selected row.

    Examples
    --------
    >>> viewer.run_action("annotations.rename")  # doctest: +SKIP

    """
    if len(viewer.selected_annotation_guids) != 1:
        return
    (guid,) = viewer.selected_annotation_guids
    groups = _groups(viewer)
    group = next((group for group in groups if group.guid == guid), None)
    entry = group if group is not None else viewer.scene.annotation(guid)
    name, accepted = QInputDialog.getText(viewer.window, "Rename Annotation", "Name", text=entry.name)
    if not accepted or not name.strip():
        return
    if group is not None:
        updated = tuple(replace(record, name=name.strip()) if record.guid == guid else record for record in groups)
        viewer.editor.execute(SetAnnotationGroups(updated), label="Rename annotation group")
    else:
        viewer.editor.execute(SetAnnotationPresentation(guid, name.strip(), entry.show), label="Rename annotation")


def _set_visibility(show: bool, viewer: "Viewer") -> None:
    """Set annotation or group visibility in one undoable edit.

    Parameters
    ----------
    show
        Whether to show the selected annotations or groups.
    viewer
        The Viewer supplying annotation selection and history.

    Examples
    --------
    >>> viewer.run_action("annotations.hide")  # doctest: +SKIP

    """
    changes = tuple((guid, show) for guid in viewer.selected_annotation_guids)
    viewer.editor.execute(SetAnnotationVisibility(changes), label="Show annotations" if show else "Hide annotations")


def _delete_selected(viewer: "Viewer") -> None:
    """Remove the selected annotation entries through the document history.

    Parameters
    ----------
    viewer
        The Viewer supplying the current selection.

    Examples
    --------
    >>> viewer.run_action("annotations.delete")  # doctest: +SKIP

    """
    members = _selected_entries(viewer)
    if members:
        viewer.editor.execute(DeleteAnnotations(members), label="Delete annotations")


def group_selected_annotations(viewer: "Viewer") -> None:
    """Prompt for a name and group the selected annotation entries.

    Parameters
    ----------
    viewer
        The Viewer supplying annotation entries and selection.

    Examples
    --------
    >>> viewer.run_action("annotations.group")  # doctest: +SKIP

    """
    members = _selected_entries(viewer)
    if not members or not hasattr(viewer.scene, "annotation_groups"):
        return
    name, accepted = QInputDialog.getText(viewer.window, "Group Annotations", "Group name")
    if accepted and name.strip():
        group: AnnotationGroup = getattr(core_scene, "AnnotationGroup")(name.strip())
        updated = _move_members((*_groups(viewer), group), members, group.guid)
        viewer.editor.execute(SetAnnotationGroups(updated), label="Group annotations")


def _choose_group(viewer: "Viewer") -> None:
    """Prompt for the destination group of selected annotation entries.

    Parameters
    ----------
    viewer
        The Viewer supplying the groups and selection.

    Examples
    --------
    >>> viewer.run_action("annotations.move_to_group")  # doctest: +SKIP

    """
    groups = _groups(viewer)
    if not groups or not _selected_entries(viewer):
        return
    counts = Counter(group.name for group in groups)
    choices = {f"{group.name} — {group.guid}" if counts[group.name] > 1 else group.name: group.guid for group in groups}
    name, accepted = QInputDialog.getItem(viewer.window, "Move to Group", "Destination", list(choices), editable=False)
    if accepted:
        move_selected_annotations(viewer, target=choices[name])


def move_selected_annotations(viewer: "Viewer", *, target: "UUID | None") -> None:
    """Assign selected entries to a group or remove their membership.

    Parameters
    ----------
    viewer
        The Viewer supplying the current selection.
    target
        The destination group GUID, or None for top-level entries.

    Examples
    --------
    >>> viewer.run_action("annotations.remove_from_group")  # doctest: +SKIP

    """
    members = _selected_entries(viewer)
    groups = _groups(viewer)
    if members and groups:
        updated = _move_members(groups, members, target)
        viewer.editor.execute(SetAnnotationGroups(updated), label="Remove annotations from group" if target is None else "Move annotations to group")


def ungroup_selected_annotations(viewer: "Viewer") -> None:
    """Remove selected group rows and retain their annotations.

    Parameters
    ----------
    viewer
        The Viewer supplying the current selection.

    Examples
    --------
    >>> viewer.run_action("annotations.ungroup")  # doctest: +SKIP

    """
    groups = _groups(viewer)
    selected = set(viewer.selected_annotation_guids)
    if any(group.guid in selected for group in groups):
        viewer.editor.execute(SetAnnotationGroups(tuple(group for group in groups if group.guid not in selected)), label="Ungroup annotations")


def _set_groups_expanded(expanded: bool, viewer: "Viewer") -> None:
    """Expand or collapse all groups in the annotation tree.

    Parameters
    ----------
    expanded
        Whether to expand the group branches.
    viewer
        The Viewer containing the tree.

    Examples
    --------
    >>> viewer.run_action("annotations.expand_groups")  # doctest: +SKIP

    """
    panel = _show_tab(viewer)
    tree = panel.findChild(QTreeWidget, "viewerAnnotationTree") if panel is not None else None
    if tree is not None:
        if expanded:
            tree.expandAll()
        else:
            tree.collapseAll()


def _move_members(groups: "tuple[AnnotationGroup, ...]", members: "tuple[UUID, ...]", target: "UUID | None") -> "tuple[AnnotationGroup, ...]":
    """Assign entries to the target group while retaining unrelated memberships.

    Parameters
    ----------
    groups
        Current groups in display order.
    members
        The entries to move.
    target
        Destination group GUID, or None to remove group membership.

    Returns
    -------
    tuple[AnnotationGroup, ...]
        The groups reflecting the new membership.

    Examples
    --------
    >>> _move_members((), (), None)
    ()

    """
    moved = set(members)
    return tuple(
        replace(group, members=tuple(dict.fromkeys((*group.members, *members))))
        if group.guid == target
        else replace(group, members=tuple(guid for guid in group.members if guid not in moved))
        for group in groups
    )
