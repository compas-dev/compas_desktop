"""List viewport cutting planes above a resizable settings area."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QHeaderView
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QScrollArea
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QSplitter
from PySide6.QtWidgets import QTreeWidget
from PySide6.QtWidgets import QTreeWidgetItem
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from compas.geometry import Plane

from ..config import CutMode
from ..config import CuttingPlane
from .cut_plane_settings import CutPlaneSettings

if TYPE_CHECKING:
    from PySide6.QtGui import QShowEvent

    from ..viewer import Viewer


class CutPlanePanel(QWidget):
    """Manage all Section and Clip planes in the stock sidebar.

    Parameters
    ----------
    viewer
        The Viewer that owns the cutting planes.

    Examples
    --------
    >>> panel = CutPlanePanel(viewer)  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Build the plane list, settings splitter, and selection footer.

        Parameters
        ----------
        viewer
            The Viewer that owns the cutting planes.

        Examples
        --------
        >>> panel = CutPlanePanel(viewer)  # doctest: +SKIP

        """
        super().__init__()
        self._viewer = viewer
        self._entries: dict[UUID, CuttingPlane] = {}
        self._rows: dict[UUID, QTreeWidgetItem] = {}
        self.setObjectName("viewerCuttingPlanes")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._splitter = QSplitter(Qt.Orientation.Vertical)
        self._splitter.setObjectName("viewerCutPlaneSplitter")
        self._splitter.setChildrenCollapsible(False)
        self._split_initialized = False
        layout.addWidget(self._splitter)

        self._tree = QTreeWidget()
        self._tree.setObjectName("viewerCutPlaneTree")
        self._tree.setAccessibleName("Cutting planes and visibility")
        self._tree.setHeaderLabels(("Name", "Type"))
        self._tree.setRootIsDecorated(False)
        header = self._tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._tree.currentItemChanged.connect(self._load_selection)
        self._tree.itemChanged.connect(self._toggle)
        self._splitter.addWidget(self._tree)

        scroll = QScrollArea()
        scroll.setObjectName("viewerSettingsScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        canvas = QWidget()
        canvas.setObjectName("viewerSettingsCanvas")
        canvas_layout = QVBoxLayout(canvas)
        canvas_layout.setContentsMargins(8, 8, 8, 8)
        self._empty = QLabel("Select a cutting plane to edit its settings.")
        self._empty.setWordWrap(True)
        canvas_layout.addWidget(self._empty)
        self._focus = QGroupBox("Cutting Plane Settings")
        focus_layout = QVBoxLayout(self._focus)
        self._settings = CutPlaneSettings()
        self._settings.edited.connect(self._update_apply)
        focus_layout.addWidget(self._settings)
        self._footer = QWidget(canvas)
        controls = QHBoxLayout(self._footer)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.addStretch()
        remove = QPushButton("Remove")
        remove.clicked.connect(self.remove_selected)
        controls.addWidget(remove)
        self._apply_button = QPushButton("Apply")
        self._apply_button.clicked.connect(self.apply_settings)
        controls.addWidget(self._apply_button)
        canvas_layout.addWidget(self._focus)
        canvas_layout.addWidget(self._footer)
        canvas_layout.addStretch()
        scroll.setWidget(canvas)
        self._splitter.addWidget(scroll)
        viewer.cutting_planes_changed.connect(self._refresh)
        self._refresh()

    def showEvent(self, event: "QShowEvent") -> None:
        """Give the settings inspector more initial space than the plane list.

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
            self._splitter.setSizes([available * 2 // 5, available * 3 // 5])
            self._split_initialized = True

    def _selected_guid(self) -> UUID | None:
        """Read the identifier of the plane selected for editing.

        Returns
        -------
        UUID | None
            The current row identifier, if a plane is selected.

        Examples
        --------
        >>> panel._selected_guid()  # doctest: +SKIP

        """
        row = self._tree.currentItem()
        return row.data(0, Qt.ItemDataRole.UserRole) if row is not None else None

    @property
    def selected_plane(self) -> CuttingPlane | None:
        """The active plane row, when a plane is selected.

        Examples
        --------
        >>> panel.selected_plane.name  # doctest: +SKIP
        'Section 1'

        """
        guid = self._selected_guid()
        return self._entries.get(guid) if guid is not None else None

    @property
    def can_apply(self) -> bool:
        """Whether the selected row has valid settings to apply.

        Examples
        --------
        >>> panel.can_apply  # doctest: +SKIP
        True

        """
        return self.selected_plane is not None and self._settings.value is not None

    def focus_settings(self) -> None:
        """Move keyboard focus to the selected plane's name field.

        Examples
        --------
        >>> panel.focus_settings()  # doctest: +SKIP

        """
        name = self._settings.findChild(QLineEdit, "cuttingPlane.name")
        if self.selected_plane is not None and name is not None:
            name.setFocus()
            name.selectAll()

    def reverse_normal(self) -> None:
        """Reverse the normal in the selected plane's settings draft.

        Examples
        --------
        >>> panel.reverse_normal()  # doctest: +SKIP
        >>> panel.apply_settings()  # doctest: +SKIP

        """
        if self.selected_plane is not None:
            self._settings.reverse_normal()

    def _refresh(self) -> None:
        """Synchronize names, types and visibility while preserving the selected row.

        Examples
        --------
        >>> viewer.set_cutting_planes([])  # doctest: +SKIP

        """
        selected = self._selected_guid()
        self._entries = {entry.guid: entry for entry in self._viewer.cutting_planes}
        with QSignalBlocker(self._tree):
            if tuple(self._rows) != tuple(self._entries):
                self._tree.clear()
                self._rows.clear()
                for guid in self._entries:
                    row = QTreeWidgetItem(self._tree)
                    row.setData(0, Qt.ItemDataRole.UserRole, guid)
                    self._rows[guid] = row
                if selected is not None and selected in self._rows:
                    self._tree.setCurrentItem(self._rows[selected])
                elif self._rows:
                    self._tree.setCurrentItem(next(iter(self._rows.values())))
            for guid, entry in self._entries.items():
                row = self._rows[guid]
                row.setText(0, entry.name)
                row.setText(1, entry.mode.value)
                row.setCheckState(0, Qt.CheckState.Checked if entry.enabled else Qt.CheckState.Unchecked)
        self._load_selection()

    def _load_selection(self) -> None:
        """Show the selected plane's settings and footer, or the empty-state hint.

        Examples
        --------
        >>> panel._tree.setCurrentItem(panel._tree.topLevelItem(0))  # doctest: +SKIP

        """
        guid = self._selected_guid()
        self._empty.setVisible(guid is None)
        self._focus.setVisible(guid is not None)
        self._footer.setVisible(guid is not None)
        if guid is not None:
            self._settings.load(self._entries[guid])

    def add_plane(self, mode: CutMode) -> None:
        """Append a named plane and focus its settings.

        Parameters
        ----------
        mode
            The type to create.

        Examples
        --------
        >>> panel.add_plane(CutMode.SECTION)  # doctest: +SKIP

        """
        names = {entry.name for entry in self._entries.values()}
        index = 1
        while f"{mode.value} {index}" in names:
            index += 1
        plane = Plane.worldXY() if mode is CutMode.SECTION else Plane((0, 0, 0), (1, 0, 0))
        entry = CuttingPlane(plane, mode, f"{mode.value} {index}")
        self._viewer.set_cutting_planes((*self._entries.values(), entry))
        self._tree.setCurrentItem(self._rows[entry.guid])
        self._tree.scrollToItem(self._rows[entry.guid])

    def _toggle(self, row: QTreeWidgetItem, column: int) -> None:
        """Apply a row checkbox without changing the other planes.

        Parameters
        ----------
        row
            The row whose check state changed.
        column
            The column that contains the check state.

        Examples
        --------
        >>> row.setCheckState(0, Qt.CheckState.Unchecked)  # doctest: +SKIP

        """
        if column == 0:
            self.set_visibility(row.data(0, Qt.ItemDataRole.UserRole), row.checkState(0) == Qt.CheckState.Checked)

    def set_visibility(self, guid: UUID, enabled: bool) -> None:
        """Set the visibility of one cutting plane.

        Parameters
        ----------
        guid
            The plane to update.
        enabled
            Whether the plane participates in the viewport drawing.

        Examples
        --------
        >>> panel.set_visibility(plane.guid, False)  # doctest: +SKIP

        """
        self._viewer.set_cutting_planes(replace(entry, enabled=enabled) if entry.guid == guid else entry for entry in self._entries.values())

    def _update_apply(self) -> None:
        """Enable Apply when the pending settings specify a valid plane.

        Examples
        --------
        >>> panel._update_apply()  # doctest: +SKIP

        """
        self._apply_button.setEnabled(self.can_apply)

    def apply_settings(self) -> None:
        """Commit edited settings to the currently selected plane.

        Examples
        --------
        >>> panel.apply_settings()  # doctest: +SKIP

        """
        value = self._settings.value
        if self.selected_plane is not None and value is not None:
            self._viewer.set_cutting_planes(value if entry.guid == value.guid else entry for entry in self._entries.values())

    def remove_selected(self) -> None:
        """Remove the current plane from the viewport list.

        Examples
        --------
        >>> panel.remove_selected()  # doctest: +SKIP

        """
        selected = self._selected_guid()
        if selected is not None:
            self._viewer.set_cutting_planes(entry for entry in self._entries.values() if entry.guid != selected)
