"""Startup settings for the window and viewport."""

from dataclasses import dataclass
from dataclasses import field
from enum import StrEnum
from math import isfinite
from typing import TYPE_CHECKING
from typing import Literal
from uuid import UUID
from uuid import uuid4

from .interaction import View
from .theme import RGB
from .theme import Appearance

if TYPE_CHECKING:
    from compas.geometry import Plane


class RenderMode(StrEnum):
    """Choose how the viewport displays the visible scene.

    Each mode's value is its display label.

    Examples
    --------
    >>> RenderMode("Shaded") is RenderMode.LIT
    True

    """

    WIREFRAME = "Wireframe"
    FLAT = "Flat Color"
    LIT = "Shaded"
    GHOSTED = "Ghosted"


class CutMode(StrEnum):
    """Choose which geometry to display at a viewport cutting plane.

    Examples
    --------
    >>> CutMode("Section") is CutMode.SECTION
    True

    """

    SECTION = "Section"
    CLIP = "Clip"


@dataclass(frozen=True, slots=True)
class CuttingPlane:
    """A named Section or Clip in a Viewer's cutting plane list.

    Parameters
    ----------
    plane
        The oriented world-space plane.
    mode
        Whether the entry creates a section outline or also trims the geometry.
    name
        The label displayed in the sidebar.
    enabled
        Whether the plane contributes to the viewport drawing.
    guid
        The stable identifier retained when updating the entry.
    line_weight
        The section outline width in logical pixels.
    line_color
        The outline color as a normalized RGB triple.
    fill_color
        The optional normalized RGB color inside closed section contours.

    Examples
    --------
    >>> from compas.geometry import Plane
    >>> cut = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Level 1")
    >>> cut.name, cut.enabled
    ('Level 1', True)

    """

    plane: "Plane"
    mode: CutMode
    name: str
    enabled: bool = True
    guid: UUID = field(default_factory=uuid4)
    line_weight: float = field(default=2.0, kw_only=True)
    line_color: RGB = field(default=(0.85, 0.28, 0.08), kw_only=True)
    fill_color: RGB | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        """Validate the stroke width and store immutable RGB colors.

        Examples
        --------
        >>> from compas.geometry import Plane
        >>> cut = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Level", fill_color=(1.0, 0.9, 0.8))
        >>> cut.fill_color
        (1.0, 0.9, 0.8)

        """
        if not isfinite(self.line_weight) or self.line_weight <= 0:
            raise ValueError("The section line weight must be finite and positive.")
        for name in ("line_color", "fill_color"):
            color = getattr(self, name)
            if color is None and name == "fill_color":
                continue
            if color is None or len(color) != 3 or not all(0 <= channel <= 1 for channel in color):
                raise ValueError(f"{name.replace('_', ' ').capitalize()} needs three RGB values from zero to one.")
            object.__setattr__(self, name, tuple(color))


@dataclass(frozen=True, slots=True)
class WindowConfig:
    """Initial window dimensions in logical pixels.

    Parameters
    ----------
    width
        The width in pixels.
    height
        The height in pixels.

    Examples
    --------
    >>> config = ViewerConfig(window=WindowConfig(width=1200, height=800))
    >>> config.window.width, config.window.height
    (1200, 800)

    """

    width: int = 1000
    height: int = 650


@dataclass(frozen=True, slots=True)
class GridSettings:
    """Visibility, scene-unit spacing, and interval count per side of the XY grid.

    Parameters
    ----------
    visible
        Whether to show the grid and axes.
    spacing
        The grid spacing in scene units.
    steps
        The number of intervals from the origin to each grid edge.

    Examples
    --------
    >>> grid = GridSettings(spacing=0.5, steps=12)
    >>> grid.spacing * grid.steps
    6.0

    """

    visible: bool = True
    spacing: float = 1.0
    steps: int = 10

    def __post_init__(self) -> None:
        """Require a positive, finite spacing and a positive interval count.

        Examples
        --------
        >>> grid = GridSettings(spacing=0.25, steps=8)
        >>> grid.steps
        8

        """
        if not isfinite(self.spacing) or self.spacing <= 0:
            raise ValueError("Grid spacing must be positive and finite.")
        if self.steps < 1:
            raise ValueError("The grid needs at least one interval per side.")


@dataclass(frozen=True, slots=True)
class ViewportConfig:
    """Initial camera, background override, grid, and MSAA samples.

    Grid spacing is in scene units. Grid steps count intervals from the
    origin to each edge of the XY grid.

    Parameters
    ----------
    initial_view
        The camera preset selected when the viewport opens.
    background
        The viewport background as a normalized RGB triple.
    show_grid
        Whether the viewport initially shows the world grid and axes.
    samples
        The requested number of OpenGL multisample antialiasing samples.
    grid_spacing
        XY grid spacing in scene units.
    grid_steps
        The number of grid intervals from the origin to each edge.
    field_of_view
        The vertical perspective field of view in degrees for a landscape viewport.
    initial_render_mode
        The rendering mode selected when the viewport opens.
    backend
        The rendering backend. `"pygfx"` enables the optional PyGfx trial.

    Examples
    --------
    >>> viewport = ViewportConfig(initial_view=View.TOP, background=(0.1, 0.2, 0.3))
    >>> config = ViewerConfig(viewport=viewport)
    >>> config.viewport.initial_view is View.TOP
    True

    """

    initial_view: View = View.PERSPECTIVE
    background: RGB | None = None
    show_grid: bool = True
    samples: int = 4
    grid_spacing: float = 1.0
    grid_steps: int = 10
    field_of_view: float = 40.0
    initial_render_mode: RenderMode = RenderMode.LIT
    backend: Literal["opengl", "pygfx"] = "opengl"


@dataclass(frozen=True, slots=True)
class ViewerConfig:
    """Settings supplied when a Viewer is constructed.

    Parameters
    ----------
    window
        The initial window size settings.
    viewport
        The initial camera, guides, and viewport rendering settings.
    appearance
        The system, light, or dark appearance mode.

    Examples
    --------
    >>> config = ViewerConfig(window=WindowConfig(width=1200), viewport=ViewportConfig(initial_view=View.FRONT))
    >>> config.window.width, config.viewport.initial_view.value
    (1200, 'Front')

    """

    window: WindowConfig = field(default_factory=WindowConfig)
    viewport: ViewportConfig = field(default_factory=ViewportConfig)
    appearance: Appearance = "system"


__all__ = ["GridSettings", "RenderMode", "ViewerConfig", "ViewportConfig", "WindowConfig"]
