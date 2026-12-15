"""The standard Scene tree and its object settings section."""

from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QEvent
from PySide6.QtCore import QItemSelectionModel
from PySide6.QtCore import QPointF
from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtCore import Slot
from PySide6.QtGui import QIcon
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from PySide6.QtWidgets import QAbstractItemView
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QScrollArea
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QSplitter
from PySide6.QtWidgets import QTabWidget
from PySide6.QtWidgets import QTreeWidget
from PySide6.QtWidgets import QTreeWidgetItem
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from compas.scene import Group

from ..assets import icon_resource
from ..desktop.icons import svg_icon
from ..editor import MoveObjects
from ..editor import RenameObject
from ..extensions import Panel
from .annotation_panel import AnnotationPanel
from .data_panel import DataPanel
from .item_icons import item_icon_name
from .object_settings import ObjectSettings

if TYPE_CHECKING:
    from PySide6.QtCore import QModelIndex
    from PySide6.QtCore import QPersistentModelIndex
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QDropEvent
    from PySide6.QtGui import QShowEvent

    from compas.scene import SceneObject

    from ..viewer import Viewer


_ICON_SIZE = 16


class _SceneTree(QTreeWidget):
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

    def __init__(self, viewer: "Viewer") -> None:
        """Create a tree that follows the Viewer scene and selection.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.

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

    def drawBranches(self, painter: QPainter, rect: "QRect", index: "QModelIndex | QPersistentModelIndex") -> None:
        """Draw a theme-colored disclosure chevron in Qt's branch area.

        Parameters
        ----------
        painter
            The painter supplied by Qt.
        rect
            The indentation area beside the row.
        index
            The model index for the row.

        Examples
        --------
        Qt redraws the chevron after a group is collapsed.

        >>> group_row.setExpanded(False)  # doctest: +SKIP

        """
        if not self.model().hasChildren(index):
            return
        right_to_left = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        half_indent = self.indentation() / 2
        x = rect.left() + half_indent if right_to_left else rect.right() + 1 - half_indent
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(self.palette().text().color(), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.translate(x, rect.y() + rect.height() / 2)
        if self.isExpanded(index):
            painter.rotate(90)
        elif right_to_left:
            painter.rotate(180)
        painter.drawPolyline(QPolygonF([QPointF(-1.75, -3.5), QPointF(1.75, 0), QPointF(-1.75, 3.5)]))
        painter.restore()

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
        """Match the tree's selected rows to the Viewer selection.

        Parameters
        ----------
        reveal
            Whether to bring the first selected tree row into view.

        Examples
        --------
        >>> tree._sync_selection(reveal=False)  # doctest: +SKIP

        """
        selected = set(self._viewer.selected_object_guids)
        guid = self._viewer.selected_object_guid
        current = self._items.get(guid) if guid is not None else None
        with QSignalBlocker(self):
            for guid, item in self._items.items():
                item.setSelected(guid in selected)
            if current is None:
                self.selectionModel().clearCurrentIndex()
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
    """Place the Scene tree and object settings together in the sidebar.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> scene_panel().title
    'Scene'

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Create a resizable split with an inset around Object Settings.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.

        Examples
        --------
        >>> panel = _ScenePanel(viewer)  # doctest: +SKIP

        """
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._splitter = QSplitter(Qt.Orientation.Vertical)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.addWidget(_SceneTree(viewer))

        settings = QScrollArea()
        settings.setObjectName("viewerSettingsScroll")
        settings.setFrameShape(QFrame.Shape.NoFrame)
        settings.setWidgetResizable(True)
        settings.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        canvas = QWidget()
        canvas.setObjectName("viewerSettingsCanvas")
        canvas_layout = QVBoxLayout(canvas)
        canvas_layout.setContentsMargins(8, 8, 8, 8)
        canvas_layout.addWidget(ObjectSettings(viewer))
        settings.setWidget(canvas)
        self._splitter.addWidget(settings)
        layout.addWidget(self._splitter)
        self._split_initialized = False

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


def _sidebar_tabs(viewer: "Viewer") -> QTabWidget:
    """Build the tabbed sidebar with an Annotations placeholder.

    Parameters
    ----------
    viewer
        The Viewer supplying the scene and document item store.

    Returns
    -------
    QTabWidget
        The Scene, Data, and Annotations pages, with Scene shown initially.

    Examples
    --------
    >>> tabs = _sidebar_tabs(viewer)  # doctest: +SKIP
    >>> tabs.tabText(2)  # doctest: +SKIP
    'Annotations'

    """
    tabs = QTabWidget()
    tabs.setObjectName("viewerSidebarTabs")
    tabs.setDocumentMode(True)
    tabs.tabBar().setDrawBase(False)
    tabs.addTab(_ScenePanel(viewer), "Scene")
    tabs.addTab(DataPanel(viewer), "Data")
    annotations = AnnotationPanel(viewer)
    tabs.addTab(annotations, "Annotations")
    viewer.annotation_selection_changed.connect(lambda: viewer.selected_annotation_guids and tabs.setCurrentWidget(annotations))
    return tabs


def scene_panel(*, include_data: bool = False) -> Panel:
    """Return the stock Scene panel or the tabbed sidebar.

    Parameters
    ----------
    include_data
        Include Data and Annotations beside Scene.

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
    return Panel("viewer.scene", "Scene", _sidebar_tabs if include_data else _ScenePanel)
