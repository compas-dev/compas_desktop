"""Colors shared by the desktop and its viewport."""

from dataclasses import dataclass
from dataclasses import replace
from typing import Literal

type Appearance = Literal["system", "light", "dark"]
type RGB = tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class Theme:
    """The resolved colors for one Viewer.

    Parameters
    ----------
    window
        The window surface color as a hexadecimal string.
    panel
        The panel surface color as a hexadecimal string.
    text
        The window text color as a hexadecimal string.
    accent
        The window accent as a hexadecimal color.
    accent_text
        Text color on the accent as a hexadecimal color.
    background
        The viewport background as a normalized RGB triple.
    grid
        The viewport grid line color as a normalized RGB triple.
    x_axis
        The world X axis color as a normalized RGB triple.
    y_axis
        The world Y axis color as a normalized RGB triple.
    selection
        The viewport highlight color as a normalized RGB triple.
    divider
        The sidebar divider color as a hexadecimal string.
    sidebar_tree
        The sidebar tree row surface color, or None to use panel.
    sidebar_settings
        The sidebar settings canvas color, or None to use panel.
    measurement
        The temporary measurement and snap indicator color.
    sidebar_header
        The table and tree header color, or None to use window.
    sidebar_group
        The settings group surface color, or None to use panel.
    sidebar_button
        The sidebar button surface color, or None to use window.
    sidebar_divider_width
        The thickness of splitter handles and dock dividers in logical pixels.

    Examples
    --------
    >>> LIGHT_THEME.background
    (0.92, 0.93, 0.94)

    """

    window: str
    panel: str
    text: str
    accent: str
    accent_text: str
    background: RGB
    grid: RGB
    x_axis: RGB
    y_axis: RGB
    selection: RGB
    divider: str = "#8792A1"
    sidebar_tree: str | None = None
    sidebar_settings: str | None = None
    measurement: str = "#2166C1"
    sidebar_header: str | None = None
    sidebar_group: str | None = None
    sidebar_button: str | None = None
    sidebar_divider_width: int = 7


@dataclass(frozen=True, slots=True)
class ViewportColors:
    """Optional overrides for colors supplied by the current theme.

    Parameters
    ----------
    background
        The optional viewport background override as normalized RGB.
    grid
        The optional grid line override as normalized RGB.
    x_axis
        The optional X axis color override as normalized RGB.
    y_axis
        The optional Y axis color override as normalized RGB.
    selection
        The selection highlight override, or None to use the theme.

    Examples
    --------
    >>> colors = ViewportColors(background=(0.1, 0.2, 0.3))
    >>> colors.apply(LIGHT_THEME).background
    (0.1, 0.2, 0.3)

    """

    background: RGB | None = None
    grid: RGB | None = None
    x_axis: RGB | None = None
    y_axis: RGB | None = None
    selection: RGB | None = None

    def apply(self, theme: Theme) -> Theme:
        """Resolve overrides against the current theme.

        Parameters
        ----------
        theme
            The resolved Viewer theme.

        Returns
        -------
        Theme
            The theme with per-viewport color overrides applied.

        Examples
        --------
        >>> theme = ViewportColors(background=(0.1, 0.2, 0.3)).apply(LIGHT_THEME)
        >>> theme.background
        (0.1, 0.2, 0.3)

        """
        return replace(
            theme,
            background=self.background or theme.background,
            grid=self.grid or theme.grid,
            x_axis=self.x_axis or theme.x_axis,
            y_axis=self.y_axis or theme.y_axis,
            selection=self.selection or theme.selection,
        )


_SELECTION_YELLOW: RGB = (1.0, 1.0, 0.0)

LIGHT_THEME = Theme(
    window="#F1F3F5",
    panel="#FFFFFF",
    text="#242B35",
    accent="#245DC1",
    accent_text="#FFFFFF",
    background=(0.92, 0.93, 0.94),
    grid=(0.84, 0.86, 0.88),
    x_axis=(0.73, 0.30, 0.32),
    y_axis=(0.28, 0.53, 0.35),
    selection=_SELECTION_YELLOW,
    sidebar_tree="#F7F8FA",
    sidebar_settings="#EEF2F7",
    sidebar_header="#E7EDF4",
    sidebar_group="#FFFFFF",
    sidebar_button="#DFE7F0",
)
DARK_THEME = Theme(
    window="#212832",
    panel="#171D25",
    text="#E0E6F0",
    accent="#8AB4FF",
    accent_text="#172132",
    background=(0.082, 0.105, 0.135),
    grid=(0.16, 0.20, 0.25),
    x_axis=(0.82, 0.42, 0.44),
    y_axis=(0.38, 0.68, 0.49),
    selection=_SELECTION_YELLOW,
    divider="#718199",
    sidebar_settings="#202731",
    measurement="#77B5FF",
    sidebar_header="#26313E",
    sidebar_group="#2A343F",
    sidebar_button="#334154",
)

__all__ = ["DARK_THEME", "LIGHT_THEME", "RGB", "Appearance", "Theme", "ViewportColors"]
