"""List and edit the annotations and groups owned by the working scene."""

from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import Qt
from PySide6.QtCore import Slot
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHeaderView
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QMenu
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QScrollArea
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QSplitter
from PySide6.QtWidgets import QTreeWidget
from PySide6.QtWidgets import QTreeWidgetItem
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from compas import scene as core_scene
from compas.scene import ArrowAnnotation
from compas.scene import DistanceDimension
from compas.scene.exceptions import SceneItemNotBoundError

from ..editor.annotation_commands import SetAnnotationGroups
from ..editor.annotation_commands import SetAnnotationPresentation
from .annotation_settings import AnnotationSettings

if TYPE_CHECKING:
    from uuid import UUID

    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QShowEvent

    from compas.scene import SceneAnnotation

    from ..editor.annotation_commands import AnnotationGroup
    from ..viewer import Viewer


class AnnotationPanel(QWidget):
    """Display and edit the annotation groups and entries in the working scene.

    Parameters
    ----------
    viewer
        The Viewer supplying the working document and undo history.

    Examples
    --------
    >>> panel = AnnotationPanel(viewer)  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Connect the annotation tree and group actions to the document editor.

        Parameters
        ----------
        viewer
            The Viewer supplying the annotation entries.

        Examples
        --------
        >>> panel = AnnotationPanel(viewer)  # doctest: +SKIP

        """
        super().__init__()
        self._viewer = viewer
        self._rows: dict[UUID, QTreeWidgetItem] = {}
        self._structure: tuple[tuple[UUID, UUID | None], ...] = ()
        self._grouped_annotation_guids: set[UUID] = set()
        self._groups: dict[UUID, AnnotationGroup] = {}
        self.setObjectName("viewerAnnotations")
        self._tree = QTreeWidget()
        self._tree.setObjectName("viewerAnnotationTree")
        self._tree.setAccessibleName("Scene annotations")
        self._tree.setHeaderLabels(("Name", "Annotation"))
        header = self._tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(1, self._tree.fontMetrics().horizontalAdvance("Annotation") + 18)
        self._tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self._tree.setEditTriggers(QTreeWidget.EditTrigger.NoEditTriggers)
        self._tree.itemDoubleClicked.connect(self._edit_name)
        self._tree.itemChanged.connect(self._apply)
        self._tree.itemSelectionChanged.connect(self._publish_selection)
        viewer.annotation_selection_changed.connect(self._sync_selection)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._splitter = QSplitter(Qt.Orientation.Vertical)
        self._splitter.setObjectName("viewerAnnotationSplitter")
        self._splitter.setChildrenCollapsible(False)
        self._split_initialized = False
        listing = QWidget()
        listing_layout = QVBoxLayout(listing)
        listing_layout.setContentsMargins(0, 0, 0, 0)
        listing_layout.addWidget(self._tree)
        self._splitter.addWidget(listing)
        settings = QScrollArea()
        settings.setFrameShape(QFrame.Shape.NoFrame)
        settings.setWidgetResizable(True)
        settings.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        canvas = QWidget()
        canvas_layout = QVBoxLayout(canvas)
        canvas_layout.setContentsMargins(8, 8, 8, 8)
        canvas_layout.addWidget(AnnotationSettings(viewer))
        canvas_layout.addStretch()
        settings.setWidget(canvas)
        self._splitter.addWidget(settings)
        layout.addWidget(self._splitter)
        self._group_button = QPushButton("Group Selected…")
        self._group_button.setObjectName("groupSelectedAnnotations")
        self._group_button.setEnabled(False)
        listing_layout.addWidget(self._group_button)
        # The published Core revision used by older Desktop installs has a flat collection.
        if hasattr(viewer.scene, "annotation_groups"):
            self._group_button.clicked.connect(self._group_selected)
            self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            self._tree.customContextMenuRequested.connect(self._show_menu)
        else:
            self._group_button.hide()
        viewer.scene_refreshed.connect(self.refresh)
        self.refresh()

    def showEvent(self, event: "QShowEvent") -> None:
        """Size the tree and inspector on the first show.

        Parameters
        ----------
        event
            The Qt show event.

        Examples
        --------
        >>> panel.show()  # doctest: +SKIP

        """
        super().showEvent(event)
        if not self._split_initialized:
            available = self._splitter.height() - self._splitter.handleWidth()
            self._splitter.setSizes([available * 2 // 3, available // 3])
            self._split_initialized = True

    @Slot()
    def refresh(self) -> None:
        """Update tree membership, checkboxes, and resolved annotation labels.

        Examples
        --------
        >>> panel.refresh()  # doctest: +SKIP

        """
        scene = self._viewer.scene
        self._groups = {group.guid: group for group in getattr(scene, "annotation_groups", ())}
        parents = {guid: group.guid for group in self._groups.values() for guid in group.members}
        self._grouped_annotation_guids = set(parents)
        structure = tuple((guid, None) for guid in self._groups) + tuple((entry.guid, parents.get(entry.guid)) for entry in scene.annotations)
        with QSignalBlocker(self._tree):
            if structure != self._structure:
                self._rebuild(structure)
            for group in self._groups.values():
                row = self._rows[group.guid]
                row.setText(0, group.name)
                row.setToolTip(0, group.name)
                row.setCheckState(0, Qt.CheckState.Checked if group.show else Qt.CheckState.Unchecked)
            for entry in scene.annotations:
                row = self._rows[entry.guid]
                row.setText(0, entry.name)
                row.setToolTip(0, entry.name)
                row.setCheckState(0, Qt.CheckState.Checked if entry.show else Qt.CheckState.Unchecked)
                label = _annotation_label(entry)
                row.setText(1, label.replace("\n", " "))
                row.setToolTip(1, label)
        self._sync_selection(reveal=False)

    def _rebuild(self, structure: tuple[tuple["UUID", "UUID | None"], ...]) -> None:
        """Rebuild changing rows while preserving selection and group expansion.

        Parameters
        ----------
        structure
            The ordered row GUIDs and their optional parent group GUIDs.

        Examples
        --------
        >>> panel._rebuild(())  # doctest: +SKIP

        """
        expanded = {guid: self._rows[guid].isExpanded() for guid in self._groups if guid in self._rows}
        self._tree.clear()
        self._rows.clear()
        for guid, parent in structure:
            item = QTreeWidgetItem(self._tree if parent is None else self._rows[parent])
            item.setData(0, Qt.ItemDataRole.UserRole, guid)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
            self._rows[guid] = item
            if guid in self._groups:
                item.setExpanded(expanded.get(guid, True))
        self._structure = structure

    def _selection(self) -> tuple[tuple["UUID", ...], tuple["UUID", ...]]:
        """Read the annotation and group GUIDs in the current tree selection.

        Returns
        -------
        tuple[tuple[UUID, ...], tuple[UUID, ...]]
            Annotation entry GUIDs and group GUIDs, respectively.

        Examples
        --------
        >>> panel._tree.clearSelection()  # doctest: +SKIP
        >>> panel._selection()  # doctest: +SKIP
        ((), ())

        """
        selected = tuple(row.data(0, Qt.ItemDataRole.UserRole) for row in self._tree.selectedItems())
        return tuple(guid for guid in selected if guid not in self._groups), tuple(guid for guid in selected if guid in self._groups)

    @Slot()
    def _publish_selection(self) -> None:
        """Send the tree selection to the Viewer for viewport highlighting.

        Examples
        --------
        >>> panel._tree.topLevelItem(0).setSelected(True)  # doctest: +SKIP

        """
        self._viewer.select_annotations(row.data(0, Qt.ItemDataRole.UserRole) for row in self._tree.selectedItems())

    @Slot()
    def _sync_selection(self, *, reveal: bool = True) -> None:
        """Reflect Viewer selection after a change or tree rebuild.

        Parameters
        ----------
        reveal
            Whether to scroll to the selected row and expand its group.

        Examples
        --------
        >>> viewer.select_annotations(())  # doctest: +SKIP
        >>> panel._tree.selectedItems()  # doctest: +SKIP
        []

        """
        selected = set(self._viewer.selected_annotation_guids)
        with QSignalBlocker(self._tree):
            for guid, row in self._rows.items():
                row.setSelected(guid in selected)
        self._group_button.setEnabled(bool(selected.difference(self._groups)))
        if reveal and self._viewer.selected_annotation_guids:
            row = self._rows.get(self._viewer.selected_annotation_guids[0])
            if row is not None:
                parent = row.parent()
                if parent is not None:
                    parent.setExpanded(True)
                self._tree.scrollToItem(row)

    @Slot()
    def _group_selected(self) -> None:
        """Ask for a group name and group the selected annotation entries.

        Examples
        --------
        Select a text entry and its dimensions, then click Group Selected.

        >>> panel._group_selected()  # doctest: +SKIP

        """
        members, _ = self._selection()
        if not members:
            return
        name, accepted = QInputDialog.getText(self, "Group Annotations", "Group name")
        if accepted and name.strip():
            group: AnnotationGroup = getattr(core_scene, "AnnotationGroup")(name.strip())
            groups = (*self._groups.values(), group)
            updated = _move_members(groups, members, group.guid)
            self._viewer.editor.execute(SetAnnotationGroups(updated), label="Group annotations")

    def _show_menu(self, position: "QPoint") -> None:
        """Offer group assignment or ungrouping for the selected rows.

        Parameters
        ----------
        position
            The context-menu location in tree viewport coordinates.

        Examples
        --------
        Right-click a selected annotation to move it to another group.

        >>> panel._show_menu(panel._tree.rect().center())  # doctest: +SKIP

        """
        members, selected_groups = self._selection()
        if not members and not selected_groups:
            return
        menu = QMenu(self)
        if members:
            menu.addAction("Group Selected…", self._group_selected)
            if self._groups:
                targets = menu.addMenu("Move to Group")
                for group in self._groups.values():
                    targets.addAction(group.name, lambda checked=False, guid=group.guid: self._move_selected(guid))
            if self._grouped_annotation_guids.intersection(members):
                menu.addAction("Remove from Group", lambda: self._move_selected(None))
        if selected_groups:
            menu.addAction("Ungroup", self._ungroup_selected)
        menu.exec(self._tree.viewport().mapToGlobal(position))
        menu.deleteLater()

    def _move_selected(self, target: "UUID | None") -> None:
        """Move the selected entries to the target group or to the top level.

        Parameters
        ----------
        target
            GUID of the destination group, or None for ungrouped entries.

        Examples
        --------
        >>> panel._move_selected(None)  # doctest: +SKIP

        """
        members, _ = self._selection()
        groups = _move_members(tuple(self._groups.values()), members, target)
        self._viewer.editor.execute(SetAnnotationGroups(groups), label="Move annotations")

    @Slot()
    def _ungroup_selected(self) -> None:
        """Remove selected groups and leave their member entries in the scene.

        Examples
        --------
        >>> panel._ungroup_selected()  # doctest: +SKIP

        """
        _, guids = self._selection()
        keep = tuple(group for guid, group in self._groups.items() if guid not in guids)
        self._viewer.editor.execute(SetAnnotationGroups(keep), label="Ungroup annotations")

    @Slot(QTreeWidgetItem, int)
    def _edit_name(self, row: QTreeWidgetItem, column: int) -> None:
        """Open the editor when the user double-clicks a name.

        Parameters
        ----------
        row
            The annotation or group row.
        column
            The clicked column.

        Examples
        --------
        >>> panel._edit_name(panel._tree.topLevelItem(0), 0)  # doctest: +SKIP

        """
        if column == 0:
            self._tree.editItem(row, 0)

    @Slot(QTreeWidgetItem, int)
    def _apply(self, row: QTreeWidgetItem, column: int) -> None:
        """Commit an entry or group name or visibility change.

        Parameters
        ----------
        row
            The updated annotation or group row.
        column
            The updated column.

        Examples
        --------
        >>> panel._tree.topLevelItem(0).setCheckState(0, Qt.CheckState.Unchecked)  # doctest: +SKIP

        """
        if column != 0:
            return
        guid = row.data(0, Qt.ItemDataRole.UserRole)
        name, show = row.text(0).strip(), row.checkState(0) == Qt.CheckState.Checked
        if not name:
            self.refresh()
            return
        group = self._groups.get(guid)
        if group is not None:
            groups = tuple(replace(group, name=name, show=show) if other.guid == guid else other for other in self._groups.values())
            label = "Rename annotation group" if group.name != name else "Show annotation group" if show else "Hide annotation group"
            self._viewer.editor.execute(SetAnnotationGroups(groups), label=label)
        else:
            entry = self._viewer.scene.annotation(guid)
            label = "Rename annotation" if entry.name != name else "Show annotation" if show else "Hide annotation"
            self._viewer.editor.execute(SetAnnotationPresentation(guid, name, show), label=label)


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


def _annotation_label(entry: "SceneAnnotation") -> str:
    """Describe an annotation or report that its data or anchors are unresolved.

    Parameters
    ----------
    entry
        The Core annotation entry.

    Returns
    -------
    str
        A label for the annotation tree.

    Examples
    --------
    >>> from compas.scene import Scene, TextAnnotation
    >>> _annotation_label(Scene().add_annotation(TextAnnotation("North", (0, 0, 0))))
    'North'

    """
    try:
        item = entry.item
    except SceneItemNotBoundError:
        return "Unbound annotation"
    if isinstance(item, DistanceDimension):
        return "Unresolved distance" if item.resolve(entry.scene) is None else item.formatted_label(entry.scene) or ""
    return "Arrow" if isinstance(item, ArrowAnnotation) else item.text
