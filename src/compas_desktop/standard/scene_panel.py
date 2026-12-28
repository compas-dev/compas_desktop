"""The standard Scene tree and its object settings section."""

from functools import partial
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QEvent
from PySide6.QtCore import QItemSelection
from PySide6.QtCore import QItemSelectionModel
from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtCore import Slot
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QAbstractItemView
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QTabWidget
from PySide6.QtWidgets import QTreeWidgetItem
from PySide6.QtWidgets import QWidget

from compas.scene import Group

from ..assets import icon_resource
from ..desktop.icons import svg_icon
from ..editor import MoveObjects
from ..editor import RenameObject
from ..extensions import Panel
from ..sidebar import SidebarTabs
from ..sidebar import SidebarTree
from ..sidebar import sidebar_layout
from ..sidebar import sidebar_scroll
from ..sidebar import sidebar_splitter
from .annotation_panel import AnnotationPanel
from .cut_plane_panel import CutPlanePanel
from .data_panel import DataPanel
from .item_icons import item_icon_name
from .object_settings import ObjectSettings

if TYPE_CHECKING:
    from PySide6.QtGui import QDropEvent
    from PySide6.QtGui import QShowEvent

    from compas.scene import SceneObject

    from ..viewer import Viewer


_ICON_SIZE = 16


