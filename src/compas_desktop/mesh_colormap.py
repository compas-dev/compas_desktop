"""Map scalar mesh vertex data to authored colors without depending on Qt."""

from collections.abc import Callable
from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from numbers import Real
from typing import TYPE_CHECKING

from compas.colors import Color
from compas.colors import ColorDict
from compas.colors import ColorMap
from compas.colors.colormap import ColorMapName

if TYPE_CHECKING:
    from compas.datastructures import Mesh


type VertexSource = str | Callable[[int], float | None]
type VertexPalette = ColorMapName | tuple[Color, ...]

PALETTE_NAMES: tuple[ColorMapName, ...] = ("viridis", "plasma", "inferno", "magma")


@dataclass(frozen=True, slots=True)
class MeshColorMap:
    """Keep the applied scale and the vertex colors it replaced.

    Parameters
    ----------
    source
        The vertex attribute name, or None for values computed in Python.
    palette
        The built-in palette name or the colors of a custom palette.
    bounds
        The range used to color the mesh, including resolved automatic bounds.
    fixed
        Whether the bounds were supplied explicitly.
    show_legend
        Whether the occurrence can display its scale in the viewport.
    previous_colors
        The vertex colors before the first map was applied.
    previous_interpolation
        Whether the mesh interpolated vertex colors before mapping.

    Examples
    --------
    >>> applied = MeshColorMap("stress", "plasma", (0.0, 10.0), True, False, ColorDict(), False)
    >>> applied.colors[0] == ColorMap.from_mpl("plasma")(0.0)
    True

    """

    source: str | None
    palette: VertexPalette
    bounds: tuple[float, float]
    fixed: bool
    show_legend: bool
    previous_colors: ColorDict
    previous_interpolation: bool

    @property
    def colors(self) -> tuple["Color", ...]:
        """Return the palette samples in ascending data order.

        Returns
        -------
        tuple[Color, ...]
            Palette colors, or just the midpoint color for a constant range.

        Examples
        --------
        >>> applied = MeshColorMap("stress", "plasma", (10.0, 10.0), False, True, ColorDict(), False)
        >>> applied.colors == (ColorMap.from_mpl("plasma")(0.5),)
        True

        """
        colors = ColorMap.from_mpl(self.palette).colors if isinstance(self.palette, str) else self.palette
        return (colors[(len(colors) - 1) // 2],) if self.bounds[0] == self.bounds[1] else colors


def numeric_vertex_attributes(mesh: "Mesh") -> tuple[str, ...]:
    """List vertex attributes with at least one finite scalar value.

    Parameters
    ----------
    mesh
        The mesh supplying vertex attributes and their defaults.

    Returns
    -------
    tuple[str, ...]
        Attribute names with custom data first, followed by coordinate components.

    Examples
    --------
    >>> from compas.datastructures import Mesh
    >>> mesh = Mesh(default_vertex_attributes={"temperature": 20})
    >>> _ = mesh.add_vertex()
    >>> numeric_vertex_attributes(mesh)
    ('temperature', 'x', 'y', 'z')

    """
    names: set[str] = set()
    for _, attributes in mesh.vertices(data=True):
        names.update(name for name in attributes if name not in names and _finite_scalar(attributes[name]) is not None)
    return tuple(sorted(names, key=lambda name: (name in {"x", "y", "z"}, name.casefold(), name)))


def vertex_scalars(mesh: "Mesh", source: VertexSource) -> dict[int, float]:
    """Read the finite values of a named vertex attribute or vertex-key function.

    Parameters
    ----------
    mesh
        The base mesh, before occurrence placement.
    source
        The attribute name or a callable receiving a mesh vertex key.

    Returns
    -------
    dict[int, float]
        Finite scalar values by vertex key.

    Examples
    --------
    >>> from compas.datastructures import Mesh
    >>> mesh = Mesh()
    >>> _ = mesh.add_vertex(key=5, temperature=24)
    >>> vertex_scalars(mesh, "temperature"), vertex_scalars(mesh, lambda key: key * 2)
    ({5: 24.0}, {5: 10.0})

    """
    if isinstance(source, str):
        raw_values = ((key, mesh.vertex_attribute(key, source)) for key in mesh.vertices())
    else:
        raw_values = ((key, source(key)) for key in mesh.vertices())
    return {key: scalar for key, value in raw_values if (scalar := _finite_scalar(value)) is not None}


def map_vertex_colors(
    values: Mapping[int, float],
    colormap: "ColorMapName | ColorMap",
    value_range: tuple[float, float] | None,
    default: "Color | None",
) -> ColorDict:
    """Color the supplied vertices while keeping an authored default for missing values.

    Parameters
    ----------
    values
        Finite scalars keyed by mesh vertex.
    colormap
        One of the built-in maps or a COMPAS `ColorMap`.
    value_range
        Optional fixed bounds. Values outside them use the nearest end color.
    default
        The mesh occurrence's authored fallback vertex color.

    Returns
    -------
    ColorDict
        The per-vertex color overrides and fallback.

    Examples
    --------
    >>> colors = map_vertex_colors({7: 10.0, 12: 20.0}, "viridis", None, None)
    >>> colors[7] == ColorMap.from_mpl("viridis")(0.0)
    True

    """
    if not values:
        raise ValueError("No vertices have a finite numeric value for this source.")
    palette = colormap if isinstance(colormap, ColorMap) else ColorMap.from_mpl(colormap)
    lower, upper = (min(values.values()), max(values.values())) if value_range is None else value_range
    if value_range is not None and (not isfinite(lower) or not isfinite(upper) or lower >= upper):
        raise ValueError("The color range needs finite bounds with the minimum below the maximum.")
    colors = ColorDict(default)
    if lower == upper:
        colors.update(dict.fromkeys(values, palette(0.5)))
    else:
        # Keep the span finite even when the values approach opposite float limits.
        scale = 1.0 if isfinite(upper - lower) else 0.5
        lower, upper = lower * scale, upper * scale
        colors.update((key, palette(min(upper, max(lower, value * scale)), lower, upper)) for key, value in values.items())
    return colors


def _finite_scalar(value: object) -> float | None:
    """Convert a finite real vertex value to a float.

    Parameters
    ----------
    value
        The raw attribute or callable output.

    Returns
    -------
    float | None
        A real scalar suitable for normalization, if present.

    Examples
    --------
    >>> _finite_scalar(12)
    12.0
    >>> _finite_scalar(float("nan")) is None
    True

    """
    if not isinstance(value, Real) or isinstance(value, bool):
        return None
    try:
        scalar = float(value)
    except OverflowError:
        return None
    return scalar if isfinite(scalar) else None
