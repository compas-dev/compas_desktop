"""Build a Qt window from registered contributions and a layout."""

from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent
from PySide6.QtCore import QObject
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtCore import Signal
from PySide6.QtCore import Slot
from PySide6.QtGui import QAction
from PySide6.QtGui import QCloseEvent
from PySide6.QtGui import QKeySequence
from PySide6.QtGui import QShortcut
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QColorDialog
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDockWidget
from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QMainWindow
from PySide6.QtWidgets import QMenu
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QTabWidget
from PySide6.QtWidgets import QToolBar
from PySide6.QtWidgets import QWidget

from ..extensions import ExtensionRegistry
from ..extensions import Menu
from ..extensions import Sidebar
from ..extensions import WindowLayout
from ..theme import Appearance
from .icons import svg_icon
from .theme import dialog_style
from .theme import dock_separator_style
from .theme import resolve_theme
from .theme import sidebar_style
from .theme import toolbar_style
from .theme import window_palette

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable

    from ..config import WindowConfig
    from ..viewer import Viewer
    from .pygfx_viewport import PyGfxViewport
    from .viewport import Viewport


class ViewerWindow(QMainWindow):
    """Host the viewport and contributions belonging to one Viewer.

    Use `Viewer.window` to get the window created for the active document.

    Parameters
    ----------
    viewport
        The viewport for this operation.
    title
        The visible title.
    config
        The configuration supplied at construction.
    appearance
        The system, light, or dark appearance mode.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> from compas_desktop import SceneDocument, Viewer
    >>> viewer = Viewer(SceneDocument(Scene(context="ViewerPrototype")), extensions=[])
    >>> isinstance(viewer.window, ViewerWindow)
    True

    """

    scene_refreshed = Signal()
    selection_changed = Signal()
    item_selection_changed = Signal()
    annotation_selection_changed = Signal()
    viewport_selection_cleared = Signal()
    isolation_changed = Signal()
    render_mode_changed = Signal()
    cut_plane_changed = Signal()
    shown = Signal()
    closing = Signal()

    def __init__(self, viewport: "Viewport | PyGfxViewport", title: str, config: "WindowConfig", appearance: Appearance) -> None:
        """Host the viewport and allow Escape to clear measurements across the window.

        Parameters
        ----------
        viewport
            The viewport for this operation.
        title
            The visible title.
        config
            The initial window size.
        appearance
            The system, light, or dark appearance mode.

        Examples
        --------
        >>> window = ViewerWindow(viewport, "Survey", WindowConfig(), "system")  # doctest: +SKIP

        """
        super().__init__()
        self._viewport = viewport
        self._appearance: Appearance = appearance
        self._sidebars: dict[Sidebar, QDockWidget] = {}
        self._panels: dict[str, QDockWidget] = {}
        self._toolbar: QToolBar | None = None
        self._action_icons: list[tuple[QAction, Traversable]] = []
        self.setCentralWidget(viewport)
        clear_distance = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        clear_distance.setEnabled(False)
        clear_distance.activated.connect(viewport.cancel_distance_measurement)
        viewport.distance_measurement_changed.connect(lambda: clear_distance.setEnabled(viewport.is_measuring_distance))
        self.setWindowTitle(title)
        self.resize(config.width, config.height)
        style_hints = QApplication.styleHints()
        self._apply_theme(style_hints.colorScheme())
        style_hints.colorSchemeChanged.connect(self._system_theme_changed)
        if application := QApplication.instance():
            application.installEventFilter(self)

    @property
    def appearance(self) -> Appearance:
        """The selected system, light, or dark appearance.

        Returns
        -------
        Appearance
            The selected system, light, or dark appearance.

        Examples
        --------
        >>> window.appearance  # doctest: +SKIP

        """
        return self._appearance

    def set_appearance(self, appearance: Appearance) -> None:
        """Apply the appearance to the window and viewport.

        Parameters
        ----------
        appearance
            The system, light, or dark appearance mode.

        Examples
        --------
        >>> window.set_appearance("dark")  # doctest: +SKIP

        """
        self._appearance = appearance
        self._apply_theme(QApplication.styleHints().colorScheme())

    def has_sidebar(self, side: Sidebar) -> bool:
        """Whether the layout provides a panel on this side.

        Parameters
        ----------
        side
            The left or right side of the viewport.

        Returns
        -------
        bool
            True when a panel is mounted on the given side.

        Examples
        --------
        >>> has_scene_panel = window.has_sidebar("right")  # doctest: +SKIP

        """
        return side in self._sidebars

    def toggle_sidebar(self, side: Sidebar) -> None:
        """Toggle the panel assigned to this side by the layout.

        Parameters
        ----------
        side
            The left or right side of the viewport.

        Examples
        --------
        >>> window.toggle_sidebar("right")  # doctest: +SKIP

        """
        if dock := self._sidebars.get(side):
            dock.setVisible(dock.isHidden())

    def panel_dock(self, panel_id: str) -> QDockWidget | None:
        """Find the dock that hosts a panel in the current layout.

        Parameters
        ----------
        panel_id
            The panel's registered identifier.

        Returns
        -------
        QDockWidget | None
            The dock if the layout mounts the panel.

        Examples
        --------
        >>> dock = window.panel_dock("viewer.console")  # doctest: +SKIP

        """
        return self._panels.get(panel_id)

    def build_layout(self, viewer: "Viewer", registry: ExtensionRegistry, layout: WindowLayout) -> None:
        """Mount the menus, toolbar, and panels around the viewport.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.
        registry
            The registry for the current Viewer.
        layout
            The window layout that places registered contributions.

        Examples
        --------
        >>> window.build_layout(viewer, registry, registry.resolve_layout())  # doctest: +SKIP

        """
        actions: dict[str, QAction] = {}
        for key in layout.action_ids():
            definition = registry.actions[key]
            action = QAction(definition.title, self)
            action.setCheckable(definition.checked is not None)
            action.triggered.connect(partial(viewer.run_action, key))
            if definition.shortcut:
                action.setShortcut(QKeySequence(definition.shortcut, QKeySequence.SequenceFormat.PortableText))
                action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
                self._viewport.addAction(action)
            actions[key] = action
            if definition.icon is not None:
                self._action_icons.append((action, definition.icon))
                action.setIconVisibleInMenu(True)
        for definition in layout.menus:
            self._populate_menu(self.menuBar().addMenu(definition.title), definition, actions)
        if layout.toolbar:
            toolbar = self.addToolBar("Tools")
            toolbar.setObjectName("viewerTools")
            toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            toolbar.setIconSize(QSize(20, 20))
            for key in layout.toolbar:
                toolbar.addAction(actions[key])
            self._toolbar = toolbar
        panel_placements: tuple[tuple[Sidebar | None, str | None, Qt.DockWidgetArea], ...] = (
            ("left", layout.left_panel, Qt.DockWidgetArea.LeftDockWidgetArea),
            ("right", layout.right_panel, Qt.DockWidgetArea.RightDockWidgetArea),
            (None, layout.bottom_panel, Qt.DockWidgetArea.BottomDockWidgetArea),
        )
        for side, panel_id, area in panel_placements:
            if panel_id is not None:
                panel = registry.panels[panel_id]
                dock = QDockWidget(panel.title, self)
                dock.setObjectName(panel_id)
                widget = panel.create(viewer)
                if panel_id in ("viewer.scene", "viewer.console"):
                    controls = QDockWidget.DockWidgetFeature.DockWidgetClosable | QDockWidget.DockWidgetFeature.DockWidgetFloatable
                    dock.setFeatures(dock.features() & ~controls)
                if panel_id == "viewer.scene" and isinstance(widget, QTabWidget):
                    title = QWidget(dock)
                    title.setFixedHeight(0)
                    dock.setTitleBarWidget(title)
                dock.setWidget(widget)
                dock.setAllowedAreas(area)
                self.addDockWidget(area, dock)
                self._panels[panel_id] = dock
                if side is None:
                    self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.LeftDockWidgetArea)
                    self.setCorner(Qt.Corner.BottomRightCorner, Qt.DockWidgetArea.RightDockWidgetArea)
                    self.resizeDocks([dock], [160], Qt.Orientation.Vertical)
                    dock.setVisible(layout.bottom_panel_visible)
                else:
                    self._sidebars[side] = dock

        def update_actions() -> None:
            """Synchronize action availability and checkmarks with Viewer state.

            Examples
            --------
            Refresh action state after mounting controls.

            >>> update_actions()  # doctest: +SKIP

            """
            for key, action in actions.items():
                definition = registry.actions[key]
                if enabled := definition.enabled:
                    action.setEnabled(enabled(viewer))
                if checked := definition.checked:
                    action.setChecked(checked(viewer))

        for action in actions.values():
            if action.isCheckable():
                action.triggered.connect(update_actions)
        if layout.menus:
            for menu in self.menuBar().findChildren(QMenu):
                menu.aboutToShow.connect(update_actions)
        self.scene_refreshed.connect(update_actions)
        self.selection_changed.connect(update_actions)
        self.item_selection_changed.connect(update_actions)
        self.annotation_selection_changed.connect(update_actions)
        self.isolation_changed.connect(update_actions)
        self.render_mode_changed.connect(update_actions)
        self.cut_plane_changed.connect(update_actions)
        self._viewport.distance_measurement_changed.connect(update_actions)
        for dock in self._panels.values():
            dock.visibilityChanged.connect(update_actions)
        update_actions()

        self._apply_theme(QApplication.styleHints().colorScheme())

    def _populate_menu(self, menu: QMenu, definition: Menu, actions: dict[str, QAction]) -> None:
        """Mount actions, dividers, and submenus in the specified order.

        Parameters
        ----------
        menu
            The Qt menu to populate.
        definition
            The menu definition to mount.
        actions
            Shared Qt actions indexed by registered ID.

        Examples
        --------
        >>> window._populate_menu(menu, Menu("View", ("viewer.fit",)), actions)  # doctest: +SKIP

        """
        for item in definition.actions:
            if item is None:
                menu.addSeparator()
            elif isinstance(item, Menu):
                self._populate_menu(menu.addMenu(item.title), item, actions)
            else:
                menu.addAction(actions[item])

    @Slot(Qt.ColorScheme)
    def _system_theme_changed(self, scheme: Qt.ColorScheme) -> None:
        """Refresh colors when the system theme changes and the window follows it.

        Parameters
        ----------
        scheme
            The system color scheme reported by Qt.

        Examples
        --------
        >>> QApplication.styleHints().colorSchemeChanged.connect(window._system_theme_changed)  # doctest: +SKIP

        """
        if self._appearance == "system":
            self._apply_theme(scheme)

    def _apply_theme(self, scheme: Qt.ColorScheme) -> None:
        """Apply the resolved theme to the window, toolbar, and viewport.

        Parameters
        ----------
        scheme
            The system color scheme reported by Qt.

        Examples
        --------
        >>> window._apply_theme(QApplication.styleHints().colorScheme())  # doctest: +SKIP

        """
        theme = resolve_theme(self._appearance, scheme)
        separators = dock_separator_style(theme) if self._panels else ""
        self.setStyleSheet(separators + dialog_style(theme))
        for dock in self._sidebars.values():
            dock.setStyleSheet(sidebar_style(theme))
        if self._toolbar is not None:
            self._toolbar.setStyleSheet(toolbar_style(theme))
        self.setPalette(window_palette(theme))
        self._viewport.set_theme(theme)
        for action, source in self._action_icons:
            action.setIcon(svg_icon(source, theme.text))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Prepare viewer-owned dialogs before Qt opens them.

        Parameters
        ----------
        watched
            The object receiving the Qt event.
        event
            The event that Qt is about to deliver.

        Returns
        -------
        bool
            Whether Qt should consider the event handled.

        Examples
        --------
        A dialog parented to the viewer inherits its appearance when opened.

        >>> QDialog(window).open()  # doctest: +SKIP

        """
        if event.type() == QEvent.Type.Polish and isinstance(watched, QDialog):
            owner = watched.parentWidget()
            while owner is not None and not isinstance(owner, ViewerWindow):
                owner = owner.parentWidget()
            if owner is self:
                watched.setAttribute(Qt.WidgetAttribute.WA_WindowPropagation)
                # Native pickers use the system appearance. At polish Qt can
                # still choose its widget implementation for this dialog.
                if isinstance(watched, QFileDialog):
                    watched.setOption(QFileDialog.Option.DontUseNativeDialog)
                elif isinstance(watched, QColorDialog):
                    watched.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog)
                elif isinstance(watched, QMessageBox):
                    watched.setOption(QMessageBox.Option.DontUseNativeDialog)
        return super().eventFilter(watched, event)

    def showEvent(self, event: QShowEvent) -> None:
        """Notify Viewer timers when Qt shows the window.

        Parameters
        ----------
        event
            The show event provided by Qt.

        Examples
        --------
        >>> window.show()  # doctest: +SKIP

        """
        super().showEvent(event)
        if application := QApplication.instance():
            application.installEventFilter(self)
        self.shown.emit()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Finish Viewer timers and release viewport resources before closing.

        Parameters
        ----------
        event
            The close event provided by Qt.

        Examples
        --------
        Qt invokes closeEvent before destroying the viewport.

        >>> window.close()  # doctest: +SKIP

        """
        if application := QApplication.instance():
            application.removeEventFilter(self)
        self.closing.emit()
        self._viewport.release_renderer()
        super().closeEvent(event)
