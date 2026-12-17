"""Write a plane-aligned vector drawing of a section."""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from xml.etree.ElementTree import Element
from xml.etree.ElementTree import ElementTree
from xml.etree.ElementTree import SubElement

import numpy as np

from ..interaction.plane_projection import plane_view_matrix
from ..rendering.scene_drawing import Primitive
from ..rendering.section_areas import section_areas

if TYPE_CHECKING:
    from ..config import CuttingPlane
    from ..rendering.scene_drawing import SceneDrawing
    from ..theme import RGB


def write_section_svg(path: Path, drawing: "SceneDrawing", entry: "CuttingPlane") -> None:
    """Export styled section outlines and closed regions in plane coordinates.

    Parameters
    ----------
    path
        The destination SVG file.
    drawing
        The section outline batches prepared by the scene renderer.
    entry
        The cutting plane that defines the orientation, title, and section style.

    Examples
    --------
    >>> write_section_svg(path, section, floor_cut)  # doctest: +SKIP

    """
    view = plane_view_matrix(entry.plane)
    # SVG coordinates run down the page, while the plane's up axis runs up.
    xy_axes = view[:2, :3].T
    segments = [(batch.rows[:, :3] @ xy_axes + view[:2, 3]) * [1, -1] for batch in drawing.components if batch.primitive is Primitive.LINES]
    if not segments:
        raise ValueError("This plane has no visible section outlines to export.")

    points = np.concatenate(segments)
    low, high = points.min(axis=0), points.max(axis=0)
    extent = float(max(high - low))
    stroke_margin = entry.line_weight / 2 + 1
    preview_span = max(1200, 4 * stroke_margin)
    padding = extent * max(0.04, stroke_margin / (preview_span - 2 * stroke_margin))
    width, height = high - low + padding * 2
    preview_scale = preview_span / max(width, height)
    x, y = low - padding
    svg = Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"{x:.12g} {y:.12g} {width:.12g} {height:.12g}",
            "width": f"{width * preview_scale:.12g}",
            "height": f"{height * preview_scale:.12g}",
        },
    )
    SubElement(svg, "title").text = entry.name
    if entry.fill_color is not None:
        fills = SubElement(svg, "g", {"fill": _hex_color(entry.fill_color), "fill-rule": "evenodd"})
        for rows in segments:
            for area in section_areas(rows.reshape(-1, 2, 2)):
                rings = (area.exterior, *area.interiors)
                commands = ["M " + " L ".join(f"{rx:.12g} {ry:.12g}" for rx, ry in ring.coords[:-1]) + " Z" for ring in rings]
                SubElement(fills, "path", {"d": " ".join(commands)})
    paths = SubElement(svg, "g", {"fill": "none", "stroke": _hex_color(entry.line_color), "stroke-width": f"{entry.line_weight / preview_scale:.12g}", "stroke-linecap": "round"})
    for rows in segments:
        commands = (f"M {ax:.12g} {ay:.12g} L {bx:.12g} {by:.12g}" for (ax, ay), (bx, by) in rows.reshape(-1, 2, 2))
        SubElement(paths, "path", {"d": " ".join(commands)})
    with TemporaryDirectory(dir=path.parent) as directory:
        staged = Path(directory) / path.name
        ElementTree(svg).write(staged, encoding="utf-8", xml_declaration=True)
        staged.replace(path)


def _hex_color(color: "RGB") -> str:
    """Format the section's normalized RGB as an SVG color.

    Parameters
    ----------
    color
        The normalized RGB channels.

    Returns
    -------
    str
        A six-digit hexadecimal color with its leading number sign.

    Examples
    --------
    >>> _hex_color((1.0, 0.5, 0.0))
    '#ff8000'

    """
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in color)
