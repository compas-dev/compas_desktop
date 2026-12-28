"""Action callbacks and panel factories contributed by extensions."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable

    from PySide6.QtWidgets import QWidget

    from ..viewer import Viewer


@dataclass(frozen=True)
class Action:
    """A named operation that menus and toolbars can share.

    The viewer calls the callback for its side effects.
    An optional enabled predicate runs after layout setup, before opening a menu,
    and on document, selection, and isolation changes.

    Parameters
    ----------
    id
        The unique namespaced identifier for the contribution.
    title
        The user-facing text for the action.
    run
        The operation invoked with the active Viewer.
    icon
        The resource for an optional action icon.
    enabled
        Optional callback reporting whether the action is available.
    checked
        Optional callback reporting the state of a checkable action.
    shortcut
        Optional viewport shortcut in Qt portable key sequence text. Menus display it beside the title.

    Examples
    --------
    >>> from compas_desktop.extensions import ExtensionRegistry
    >>> from compas_desktop.assets import icon_resource
    >>> registry = ExtensionRegistry()
    >>> registry.add_action(Action("app.fit", "Fit Model", lambda viewer: viewer.fit_scene(), icon_resource("fit")))
    >>> registry.actions["app.fit"].title
    'Fit Model'

    """

    id: str
    title: str
    run: Callable[["Viewer"], object]
    icon: "Traversable | None" = None
    enabled: Callable[["Viewer"], bool] | None = None
    checked: Callable[["Viewer"], bool] | None = None
    shortcut: str | None = None


@dataclass(frozen=True)
class Panel:
    """A named factory for one window panel.

    Parameters
    ----------
    id
        The unique namespaced identifier for the contribution.
    title
        The user-facing text for the dock.
    create
        Factory that receives the Viewer and creates the panel widget.
    show_title
        Show the dock title bar. Hide it when the panel has its own heading or tabs.
    icon
        Optional icon resource for the sidebar switcher.

    Examples
    --------
    >>> from PySide6.QtWidgets import QLabel
    >>> from compas_desktop.extensions import ExtensionRegistry
    >>> registry = ExtensionRegistry()
    >>> registry.add_panel(Panel("app.summary", "Summary", lambda viewer: QLabel(viewer.scene.name)))
    >>> registry.panels["app.summary"].title
    'Summary'

    """

    id: str
    title: str
    create: Callable[["Viewer"], "QWidget"]
    show_title: bool = True
    icon: "Traversable | None" = None
