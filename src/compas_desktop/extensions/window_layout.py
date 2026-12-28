"""Describe the placement of contributed widgets and actions."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

type Sidebar = Literal["left", "right"]
"""The side of the viewport where a sidebar can be placed."""


@dataclass(frozen=True)
class Menu:
    """A menu populated from registered action IDs and submenus.

    Parameters
    ----------
    title
        The user-facing menu label.
    actions
        The entries in menu order, as action IDs, nested menus, or `None` for a divider.

    Examples
    --------
    >>> file_menu = Menu("File", ("viewer.open", None, "viewer.save_as"))
    >>> layout = WindowLayout(menus=(file_menu,))
    >>> tuple(layout.menus[0].action_ids())
    ('viewer.open', 'viewer.save_as')

    """

    title: str
    actions: "tuple[str | Menu | None, ...]"

    def action_ids(self) -> Iterator[str]:
        """Yield the registered action IDs in this menu and its submenus.

        Returns
        -------
        Iterator[str]
            The action IDs in menu traversal order, including those in submenus.

        Examples
        --------
        >>> actions = tuple(Menu("View", ("viewer.fit",)).action_ids())
        >>> actions
        ('viewer.fit',)

        """
        for action in self.actions:
            if isinstance(action, Menu):
                yield from action.action_ids()
            elif action is not None:
                yield action


@dataclass(frozen=True)
class WindowLayout:
    """Place contributions around the central viewport.

    Parameters
    ----------
    title
        The main window title.
    menus
        The menu bar definitions in display order.
    toolbar
        The action IDs to mount on the toolbar, in display order.
    left_panel
        The registered panel ID placed to the left of the viewport.
    right_panel
        The registered panel ID placed to the right of the viewport.
    bottom_panel
        The registered panel ID placed below the viewport, between the sidebars.
    bottom_panel_visible
        Whether to show the bottom panel when the window opens.
    left_sidebar_panels
        Registered panel IDs offered by a vertical switcher. The first opens
        initially. Use this in place of `left_panel`.
    toolbar_visible
        Whether to show the toolbar when the window opens.

    Examples
    --------
    >>> layout = WindowLayout(title="Survey Viewer", toolbar=("app.fit",), left_panel="app.summary")
    >>> layout.title, layout.left_panel
    ('Survey Viewer', 'app.summary')

    """

    title: str = "COMPAS Desktop"
    menus: tuple[Menu, ...] = ()
    toolbar: tuple[str, ...] = ()
    left_panel: str | None = None
    right_panel: str | None = None
    bottom_panel: str | None = None
    bottom_panel_visible: bool = True
    left_sidebar_panels: tuple[str, ...] = ()
    toolbar_visible: bool = True

    def action_ids(self) -> tuple[str, ...]:
        """Return each mounted action ID once, including nested menu actions.

        Returns
        -------
        tuple[str, ...]
            Unique action IDs in mounting order.

        Examples
        --------
        >>> actions = WindowLayout(toolbar=("viewer.fit",)).action_ids()
        >>> actions
        ('viewer.fit',)

        """
        return tuple(dict.fromkeys((*self.toolbar, *(key for menu in self.menus for key in menu.action_ids()))))
