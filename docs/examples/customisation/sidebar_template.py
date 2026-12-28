"""Compose an application sidebar from the standard Desktop widgets."""

from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QTableWidget
from PySide6.QtWidgets import QTableWidgetItem
from PySide6.QtWidgets import QTreeWidgetItem
from PySide6.QtWidgets import QWidget

from compas.geometry import Box
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop.editor import RenameObject
from compas_desktop.extensions import ExtensionRegistry
from compas_desktop.extensions import Panel
from compas_desktop.extensions import WindowLayout
from compas_desktop.sidebar import SidebarTabs
from compas_desktop.sidebar import SidebarTree
from compas_desktop.sidebar import sidebar_layout
from compas_desktop.sidebar import sidebar_scroll
from compas_desktop.sidebar import sidebar_splitter


def inspection_sidebar(viewer: Viewer) -> SidebarTabs:
    """Build a hierarchy, object inspector, and inventory for one Viewer.

    Parameters
    ----------
    viewer
        The viewer that supplies the contents, selection, and editor.

    Returns
    -------
    SidebarTabs
        The Objects and Inventory tabs.

    Examples
    --------
    >>> tabs = inspection_sidebar(viewer)  # doctest: +SKIP

    """
    tree = SidebarTree()
    tree.setHeaderHidden(True)
    tree.setAccessibleName("Assembly objects")
    table = QTableWidget(0, 2)
    table.setHorizontalHeaderLabels(["Object", "Type"])
    table.verticalHeader().hide()
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.horizontalHeader().setStretchLastSection(True)
    table.setAccessibleName("Scene inventory")

    settings = QWidget()
    layout = sidebar_layout(settings)
    group = QGroupBox("Selected Object")
    form = QFormLayout(group)
    name = QLineEdit()
    form.addRow("Name", name)
    focus = QPushButton("Focus")
    focus.clicked.connect(viewer.focus_selected)
    form.addRow(focus)
    layout.addWidget(group)
    layout.addStretch()

    def select() -> None:
        """Show the current tree row in the viewport."""
        row = tree.currentItem()
        viewer.select_object(row.data(0, Qt.ItemDataRole.UserRole) if row is not None else None)

    def update_selection() -> None:
        """Update the inspector and tree from the active Viewer selection."""
        guid = viewer.selected_object_guid
        occurrence = viewer.scene.object_store.get(guid) if guid is not None else None
        name.setText(occurrence.name if occurrence is not None else "")
        group.setEnabled(occurrence is not None)
        with QSignalBlocker(tree):
            tree.clearSelection()
            row = rows.get(guid) if guid is not None else None
            if row is not None:
                tree.setCurrentItem(row)

    def rename() -> None:
        """Record a rename in the working document's edit history."""
        guid = viewer.selected_object_guid
        if guid is not None and (text := name.text().strip()):
            viewer.editor.execute(RenameObject(guid, text))

    rows = {}

    def refresh() -> None:
        """Rebuild the two browsers for the active scene."""
        with QSignalBlocker(tree):
            tree.clear()
            rows.clear()
            objects = viewer.scene.objects
            table.setRowCount(len(objects))
            for index, occurrence in enumerate(objects):
                parent = occurrence.parent
                owner = rows.get(parent.guid, tree.invisibleRootItem()) if parent is not None else tree.invisibleRootItem()
                row = QTreeWidgetItem(owner, [occurrence.name])
                row.setData(0, Qt.ItemDataRole.UserRole, occurrence.guid)
                rows[occurrence.guid] = row
                table.setItem(index, 0, QTableWidgetItem(occurrence.name))
                item = occurrence.item if occurrence.item is not None else occurrence
                table.setItem(index, 1, QTableWidgetItem(type(item).__name__))
            tree.expandAll()
        update_selection()

    tree.itemSelectionChanged.connect(select)
    name.returnPressed.connect(rename)
    viewer.selection_changed.connect(update_selection)
    viewer.scene_refreshed.connect(refresh)
    refresh()

    tabs = SidebarTabs()
    tabs.addTab(sidebar_splitter(tree, sidebar_scroll(settings)), "Objects")
    tabs.addTab(table, "Inventory")
    return tabs


class InspectionUI:
    """Install the inspection sidebar beside the viewport."""

    def register(self, registry: ExtensionRegistry) -> None:
        """Register the panel and give its tabs the full dock height.

        Parameters
        ----------
        registry
            The registry supplied by the Viewer.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> InspectionUI().register(registry)
        >>> registry.resolve_layout().left_panel
        'inspection.sidebar'

        """
        panel = Panel("inspection.sidebar", "Inspection", inspection_sidebar, show_title=False)
        registry.add_panel(panel)
        registry.set_layout(WindowLayout(left_panel=panel.id))


scene = Scene("Sidebar template")
assembly = scene.add_group("Assembly")
scene.add(Box(1.4, 1, 1), parent=assembly, name="Base", color="#487DAC")
scene.add(Box(0.8, 0.8, 1.2), parent=assembly, name="Upright", color="#D47652", transformation=Translation.from_vector([1.3, 0, 0.1]))
viewer = Viewer(SceneDocument(scene), extensions=(InspectionUI(),))
viewer.show()
