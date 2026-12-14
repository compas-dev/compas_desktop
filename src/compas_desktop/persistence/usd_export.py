"""Write Z-up ASCII USD scenes from Viewer drawing batches."""

from json import dumps
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from pathlib import Path

    from numpy.typing import NDArray

    from compas.scene import SceneObject

    from .scene_export import ExportBatches


def write_scene_usd(path: "Path", name: str, roots: tuple["SceneObject", ...], batches: "ExportBatches") -> None:
    """Write a standalone USDA layer with meshes, curves, and markers.

    Parameters
    ----------
    path
        The destination ASCII USD file.
    name
        The source scene name.
    roots
        The branches to export.
    batches
        World-space triangle, stroke, and marker batches by occurrence.

    Examples
    --------
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as directory:
    ...     path = Path(directory) / "assembly.usda"
    ...     write_scene_usd(path, "Assembly", (), {})
    ...     path.read_text().startswith("#usda 1.0")
    True

    """
    rows = [vertices[:, :3] for parts in batches.values() for _, vertices, _ in parts]
    extent = float(np.linalg.norm(np.ptp(np.concatenate(rows, dtype=np.float64), axis=0))) if rows else 0.0
    # USD widths use world units. Map display pixels against a nominal scene width.
    pixels_to_world = (extent or 1.0) / 1000
    lines = ["#usda 1.0", "(", '    defaultPrim = "Scene"', '    upAxis = "Z"', "    metersPerUnit = 1", ")", ""]
    lines.extend([f'def Xform "Scene" (displayName = {dumps(name, ensure_ascii=False)})', "{"])
    for root in roots:
        _write_branch(lines, root, batches, pixels_to_world, "    ")
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_branch(lines: list[str], obj: "SceneObject", batches: "ExportBatches", pixels_to_world: float, indent: str) -> None:
    """Append a hierarchy node, its geometry, and its descendants to the layer.

    Parameters
    ----------
    lines
        The accumulating USD layer text.
    obj
        The current scene occurrence.
    batches
        World-space drawing batches for the export.
    pixels_to_world
        Scale for converting viewport sizes to approximate world-space widths.
    indent
        The whitespace prefix for this node.

    Examples
    --------
    >>> from compas.scene import Group
    >>> lines = []
    >>> _write_branch(lines, Group("Assembly"), {}, 0.01, "")
    >>> lines[0].startswith('def Xform "Object_')
    True

    """
    label = dumps(obj.name, ensure_ascii=False)
    lines.extend((f'{indent}def Xform "Object_{obj.guid.hex}" (displayName = {label})', f"{indent}{{"))
    inner = indent + "    "
    for index, (count, rows, size) in enumerate(batches.get(obj.guid, ())):
        typename = {1: "Points", 2: "BasisCurves", 3: "Mesh"}[count]
        lines.extend((f'{inner}def {typename} "Geometry_{index}"', f"{inner}{{"))
        field = inner + "    "
        if count == 3:
            lines.append(f'{field}uniform token subdivisionScheme = "none"')
            lines.append(f"{field}uniform bool doubleSided = true")
            lines.append(f"{field}int[] faceVertexCounts = {[3] * (len(rows) // 3)}")
            lines.append(f"{field}int[] faceVertexIndices = {list(range(len(rows)))}")
        if count == 2:
            segments = rows.reshape(-1, 2, 6)
            # USD's nonperiodic linear curves require at least three vertices.
            midpoint = segments.mean(axis=1, dtype=np.float64).astype(np.float32)
            rows = np.stack((segments[:, 0], midpoint, segments[:, 1]), axis=1).reshape(-1, 6)
            lines.extend((f'{field}uniform token type = "linear"', f"{field}int[] curveVertexCounts = {[3] * len(segments)}"))
        if count != 3:
            lines.append(f'{field}float[] widths = [{size * pixels_to_world!r}] (interpolation = "constant")')
        lines.extend(
            (
                f"{field}point3f[] points = {_vectors(rows[:, :3])}",
                f'{field}color3f[] primvars:displayColor = {_vectors(rows[:, 3:])} (interpolation = "vertex")',
                f'{field}float[] primvars:displayOpacity = [{obj.opacity!r}] (interpolation = "constant")',
                f"{inner}}}",
            )
        )
    for child in obj.children:
        _write_branch(lines, child, batches, pixels_to_world, inner)
    lines.append(f"{indent}}}")


def _vectors(values: "NDArray[np.float32]") -> str:
    """Encode a USD array of three-component tuples.

    Parameters
    ----------
    values
        The rows of point or color components.

    Returns
    -------
    str
        The ASCII USD array literal.

    Examples
    --------
    >>> _vectors(np.array([[0, 1, 0]], dtype=np.float32))
    '[(0.0, 1.0, 0.0)]'

    """
    return "[" + ", ".join(str(tuple(row)) for row in values.tolist()) + "]"
