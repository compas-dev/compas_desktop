"""Inspect document items and select or create their scene occurrences."""

from collections import Counter
from html import escape
from itertools import chain
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent
from PySide6.QtCore import QItemSelection
from PySide6.QtCore import QItemSelectionModel
from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtCore import Slot
from PySide6.QtGui import QTextOption
from PySide6.QtWidgets import QAbstractItemView
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QHeaderView
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QSplitter
from PySide6.QtWidgets import QTableWidget
from PySide6.QtWidgets import QTableWidgetItem
from PySide6.QtWidgets import QTextBrowser
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from compas.datastructures import Graph
from compas.datastructures import Mesh
from compas.datastructures import VolMesh
from compas.geometry import PlanarRegion
from compas.geometry import Pointcloud
from compas.geometry import PolygonalSurface
from compas.geometry import Polyhedron
from compas.scene.exceptions import SceneObjectNotRegisteredError

from ..assets import icon_resource
from ..desktop.icons import svg_icon
from .item_icons import item_icon_name

if TYPE_CHECKING:
    from uuid import UUID

    from PySide6.QtGui import QIcon
    from PySide6.QtGui import QShowEvent

    from compas.data import Data

    from ..viewer import Viewer


_NAME, _TYPE = range(2)
_ICON_SIZE = 16


