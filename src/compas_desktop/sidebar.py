"""Layout and widget templates for application sidebars."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QScrollArea
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QSplitter
from PySide6.QtWidgets import QTabWidget
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from .desktop.sidebar_tree import SidebarTree

__all__ = ["SidebarTabs", "SidebarTree", "sidebar_layout", "sidebar_scroll", "sidebar_splitter"]


class SidebarTabs(QTabWidget):
    """Provide themed tabs with scrollable, unabbreviated labels.

    Parameters
    ----------
    parent
        Optional Qt parent for this tab widget.

    Examples
    --------
    >>> tabs = SidebarTabs()  # doctest: +SKIP
    >>> tabs.addTab(SidebarTree(), "Objects")  # doctest: +SKIP
    0

    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Configure the tab strip for use in a Viewer sidebar."""
        super().__init__(parent)
        self.setProperty("sidebarTabs", True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setUsesScrollButtons(True)
        self.setElideMode(Qt.TextElideMode.ElideNone)
        bar = self.tabBar()
        bar.setDrawBase(False)
        bar.setExpanding(False)
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)


def sidebar_layout(widget: QWidget, *, inset: int = 8) -> QVBoxLayout:
    """Lay out sidebar labels, forms, groups, and actions vertically.

    Parameters
    ----------
    widget
        The container that receives the layout.
    inset
        Space in logical pixels between the contents and the container edges.
        Use zero to place a tree or splitter flush with its container.

    Returns
    -------
    QVBoxLayout
        The installed layout, with standard spacing between widgets.

    Examples
    --------
    >>> layout = sidebar_layout(QWidget())  # doctest: +SKIP

    """
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(inset, inset, inset, inset)
    layout.setSpacing(6)
    return layout


def sidebar_scroll(content: QWidget) -> QScrollArea:
    """Place a settings or focus widget in a frame-free, themed scroll area.

    Parameters
    ----------
    content
        The widget that can scroll vertically when space is limited.

    Returns
    -------
    QScrollArea
        The scroll area containing the resizable content.

    Examples
    --------
    >>> scroll = sidebar_scroll(QWidget())  # doctest: +SKIP

    """
    scroll = QScrollArea()
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidgetResizable(True)
    scroll.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
    scroll.setProperty("sidebarSettings", True)
    content.setProperty("sidebarSettings", True)
    content.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    scroll.setWidget(content)
    return scroll


def sidebar_splitter(browser: QWidget, focus: QWidget) -> QSplitter:
    """Stack a browser above a focus pane using the standard two-to-one balance.

    Parameters
    ----------
    browser
        The tree, table, or other browsing widget.
    focus
        The widget with properties or actions for the current selection.

    Returns
    -------
    QSplitter
        A resizable vertical split that keeps both panes available.

    Examples
    --------
    >>> split = sidebar_splitter(SidebarTree(), QWidget())  # doctest: +SKIP

    """
    splitter = QSplitter(Qt.Orientation.Vertical)
    splitter.setChildrenCollapsible(False)
    splitter.addWidget(browser)
    splitter.addWidget(focus)
    splitter.setStretchFactor(0, 2)
    splitter.setStretchFactor(1, 1)
    return splitter
