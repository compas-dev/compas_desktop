"""Use the stock Scene inspector as the only sidebar."""

from compas.geometry import Box
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop.extensions import ExtensionRegistry
from compas_desktop.extensions import WindowLayout
from compas_desktop.standard import scene_panel


class SceneSidebar:
    """Place only the standard Scene inspector beside the viewport.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> SceneSidebar().register(registry)
    >>> registry.resolve_layout().right_panel
    'viewer.scene'

    """

    def register(self, registry: ExtensionRegistry) -> None:
        """Mount the Scene panel with its tree and object settings.

        Parameters
        ----------
        registry
            The registry supplied by the Viewer.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> SceneSidebar().register(registry)
        >>> registry.panels["viewer.scene"].title
        'Scene'

        """
        panel = scene_panel()
        registry.add_panel(panel)
        registry.set_layout(WindowLayout(right_panel=panel.id))


scene = Scene("Scene sidebar")
scene.add(Box(1.4, 1, 1), name="Base", color="#487DAC")
scene.add(Box(0.8, 0.8, 1.2), name="Upright", color="#D47652", transformation=Translation.from_vector([1.3, 0, 0.1]))
Viewer(SceneDocument(scene), extensions=(SceneSidebar(),)).show()
