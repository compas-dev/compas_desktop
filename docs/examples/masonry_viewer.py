"""Build a purpose-specific Viewer with a wall inventory and its own layout."""

from PySide6.QtWidgets import QLabel

from compas.colors import Color
from compas.geometry import Box
from compas.geometry import Translation
from compas.scene import Scene
from compas_viewer_prototype import SceneDocument
from compas_viewer_prototype import View
from compas_viewer_prototype import Viewer
from compas_viewer_prototype.assets import icon_resource
from compas_viewer_prototype.extensions import Action
from compas_viewer_prototype.extensions import ExtensionRegistry
from compas_viewer_prototype.extensions import Panel
from compas_viewer_prototype.extensions import WindowLayout
from compas_viewer_prototype.standard import register_view_actions


def inspect_elevation(viewer: Viewer) -> None:
    """Frame the wall in elevation.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("masonry.elevation")  # doctest: +SKIP

    """
    viewer.set_view(View.FRONT)
    viewer.fit_scene()


def inventory(viewer: Viewer) -> QLabel:
    """Build the example app's panel from its input scene.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Returns
    -------
    QLabel
        A Qt label showing the number of mesh blocks.

    Examples
    --------
    >>> label = inventory(viewer)  # doctest: +SKIP

    """
    label = QLabel(f"Mesh blocks in this wall: {len(viewer.scene.objects)}")
    label.setMargin(12)
    return label


class MasonryExtension:
    """Contribute the masonry example's controls.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> MasonryExtension().register(registry)
    >>> registry.actions["masonry.elevation"].title
    'Wall Elevation'

    """

    def register(self, registry: ExtensionRegistry) -> None:
        """Register the wall elevation action and inventory panel.

        Parameters
        ----------
        registry
            The registry for the current Viewer.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> MasonryExtension().register(registry)
        >>> "masonry.inventory" in registry.panels
        True

        """
        registry.add_action(Action("masonry.elevation", "Wall Elevation", inspect_elevation, icon_resource("front")))
        registry.add_panel(Panel("masonry.inventory", "Wall Inventory", inventory))


class MasonryUI:
    """Place the example app's contributions around the base viewport.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> MasonryExtension().register(registry)
    >>> MasonryUI().register(registry)
    >>> registry.resolve_layout().toolbar
    ('masonry.elevation', 'viewer.fit')

    """

    def register(self, registry: ExtensionRegistry) -> None:
        """Place the wall controls in the toolbar and left sidebar.

        Parameters
        ----------
        registry
            The registry for the current Viewer.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> MasonryExtension().register(registry)
        >>> MasonryUI().register(registry)
        >>> registry.resolve_layout().left_panel
        'masonry.inventory'

        """
        register_view_actions(registry)
        registry.set_layout(
            WindowLayout(
                title="Masonry Viewer Example",
                toolbar=("masonry.elevation", "viewer.fit"),
                left_panel="masonry.inventory",
            )
        )


def wall() -> Scene:
    """Make a small wall with shared masonry block geometry.

    Returns
    -------
    Scene
        A Core scene containing the sample masonry wall.

    Examples
    --------
    >>> document = SceneDocument(wall())
    >>> bool(document.scene.objects)
    True

    """
    scene = Scene(context="ViewerPrototype")
    mesh = Box(0.96, 0.42, 0.44).to_polygonal_surface().to_mesh()
    colors = (Color.from_hex("#B87960"), Color.from_hex("#9E5945"), Color.from_hex("#C19067"))
    for row in range(3):
        for column in range(4):
            block = scene.add(mesh, name=f"Block {row * 4 + column + 1}", color=colors[(row + column) % len(colors)])
            block.transformation = Translation.from_vector([column + 0.5 * (row % 2), 0, row * 0.48])
    return scene


if __name__ == "__main__":
    Viewer(SceneDocument(wall()), extensions=(MasonryExtension(), MasonryUI())).show()
