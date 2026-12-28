"""Collect and resolve the contributions for one Viewer."""

from .contributions import Action
from .contributions import Panel
from .window_layout import WindowLayout


class ExtensionRegistry:
    """Collect the contributions for one Viewer before constructing its UI.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> registry.add_action(Action("app.fit", "Fit Model", lambda viewer: viewer.fit_scene()))
    >>> registry.set_layout(WindowLayout(toolbar=("app.fit",)))
    >>> registry.resolve_layout().toolbar
    ('app.fit',)

    """

    def __init__(self) -> None:
        """Create an empty collection of window contributions.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> len(registry.actions)
        0

        """
        self.actions: dict[str, Action] = {}
        self.panels: dict[str, Panel] = {}
        self._layout: WindowLayout | None = None

    def add_action(self, action: Action) -> None:
        """Register an action with a unique ID.

        Parameters
        ----------
        action
            The action definition to register.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> registry.add_action(Action("app.fit", "Fit", lambda viewer: viewer.fit_scene()))
        >>> registry.actions["app.fit"].title
        'Fit'

        """
        if action.id in self.actions:
            raise ValueError(f"Action already registered: {action.id}")
        self.actions[action.id] = action

    def add_panel(self, panel: Panel) -> None:
        """Register a panel with a unique ID.

        Parameters
        ----------
        panel
            The panel definition or theme color.

        Examples
        --------
        >>> from PySide6.QtWidgets import QLabel
        >>> registry = ExtensionRegistry()
        >>> registry.add_panel(Panel("app.count", "Count", lambda viewer: QLabel(str(len(viewer.scene.objects)))))
        >>> registry.panels["app.count"].title
        'Count'

        """
        if panel.id in self.panels:
            raise ValueError(f"Panel already registered: {panel.id}")
        self.panels[panel.id] = panel

    def set_layout(self, layout: WindowLayout) -> None:
        """Set the window layout supplied by the app.

        Parameters
        ----------
        layout
            The window layout that places registered contributions.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> registry.add_action(Action("app.fit", "Fit", lambda viewer: viewer.fit_scene()))
        >>> registry.set_layout(WindowLayout(toolbar=("app.fit",)))
        >>> registry.resolve_layout().toolbar
        ('app.fit',)

        """
        if self._layout is not None:
            raise ValueError("More than one extension supplied a window layout.")
        self._layout = layout

    def resolve_layout(self) -> WindowLayout:
        """Resolve the layout after all extensions have registered.

        Returns
        -------
        WindowLayout
            The layout with all action and panel references validated.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> registry.add_action(Action("app.fit", "Fit", lambda viewer: viewer.fit_scene()))
        >>> registry.set_layout(WindowLayout(toolbar=("app.fit",)))
        >>> layout = registry.resolve_layout()  # After registering contributions.
        >>> layout.toolbar
        ('app.fit',)

        """
        layout = self._layout or WindowLayout()
        for action_id in layout.action_ids():
            if action_id not in self.actions:
                raise ValueError(f"Layout references an unknown action: {action_id}")
        if layout.left_panel is not None and layout.left_sidebar_panels:
            raise ValueError("Choose either left_panel or left_sidebar_panels for the left sidebar.")
        panel_ids = tuple(panel for panel in (layout.left_panel, layout.right_panel, layout.bottom_panel, *layout.left_sidebar_panels) if panel is not None)
        for panel_id in panel_ids:
            if panel_id not in self.panels:
                raise ValueError(f"Layout references an unknown panel: {panel_id}")
        if len(panel_ids) != len(set(panel_ids)):
            raise ValueError("The layout places the same panel twice.")
        return layout