class _SceneTree(SidebarTree):
    """Display the Core scene-object hierarchy with geometry icons.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> from compas_desktop.extensions import ExtensionRegistry, WindowLayout
    >>> registry = ExtensionRegistry()
    >>> registry.add_panel(scene_panel())
    >>> registry.set_layout(WindowLayout(right_panel="viewer.scene"))
    >>> registry.resolve_layout().right_panel
    'viewer.scene'

    """

    def __init__(self, viewer: "Viewer", *, allow_reparenting: bool = True) -> None:
        """Create a tree that follows the Viewer scene and selection.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.
        allow_reparenting
            Allow drag and drop to move scene objects.

        Examples
        --------
        >>> tree = _SceneTree(viewer)  # doctest: +SKIP

        """
        super().__init__()
        self._viewer = viewer
        self.setObjectName("viewerSceneTree")
        self._items: dict[UUID, QTreeWidgetItem] = {}
        self._icons: dict[str, QIcon] = {}
        self._hierarchy: tuple[tuple[UUID, UUID], ...] = ()
        self.setHeaderHidden(True)
        self.setIconSize(QSize(_ICON_SIZE, _ICON_SIZE))
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        if allow_reparenting:
            self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
            self.setDefaultDropAction(Qt.DropAction.MoveAction)
            self.setDropIndicatorShown(True)
        self.itemSelectionChanged.connect(self._select)
        self.itemChanged.connect(self._rename)
        viewer.scene_refreshed.connect(self.refresh)
        viewer.selection_changed.connect(self._sync_selection)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Update row names and icons and rebuild rows when the hierarchy changes.

        Examples
        --------
        >>> tree.refresh()  # doctest: +SKIP

        """
        scene = self._viewer.scene
        hierarchy = tuple((node.object_guid, node.parent.object_guid) for node in scene.nodes if node.parent is not None)
        with QSignalBlocker(self):
            if hierarchy != self._hierarchy:
                expanded = {guid: item.isExpanded() for guid, item in self._items.items() if item.childCount()}
                self.clear()
                self._items.clear()
                root = self.invisibleRootItem()
                root_guid = scene.root_node.object_guid
                for guid, parent_guid in hierarchy:
                    parent = root if parent_guid == root_guid else self._items[parent_guid]
                    item = QTreeWidgetItem(parent)
                    flags = item.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled
                    flags &= ~Qt.ItemFlag.ItemIsUserCheckable
                    if not isinstance(scene.object(guid), Group):
                        flags &= ~Qt.ItemFlag.ItemIsDropEnabled
                    item.setFlags(flags)
                    item.setData(0, Qt.ItemDataRole.UserRole, guid)
                    self._items[guid] = item
                for guid, item in self._items.items():
                    if item.childCount():
                        item.setExpanded(expanded.get(guid, True))
                self._hierarchy = hierarchy

            for guid, item in self._items.items():
                occurrence = scene.object(guid)
                item.setText(0, occurrence.name)
                item.setIcon(0, self._scene_icon(occurrence))
        self._sync_selection(reveal=False)

    def dropEvent(self, event: "QDropEvent") -> None:
        """Move the dragged selection in the Core hierarchy through the editor.

        Parameters
        ----------
        event
            The drop event supplied by Qt.

        Examples
        --------
        Drag rows onto an assembly group to move them inside it.

        >>> tree.dropEvent(event)  # doctest: +SKIP

        """
        event.ignore()
        if event.source() is not self:
            return
        target = self.itemAt(event.position().toPoint())
        position = self.dropIndicatorPosition()
        indicator = QAbstractItemView.DropIndicatorPosition
        index = None
        if position == indicator.OnViewport:
            parent = None
        elif target is None:
            return
        elif position == indicator.OnItem:
            parent = target
        else:
            parent = target.parent()
            siblings = parent if parent is not None else self.invisibleRootItem()
            index = siblings.indexOfChild(target) + (position == indicator.BelowItem)
        parent_guid = parent.data(0, Qt.ItemDataRole.UserRole) if parent is not None else None
        if parent_guid is not None and not isinstance(self._viewer.scene.object(parent_guid), Group):
            return
        try:
            moved = self._viewer.editor.execute(MoveObjects(self._viewer.selected_object_guids, parent_guid, index))
        except ValueError:
            return
        if moved:
            self._sync_selection()
            # The editor owns the move and rebuilt the rows. Qt must keep the source rows.
            event.setDropAction(Qt.DropAction.IgnoreAction)
            event.accept()

    def changeEvent(self, event: QEvent) -> None:
        """Refresh the geometry icon colors when the tree palette changes.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Switch the active Viewer to Dark mode to update the tree palette.

        >>> viewer.set_appearance("dark")  # doctest: +SKIP

        """
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self._icons.clear()
            self.refresh()

    def _scene_icon(self, occurrence: "SceneObject") -> QIcon:
        """Use the shared item icon for the bound geometry and current palette.

        Parameters
        ----------
        occurrence
            The Core scene object represented by the row.

        Returns
        -------
        QIcon
            The geometry icon, or an empty icon for a group.

        Examples
        --------
        >>> icon = tree._scene_icon(viewer.scene.objects[0])  # doctest: +SKIP

        """
        if isinstance(occurrence, Group):
            return QIcon()
        name = item_icon_name(occurrence.item)
        if name not in self._icons:
            palette = self.palette()
            self._icons[name] = svg_icon(icon_resource(name), palette.text().color().name(), size=_ICON_SIZE, selected_foreground=palette.highlightedText().color().name())
        return self._icons[name]

    @Slot()
    def _sync_selection(self, *, reveal: bool = True) -> None:
        """Replace the tree selection in one Qt operation and reveal its current row.

        Parameters
        ----------
        reveal
            Whether to bring the first selected tree row into view.

        Examples
        --------
        >>> tree._sync_selection(reveal=False)  # doctest: +SKIP

        """
        selected = self._viewer.selected_object_guids
        current = self._items.get(selected[0]) if selected else None
        rows = QItemSelection()
        for guid in selected:
            item = self._items.get(guid)
            if item is not None:
                index = self.indexFromItem(item)
                rows.select(index, index)
        model = self.selectionModel()
        with QSignalBlocker(self):
            model.select(rows, QItemSelectionModel.SelectionFlag.ClearAndSelect)
            if current is None:
                model.clearCurrentIndex()
            else:
                self.setCurrentItem(current, 0, QItemSelectionModel.SelectionFlag.NoUpdate)
                if reveal:
                    parent = current.parent()
                    while parent is not None:
                        parent.setExpanded(True)
                        parent = parent.parent()
                    self.scrollToItem(current)

    @Slot()
    def _select(self) -> None:
        """Publish the selected tree rows to the Viewer.

        Examples
        --------
        Publish the current Qt selection.

        >>> tree._select()  # doctest: +SKIP

        """
        self._viewer.select_objects(item.data(0, Qt.ItemDataRole.UserRole) for item in self.selectedItems())

    @Slot(QTreeWidgetItem, int)
    def _rename(self, item: QTreeWidgetItem, column: int) -> None:
        """Commit a scene-object name edit through the document editor.

        Parameters
        ----------
        item
            The edited scene-object row.
        column
            The column whose data changed.

        Examples
        --------
        >>> tree.topLevelItem(0).setText(0, "Pier")  # doctest: +SKIP

        """
        if column != 0:
            return
        guid = item.data(0, Qt.ItemDataRole.UserRole)
        self._viewer.editor.execute(RenameObject(guid, item.text(0)))


class _ScenePanel(QWidget):
    """Show the active scene selector, hierarchy, and object settings.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> scene_panel().title
    'Scene'

    """

    def __init__(self, viewer: "Viewer", *, allow_reparenting: bool = True) -> None:
        """Create the scene selector and a resizable split for settings.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.
        allow_reparenting
            Allow drag and drop to move scene objects.

        Examples
        --------
        >>> panel = _ScenePanel(viewer)  # doctest: +SKIP

        """
        super().__init__()
        self._viewer = viewer
        layout = sidebar_layout(self, inset=0)
        self._scene_choices: tuple[tuple[UUID, str], ...] = ()
        self._scene_selector = QComboBox()
        self._scene_selector.setObjectName("viewerActiveScene")
        self._scene_selector.setAccessibleName("Active scene")
        self._scene_selector.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self._scene_selector.activated.connect(self._activate_scene)
        viewer.scene_refreshed.connect(self._refresh_scene_choices)
        self._refresh_scene_choices()
        layout.addWidget(self._scene_selector)
        canvas = QWidget()
        canvas.setObjectName("viewerSettingsCanvas")
        sidebar_layout(canvas).addWidget(ObjectSettings(viewer))
        settings = sidebar_scroll(canvas)
        settings.setObjectName("viewerSettingsScroll")
        self._splitter = sidebar_splitter(_SceneTree(viewer, allow_reparenting=allow_reparenting), settings)
        self._splitter.setObjectName("viewerSceneSplitter")
        layout.addWidget(self._splitter)
        self._split_initialized = False

    @Slot()
    def _refresh_scene_choices(self) -> None:
        """Show the active scene and refresh the choices when the document changes.

        Examples
        --------
        >>> panel._refresh_scene_choices()  # doctest: +SKIP

        """
        choices = tuple((guid, scene.name) for guid, scene in self._viewer.scenes.items())
        with QSignalBlocker(self._scene_selector):
            if choices != self._scene_choices:
                self._scene_choices = choices
                self._scene_selector.clear()
                self._scene_selector.addItems([name for _, name in choices])
            active_guid = self._viewer.scene.guid
            active_index = next(index for index, (guid, _) in enumerate(choices) if guid == active_guid)
            self._scene_selector.setCurrentIndex(active_index)
        self._scene_selector.setVisible(len(choices) > 1)

    @Slot(int)
    def _activate_scene(self, index: int) -> None:
        """Activate the scene chosen from the sidebar list.

        Parameters
        ----------
        index
            The row selected by the user.

        Examples
        --------
        >>> panel._activate_scene(0)  # doctest: +SKIP

        """
        self._viewer.activate_scene(self._scene_choices[index][0])

    def showEvent(self, event: "QShowEvent") -> None:
        """Give settings one-third of the available height on first show.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Qt runs the initial splitter sizing callback.

        >>> panel.show()  # doctest: +SKIP

        """
        super().showEvent(event)
        if not self._split_initialized:
            available = self._splitter.height() - self._splitter.handleWidth()
            settings_height = available // 3
            self._splitter.setSizes([available - settings_height, settings_height])
            self._split_initialized = True


def _sidebar_tabs(viewer: "Viewer", *, include_data: bool, allow_reparenting: bool) -> QTabWidget:
    """Build the stock sidebar tabs for scene and viewport controls.

    Parameters
    ----------
    viewer
        The Viewer supplying the scene and document item store.
    include_data
        Include the document item inventory as a tab.
    allow_reparenting
        Allow drag and drop to move scene objects.

    Returns
    -------
    QTabWidget
        The Scene, Annotations, and Cutting Planes pages, with optional Data.

    Examples
    --------
    >>> tabs = _sidebar_tabs(viewer, include_data=True, allow_reparenting=True)  # doctest: +SKIP
    >>> tabs.tabText(2)  # doctest: +SKIP
    'Annotations'

    """
    tabs = SidebarTabs()
    tabs.setObjectName("viewerSidebarTabs")
    tabs.addTab(_ScenePanel(viewer, allow_reparenting=allow_reparenting), "Scene")
    if include_data:
        tabs.addTab(DataPanel(viewer), "Data")
    annotations = AnnotationPanel(viewer)
    tabs.addTab(annotations, "Annotations")
    tabs.addTab(CutPlanePanel(viewer), "Cutting Planes")
    viewer.annotation_selection_changed.connect(lambda: viewer.selected_annotation_guids and tabs.setCurrentWidget(annotations))
    return tabs


def scene_panel(*, include_data: bool = False, include_tools: bool = False, allow_reparenting: bool = True) -> Panel:
    """Return the stock Scene panel or the tabbed sidebar.

    Parameters
    ----------
    include_data
        Include Data, Annotations, and Cutting Planes beside Scene.
    include_tools
        Include Annotations and Cutting Planes beside Scene.
    allow_reparenting
        Allow drag and drop to move scene objects.

    Returns
    -------
    Panel
        The stock Scene panel contribution.

    Examples
    --------
    >>> from compas_desktop.extensions import ExtensionRegistry
    >>> registry = ExtensionRegistry()
    >>> registry.add_panel(scene_panel())
    >>> registry.panels["viewer.scene"].title
    'Scene'

    """
    tabbed = include_data or include_tools
    factory = partial(_sidebar_tabs, include_data=include_data, allow_reparenting=allow_reparenting) if tabbed else partial(_ScenePanel, allow_reparenting=allow_reparenting)
    return Panel("viewer.scene", "Scene", factory, show_title=not tabbed, icon=icon_resource("geometry_graph"))
