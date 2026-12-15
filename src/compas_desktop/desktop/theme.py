"""Apply Viewer colors to Qt controls and resolve the system appearance."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QPalette

from ..theme import DARK_THEME
from ..theme import LIGHT_THEME
from ..theme import Appearance
from ..theme import Theme


def resolve_theme(appearance: Appearance, scheme: Qt.ColorScheme) -> Theme:
    """Choose the configured theme or use the Qt system scheme.

    Parameters
    ----------
    appearance
        The system, light, or dark appearance mode.
    scheme
        The system color scheme reported by Qt.

    Returns
    -------
    Theme
        The palette for the configured appearance.

    Examples
    --------
    >>> resolve_theme("dark", Qt.ColorScheme.Light) is DARK_THEME
    True

    """
    dark = appearance == "dark" or (appearance == "system" and scheme == Qt.ColorScheme.Dark)
    return DARK_THEME if dark else LIGHT_THEME


def window_palette(theme: Theme) -> QPalette:
    """Create the palette for a single Viewer window and its children.

    Parameters
    ----------
    theme
        The resolved Viewer theme.

    Returns
    -------
    QPalette
        The resolved palette for Qt widgets.

    Examples
    --------
    >>> palette = window_palette(LIGHT_THEME)
    >>> palette.color(QPalette.ColorRole.Window) == QColor(LIGHT_THEME.window)
    True

    """
    palette = QPalette()
    for role, color in (
        (QPalette.ColorRole.Window, theme.window),
        (QPalette.ColorRole.Base, theme.panel),
        (QPalette.ColorRole.AlternateBase, theme.window),
        (QPalette.ColorRole.Button, theme.window),
        (QPalette.ColorRole.WindowText, theme.text),
        (QPalette.ColorRole.Text, theme.text),
        (QPalette.ColorRole.ButtonText, theme.text),
        (QPalette.ColorRole.Highlight, theme.accent),
        (QPalette.ColorRole.HighlightedText, theme.accent_text),
        (QPalette.ColorRole.ToolTipBase, theme.panel),
        (QPalette.ColorRole.ToolTipText, theme.text),
    ):
        palette.setColor(role, QColor(color))
    return palette


def dock_separator_style(theme: Theme) -> str:
    """Give Qt's sidebar resize handle a visible hit area and hover state.

    Parameters
    ----------
    theme
        The resolved Viewer theme.

    Returns
    -------
    str
        Qt stylesheet rules for the sidebar resize handle.

    Examples
    --------
    >>> "QMainWindow::separator:hover" in dock_separator_style(LIGHT_THEME)
    True

    """
    return f"""
        QMainWindow::separator {{
            width: 7px;
            height: 7px;
            background: {theme.divider};
        }}
        QMainWindow::separator:hover {{
            background: {theme.accent};
        }}
    """


def sidebar_style(theme: Theme) -> str:
    """Paint the sidebar tabs, settings surfaces, and editing controls.

    Parameters
    ----------
    theme
        The resolved Viewer theme.

    Returns
    -------
    str
        Qt stylesheet rules scoped to a sidebar dock and its contents.

    Examples
    --------
    >>> "QLineEdit:focus" in sidebar_style(LIGHT_THEME)
    True

    """
    return f"""
        QDockWidget {{
            background-color: {theme.window};
        }}
        QDockWidget::title {{
            background-color: {theme.window};
            color: {theme.text};
        }}
        QDockWidget QWidget {{
            color: {theme.text};
        }}
        QDockWidget > QWidget, QWidget#viewerAnnotations,
        QTreeView, QScrollArea, QGroupBox, QComboBox {{
            background-color: {theme.panel};
        }}
        QTreeWidget#viewerSceneTree, QTreeWidget#viewerAnnotationTree {{
            background-color: {theme.sidebar_tree or theme.panel};
        }}
        QScrollArea#viewerSettingsScroll, QWidget#viewerSettingsCanvas,
        QWidget#viewerObjectSettings, QWidget#viewerAnnotationSettings,
        QWidget#viewerSettingsCanvas QGroupBox {{
            background-color: {theme.sidebar_settings or theme.panel};
        }}
        QTabWidget#viewerSidebarTabs {{
            background-color: {theme.window};
        }}
        QTabWidget#viewerSidebarTabs::pane {{
            border: 0;
            background-color: {theme.panel};
        }}
        QTabWidget#viewerSidebarTabs QTabBar::tab {{
            background: {theme.window};
            color: {theme.text};
            border-bottom: 2px solid {theme.divider};
            padding: 6px 15px;
        }}
        QTabWidget#viewerSidebarTabs QTabBar::tab:selected {{
            background: {theme.panel};
            border-bottom-color: {theme.accent};
        }}
        QTableWidget#viewerDataTable {{
            background-color: {theme.panel};
            border: 0;
            selection-background-color: {theme.accent};
            selection-color: {theme.accent_text};
        }}
        QTableWidget#viewerDataTable QHeaderView::section,
        QTreeWidget#viewerAnnotationTree QHeaderView::section {{
            background-color: {theme.window};
            color: {theme.text};
            border: 0;
            padding: 4px;
        }}
        QPushButton#viewerAddToScene {{
            background-color: {theme.window};
            border: 1px solid {theme.divider};
            border-radius: 4px;
            padding: 4px 10px;
        }}
        QPushButton#viewerAddToScene:hover:enabled,
        QPushButton#viewerAddToScene:focus:enabled {{
            border-color: {theme.accent};
        }}
        QPushButton#viewerAddToScene:pressed:enabled {{
            background-color: {theme.accent};
            color: {theme.accent_text};
        }}
        QPushButton#viewerAddToScene:disabled {{
            color: {theme.divider};
        }}
        QTextBrowser#viewerDataDetails {{
            background-color: {theme.panel};
            selection-background-color: {theme.accent};
            selection-color: {theme.accent_text};
        }}
        QSplitter#viewerDataSplitter::handle:vertical,
        QSplitter#viewerAnnotationSplitter::handle:vertical {{
            background-color: {theme.divider};
        }}
        QSplitter#viewerDataSplitter::handle:vertical:hover,
        QSplitter#viewerAnnotationSplitter::handle:vertical:hover {{
            background-color: {theme.accent};
        }}
        QLineEdit {{
            background-color: {theme.window};
            border: 1px solid {theme.divider};
            border-radius: 4px;
            padding: 2px 5px;
        }}
        QLineEdit:focus {{
            border-color: {theme.accent};
        }}
        QTreeView {{
            selection-background-color: {theme.accent};
            selection-color: {theme.accent_text};
        }}
        QGroupBox {{
            border: 1px solid {theme.divider};
            border-radius: 4px;
            margin-top: 0.7em;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 6px;
            padding: 0 3px;
        }}
    """


def toolbar_style(theme: Theme) -> str:
    """Use the Viewer theme for the toolbar surface under its tinted icons.

    Parameters
    ----------
    theme
        The resolved Viewer theme.

    Returns
    -------
    str
        Qt stylesheet rules for the Viewer toolbar and its controls.

    Examples
    --------
    >>> DARK_THEME.window in toolbar_style(DARK_THEME)
    True

    """
    return f"""
        QToolBar#viewerTools {{
            background: {theme.window};
            border: 0;
            border-bottom: 1px solid {theme.divider};
        }}
        QToolBar#viewerTools QToolButton {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 4px;
        }}
        QToolBar#viewerTools QToolButton:hover:enabled,
        QToolBar#viewerTools QToolButton:pressed:enabled {{
            background: {theme.panel};
            border-color: {theme.divider};
        }}
    """
