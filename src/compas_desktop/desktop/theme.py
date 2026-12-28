"""Apply Viewer colors to Qt controls and resolve the system appearance."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QFont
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
            width: {theme.sidebar_divider_width}px;
            height: {theme.sidebar_divider_width}px;
            background: {theme.divider};
        }}
        QMainWindow::separator:hover {{
            background: {theme.accent};
        }}
    """


def sidebar_style(theme: Theme, font: QFont) -> str:
    """Paint the sidebar tabs, settings surfaces, and editing controls.

    Parameters
    ----------
    theme
        The resolved Viewer theme.
    font
        The window font whose size is shared across sidebar controls.

    Returns
    -------
    str
        Qt stylesheet rules scoped to a sidebar dock and its contents.

    Examples
    --------
    >>> "QLineEdit:focus" in sidebar_style(LIGHT_THEME, QFont("Sans Serif", 12))
    True

    """
    # Native Qt styles can use different default sizes for lists and trees.
    font_size = f"{font.pixelSize()}px" if font.pixelSize() > 0 else f"{font.pointSizeF():g}pt"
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
            font-size: {font_size};
        }}
        QDockWidget > QWidget, QWidget#viewerAnnotations, QWidget#viewerCuttingPlanes,
        QScrollArea, QComboBox {{
            background-color: {theme.panel};
        }}
        QWidget[sidebarSettings="true"], QWidget#viewerObjectSettings,
        QWidget#viewerAnnotationSettings, QTextBrowser#viewerDataDetails {{
            background-color: {theme.sidebar_settings or theme.panel};
        }}
        QTabWidget[sidebarTabs="true"], QTabWidget[sidebarTabs="true"] QTabBar {{
            background-color: {theme.window};
        }}
        QTabWidget[sidebarTabs="true"]::pane {{
            border: 0;
            background-color: {theme.panel};
        }}
        QTabWidget[sidebarTabs="true"] QTabBar::tab {{
            background: {theme.window};
            color: {theme.text};
            border-bottom: 2px solid {theme.divider};
            padding: 6px 8px;
        }}
        QTabWidget[sidebarTabs="true"] QTabBar::tab:selected {{
            background: {theme.panel};
            border-bottom-color: {theme.accent};
        }}
        QTabWidget[sidebarTabs="true"] QTabBar QToolButton {{
            background-color: {theme.window};
            color: {theme.text};
            border: 0;
        }}
        {table_style(theme)}
        {button_style(theme)}
        QTextBrowser#viewerDataDetails {{
            selection-background-color: {theme.accent};
            selection-color: {theme.accent_text};
        }}
        QSplitter {{
            qproperty-handleWidth: {theme.sidebar_divider_width};
        }}
        QSplitter::handle {{
            background-color: {theme.divider};
        }}
        QSplitter::handle:hover {{
            background-color: {theme.accent};
        }}
        QTreeView, QListView {{
            background-color: {theme.sidebar_tree or theme.panel};
            color: {theme.text};
            selection-background-color: {theme.accent};
            selection-color: {theme.accent_text};
        }}
        {settings_field_style(theme)}
        QGroupBox {{
            background-color: {theme.sidebar_group or theme.panel};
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


def button_style(theme: Theme, *, scope: str = "") -> str:
    """Use the Viewer palette for buttons and their interaction states.

    Parameters
    ----------
    theme
        The resolved Viewer theme.
    scope
        Optional parent selector that limits the rules to its descendants.

    Returns
    -------
    str
        {prefix}Qt stylesheet rules for buttons in panels and dialogs.

    Examples
    --------
    >>> "QPushButton:disabled" in button_style(LIGHT_THEME)
    True

    """
    prefix = f"{scope} " if scope else ""
    return f"""
        {prefix}QPushButton {{
            background-color: {theme.sidebar_button or theme.window};
            color: {theme.text};
            border: 1px solid {theme.divider};
            border-radius: 4px;
            padding: 4px 10px;
        }}
        {prefix}QPushButton:hover:enabled,
        {prefix}QPushButton:focus:enabled {{
            border-color: {theme.accent};
        }}
        {prefix}QPushButton:pressed:enabled {{
            background-color: {theme.accent};
            color: {theme.accent_text};
        }}
        {prefix}QPushButton:disabled {{
            color: {theme.divider};
        }}
    """


def table_style(theme: Theme, *, scope: str = "") -> str:
    """Apply shared surfaces and selection colors to tables and headers.

    Parameters
    ----------
    theme
        The resolved Viewer theme.
    scope
        Optional parent selector that limits the rules to its descendants.

    Returns
    -------
    str
        {prefix}Qt stylesheet rules for tables and item view headers.

    Examples
    --------
    >>> "QHeaderView::section" in table_style(LIGHT_THEME)
    True

    """
    prefix = f"{scope} " if scope else ""
    return f"""
        {prefix}QTableView {{
            background-color: {theme.panel};
            alternate-background-color: {theme.window};
            color: {theme.text};
            border: 0;
            selection-background-color: {theme.accent};
            selection-color: {theme.accent_text};
        }}
        {prefix}QHeaderView {{
            background-color: {theme.sidebar_header or theme.window};
        }}
        {prefix}QHeaderView::section {{
            background-color: {theme.sidebar_header or theme.window};
            color: {theme.text};
            border: 0;
            padding: 4px;
        }}
    """


def settings_field_style(theme: Theme, *, scope: str = "") -> str:
    """Use the Viewer palette for settings fields and their dropdown lists.

    Parameters
    ----------
    theme
        The resolved Viewer theme.
    scope
        Optional parent selector that limits the rules to its descendants.

    Returns
    -------
    str
        {prefix}Qt stylesheet rules shared by sidebar and dialog fields.

    Examples
    --------
    >>> LIGHT_THEME.window in settings_field_style(LIGHT_THEME)
    True

    """
    prefix = f"{scope} " if scope else ""
    return f"""
        {prefix}QLabel, {prefix}QCheckBox, {prefix}QComboBox {{
            color: {theme.text};
        }}
        {prefix}QComboBox {{
            combobox-popup: 0;
        }}
        {prefix}QComboBox QAbstractItemView {{
            background-color: {theme.panel};
            color: {theme.text};
            selection-background-color: {theme.accent};
            selection-color: {theme.accent_text};
            border: 1px solid {theme.divider};
        }}
        {prefix}QLineEdit, {prefix}QAbstractSpinBox {{
            background-color: {theme.window};
            color: {theme.text};
            border: 1px solid {theme.divider};
            border-radius: 4px;
            padding: 2px 5px;
        }}
        {prefix}QLineEdit:focus, {prefix}QAbstractSpinBox:focus {{
            border-color: {theme.accent};
        }}
        {prefix}QAbstractSpinBox {{
            padding: 2px;
        }}
        {prefix}QAbstractSpinBox QLineEdit {{
            background-color: {theme.window};
            color: {theme.text};
            border: 0;
            padding: 0;
        }}
    """


def dialog_style(theme: Theme) -> str:
    """Style dialogs that belong to the Viewer window.

    Parameters
    ----------
    theme
        The resolved Viewer theme.

    Returns
    -------
    str
        Qt stylesheet rules scoped to dialog surfaces and controls.

    Examples
    --------
    >>> "QDialog QPushButton" in dialog_style(DARK_THEME)
    True

    """
    return f"""
        QDialog {{
            background-color: {theme.window};
            color: {theme.text};
        }}
        QDialog QPlainTextEdit, QDialog QTextEdit, QDialog QAbstractItemView {{
            background-color: {theme.panel};
            color: {theme.text};
            selection-background-color: {theme.accent};
            selection-color: {theme.accent_text};
        }}
        QDialog QPlainTextEdit, QDialog QTextEdit {{
            border: 1px solid {theme.divider};
        }}
        QDialog QComboBox {{
            background-color: {theme.panel};
        }}
        {settings_field_style(theme, scope="QDialog")}
        {table_style(theme, scope="QDialog")}
        {button_style(theme, scope="QDialog")}
        QDialog QPushButton:default:enabled {{
            border-color: {theme.accent};
        }}
    """


def muted_sidebar_icon_color(theme: Theme) -> str:
    """Soften an inactive sidebar icon against the rail background.

    Parameters
    ----------
    theme
        The current Viewer theme.

    Returns
    -------
    str
        The muted icon color as a hexadecimal string.

    Examples
    --------
    >>> muted_sidebar_icon_color(LIGHT_THEME) != LIGHT_THEME.text
    True

    """
    text = QColor(theme.text)
    surface = QColor(theme.window)
    return QColor.fromRgbF(
        0.62 * text.redF() + 0.38 * surface.redF(),
        0.62 * text.greenF() + 0.38 * surface.greenF(),
        0.62 * text.blueF() + 0.38 * surface.blueF(),
    ).name()


def toolbar_style(theme: Theme) -> str:
    """Style the Viewer toolbar and sidebar switcher beneath their themed icons.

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
        QToolBar#viewerSidebarRail {{
            background: {theme.window};
            border: 0;
            border-right: 1px solid {theme.divider};
            padding-top: 3px;
            spacing: 2px;
        }}
        QToolBar#viewerSidebarRail QToolButton {{
            background: transparent;
            border: 1px solid transparent;
            padding: 8px;
        }}
        QToolBar#viewerSidebarRail QToolButton:hover {{
            background: {theme.panel};
        }}
        QToolBar#viewerSidebarRail QToolButton:focus {{
            border-color: {theme.divider};
        }}
    """
