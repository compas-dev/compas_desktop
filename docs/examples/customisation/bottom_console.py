"""Mount the Viewer Python console below the viewport in a custom layout."""

from compas.geometry import Box
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop.extensions import ExtensionRegistry
from compas_desktop.extensions import Menu
from compas_desktop.extensions import WindowLayout
from compas_desktop.standard import register_console
from compas_desktop.standard import register_view_actions
from compas_desktop.standard import scene_panel


class ConsoleLayout:
    """Open the stock console beneath the viewport with the Scene panel on the right.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> ConsoleLayout().register(registry)
    >>> registry.resolve_layout().bottom_panel
    'viewer.console'

    """

    def register(self, registry: ExtensionRegistry) -> None:
        """Place the console, navigation actions, and Scene panel.

        Parameters
        ----------
        registry
            The registry receiving the actions, panels, and layout.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> ConsoleLayout().register(registry)
        >>> registry.resolve_layout().bottom_panel_visible
        True

        """
        console, toggle = register_console(registry)
        views = register_view_actions(registry)
        sidebar = scene_panel()
        registry.add_panel(sidebar)
        registry.set_layout(
            WindowLayout(
                menus=(Menu("View", (*views, None, toggle)),),
                toolbar=views,
                right_panel=sidebar.id,
                bottom_panel=console,
            )
        )


scene = Scene("Console")
scene.add(Box(2, 1, 1), name="Sample box", color="#487DAC")
viewer = Viewer(SceneDocument(scene), extensions=(ConsoleLayout(),))
viewer.show()