class DataPanel(QSplitter):
    """Display the data inventory, placement control, and selected item details.

    Parameters
    ----------
    viewer
        The Viewer owning the document and scene selection.

    Examples
    --------
    >>> panel = DataPanel(viewer)  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Connect the inventory to item details, scene highlighting, and placement.

        Parameters
        ----------
        viewer
            The Viewer supplying the active document and scene.

        Examples
        --------
        >>> panel = DataPanel(viewer)  # doctest: +SKIP

        """
        super().__init__(Qt.Orientation.Vertical)
        self._viewer = viewer
        self._split_initialized = False
        self.setObjectName("viewerDataSplitter")
        self.setChildrenCollapsible(False)
        self.setHandleWidth(7)
        self._table = DataTable(viewer)
        self._add_button = QPushButton("Add to Scene")
        self._add_button.setObjectName("viewerAddToScene")
        self._add_button.clicked.connect(self._add_occurrences)
        inventory = QWidget()
        inventory.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        inventory_layout = QVBoxLayout(inventory)
        inventory_layout.setContentsMargins(0, 0, 0, 0)
        inventory_layout.setSpacing(0)
        footer = QHBoxLayout()
        footer.setContentsMargins(8, 6, 8, 6)
        footer.addStretch()
        footer.addWidget(self._add_button)
        inventory_layout.addWidget(self._table)
        inventory_layout.addLayout(footer)

        self._details = QTextBrowser()
        self._details.setObjectName("viewerDataDetails")
        self._details.setAccessibleName("Selected data item details")
        self._details.setFrameShape(QFrame.Shape.NoFrame)
        self._details.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self._details.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self._details.document().setDocumentMargin(10)
        self.addWidget(inventory)
        self.addWidget(self._details)

        self._table.itemSelectionChanged.connect(self._select_occurrences)
        self._table.cellClicked.connect(self._select_occurrences)
        viewer.item_selection_changed.connect(self._refresh_details)
        viewer.scene_refreshed.connect(self._refresh_details)
        self._refresh_details()

    def showEvent(self, event: "QShowEvent") -> None:
        """Allocate the lower third to details the first time the tab opens.

        Parameters
        ----------
        event
            The show event supplied by Qt.

        Examples
        --------
        >>> panel.show()  # doctest: +SKIP

        """
        super().showEvent(event)
        if not self._split_initialized:
            available = self.height() - self.handleWidth()
            self.setSizes([available - available // 3, available // 3])
            self._split_initialized = True

    @Slot()
    def _refresh_details(self) -> None:
        """Show selected item metadata in list order and update the placement button.

        Examples
        --------
        Select two rows to show both items in the lower pane.

        >>> table.selectAll()  # doctest: +SKIP

        """
        guids = self._viewer.selected_item_guids
        self._add_button.setEnabled(bool(guids))
        if not guids:
            self._details.setPlainText("Select a data item to see its details.")
            return
        store = self._viewer.editor.document.item_store
        scene = self._viewer.scene
        counts = Counter(entry.item_guid for entry in chain(scene.objects, scene.annotations))
        self._details.setHtml("<br>".join(_item_details(store[guid], counts[guid]) for guid in guids))

    @Slot()
    def _select_occurrences(self) -> None:
        """Select scene objects bound to any of the selected data items.

        Examples
        --------
        >>> table.selectRow(0)  # doctest: +SKIP

        """
        self._viewer.select_items(self._table.selected_guids)

    @Slot()
    def _add_occurrences(self) -> None:
        """Add placements at scene level that share the selected document items.

        Examples
        --------
        Select the data rows, then activate the placement button.

        >>> table.selectRow(0)  # doctest: +SKIP
        >>> panel._add_button.click()  # doctest: +SKIP

        """
        store = self._viewer.editor.document.item_store
        try:
            self._viewer.add_items(store[guid] for guid in self._table.selected_guids)
        except (LookupError, TypeError, ValueError, SceneObjectNotRegisteredError) as error:
            QMessageBox.critical(self, "Could not add scene objects", str(error))


class DataTable(QTableWidget):
    """Display the selectable document inventory with one row per item.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document.

    Examples
    --------
    Open the standard Viewer's Data tab to display this table.

    >>> table = viewer.window.findChild(DataTable)  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Build a read-only list of item names and types.

        Parameters
        ----------
        viewer
            The Viewer supplying the active document and update signals.

        Examples
        --------
        >>> table = DataTable(viewer)  # doctest: +SKIP

        """
        super().__init__(0, 2)
        self._viewer = viewer
        self._document = viewer.editor.document
        self._rows: tuple[tuple[UUID, str, str, str], ...] = ()
        self.setObjectName("viewerDataTable")
        self.setAccessibleName("Document data")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.setHorizontalHeaderLabels(["Name", "Type"])
        header = self.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(_NAME, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(_TYPE, QHeaderView.ResizeMode.Fixed)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(max(self.fontMetrics().height() + 8, _ICON_SIZE + 8))
        self.setIconSize(QSize(_ICON_SIZE, _ICON_SIZE))
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setShowGrid(False)
        viewer.scene_refreshed.connect(self.refresh)
        viewer.item_selection_changed.connect(self._sync_selection)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Refresh rows while retaining selected item GUIDs in the same document.

        Examples
        --------
        >>> viewer.refresh_scene()  # doctest: +SKIP

        """
        document = self._viewer.editor.document
        rows = tuple((guid, item.name, type(item).__name__, item_icon_name(item)) for guid, item in document.item_store.items())
        same_document = document is self._document
        if same_document and self._rows == rows:
            return
        current = self.item(self.currentRow(), _NAME) if same_document else None
        current_guid = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        scroll = self.verticalScrollBar().value() if same_document else 0
        self._document = document
        self._rows = rows
        self.setUpdatesEnabled(False)
        try:
            with QSignalBlocker(self):
                self.clearSelection()
                self.setCurrentCell(-1, -1)
                self.setRowCount(len(rows))
                metrics = self.fontMetrics()
                types = {"Type", *(type_name for _, _, type_name, _ in rows)}
                type_width = min(max(map(metrics.horizontalAdvance, types)), metrics.horizontalAdvance("PolygonalSurface"))
                self.horizontalHeader().resizeSection(_TYPE, type_width + 12)
                for row, (guid, name, type_name, _) in enumerate(rows):
                    name_item = QTableWidgetItem(name)
                    name_item.setData(Qt.ItemDataRole.UserRole, guid)
                    name_item.setToolTip(name)
                    type_item = QTableWidgetItem(type_name)
                    type_item.setToolTip(type_name)
                    self.setItem(row, _NAME, name_item)
                    self.setItem(row, _TYPE, type_item)
                    if guid == current_guid:
                        self.setCurrentCell(row, _NAME, QItemSelectionModel.SelectionFlag.NoUpdate)
                self._sync_selection()
                self._apply_palette()
                self.verticalScrollBar().setValue(scroll)
        finally:
            self.setUpdatesEnabled(True)

    @Slot()
    def _sync_selection(self) -> None:
        """Apply the Viewer's data selection to the inventory rows.

        Examples
        --------
        >>> viewer.select_items((point.guid,))  # doctest: +SKIP

        """
        selected = set(self._viewer.selected_item_guids)
        if selected == set(self.selected_guids):
            return
        selection = QItemSelection()
        for row, (guid, _, _, _) in enumerate(self._rows):
            if guid in selected:
                index = self.model().index(row, _NAME)
                selection.select(index, index)
        with QSignalBlocker(self):
            model = self.selectionModel()
            model.select(selection, QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Rows)
            if not selected:
                model.clearCurrentIndex()

    @property
    def selected_guids(self) -> tuple["UUID", ...]:
        """Return the GUIDs of selected items in table order.

        Returns
        -------
        tuple[UUID, ...]
            The bound identifiers of the selected rows.

        Examples
        --------
        >>> table.selected_guids  # doctest: +SKIP

        """
        return tuple(self._rows[row][0] for row in sorted(index.row() for index in self.selectionModel().selectedRows(_NAME)))

    def changeEvent(self, event: QEvent) -> None:
        """Retint the item icons when the window palette changes.

        Parameters
        ----------
        event
            The change event supplied by Qt.

        Examples
        --------
        >>> viewer.set_appearance("dark")  # doctest: +SKIP

        """
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self._apply_palette()

    def _apply_palette(self) -> None:
        """Update the row icons from the current palette.

        Examples
        --------
        >>> table._apply_palette()  # doctest: +SKIP

        """
        palette = self.palette()
        icons: dict[str, QIcon] = {}
        for row, (_, _, _, resource) in enumerate(self._rows):
            item = self.item(row, _NAME)
            if item is None:
                continue
            if resource not in icons:
                icons[resource] = svg_icon(icon_resource(resource), palette.text().color().name(), size=_ICON_SIZE, selected_foreground=palette.highlightedText().color().name())
            item.setIcon(icons[resource])


def _item_details(item: "Data", occurrences: int) -> str:
    """Format an item's identity, scene usage, and geometry counts.

    Parameters
    ----------
    item
        The item selected in the inventory.
    occurrences
        The number of scene objects and annotations referring to the item.

    Returns
    -------
    str
        Rich text for one entry in the read-only details pane.

    Examples
    --------
    >>> "<b>Survey &amp; Site</b>" in _item_details(Graph(name="Survey & Site"), 1)
    True

    """
    fields = {"Scene occurrences": f"{occurrences:,}"}
    fields.update({label: f"{count:,}" for label, count in _item_counts(item).items()})
    rows = "".join(f"<tr><td>{label}</td><td>{value}</td></tr>" for label, value in fields.items())
    return (
        f'<p style="margin:0"><b>{escape(item.name)}</b></p>'
        f'<p style="margin:5px 0">Type<br>{escape(item.__dtype__)}</p>'
        f'<p style="margin:5px 0">GUID<br><span style="font-size:90%">{item.guid}</span></p>'
        f'<table cellspacing="2">{rows}</table>'
    )


def _item_counts(item: "Data") -> dict[str, int]:
    """Summarize the number of source components in common data types.

    Parameters
    ----------
    item
        The data item being inspected.

    Returns
    -------
    dict[str, int]
        Counts by label, or an empty dictionary when the type has no listed counts.

    Examples
    --------
    >>> _item_counts(Graph())
    {'Nodes': 0, 'Edges': 0}

    """
    if isinstance(item, Graph):
        return {"Nodes": item.number_of_nodes(), "Edges": item.number_of_edges()}
    if isinstance(item, VolMesh):
        return {"Vertices": item.number_of_vertices(), "Cells": item.number_of_cells()}
    if isinstance(item, Mesh):
        return {"Vertices": item.number_of_vertices(), "Faces": item.number_of_faces()}
    if isinstance(item, (PolygonalSurface, Polyhedron)):
        return {"Vertices": len(item.vertices), "Faces": len(item.faces)}
    if isinstance(item, PlanarRegion):
        return {"Boundary loops": len(item.boundaries)}
    if isinstance(item, Pointcloud):
        return {"Points": len(item)}
    return {}
