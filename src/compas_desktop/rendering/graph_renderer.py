"""Draw Core graph nodes and edges with their occurrence settings."""

from typing import TYPE_CHECKING
from typing import TypeGuard
from typing import cast

import numpy as np

from compas.colors import ColorDict
from compas.scene import GraphObject

from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive
from .snap_query import AnchorPoints

if TYPE_CHECKING:
    from compas.scene.annotations import ComponentKey


def draw_graph(target: GraphObject) -> ObjectDrawing:
    """Prepare graph drawing batches and retain stable keys for visible nodes.

    Parameters
    ----------
    target
        The occurrence supplying graph coordinates, visibility, and appearance.

    Returns
    -------
    ObjectDrawing
        The enabled edge and node batches in world coordinates.

    Examples
    --------
    >>> from compas.datastructures import Graph
    >>> graph = Graph()
    >>> graph.add_node("start", x=2)
    'start'
    >>> draw_graph(GraphObject(item=graph)).components[0].rows[0, :3].tolist()
    [2.0, 0.0, 0.0]

    """
    nodes = target.selected_nodes() if target.show_nodes else []
    edges = target.selected_edges() if target.show_edges else []
    components = []
    anchors = None
    positions = target.node_xyz if nodes or edges else {}
    if edges:
        colors = cast(ColorDict, target.edge_color)
        rows = np.asarray([(*positions[key], *colors[edge].rgb) for edge in edges for key in edge], dtype=np.float32)
        width = target.edge_width if target.edge_width > 0 else 1.0
        components.append(ComponentDrawing(target.guid, Primitive.LINES, rows, width))
    if nodes:
        colors = cast(ColorDict, target.node_color)
        rows = np.asarray([(*positions[key], *colors[key].rgb) for key in nodes], dtype=np.float32)
        size = target.node_size if target.node_size > 0 else 1.0
        components.append(ComponentDrawing(target.guid, Primitive.POINTS, rows, size))
        eligible = []
        for index, key in enumerate(nodes):
            if not _is_anchor_key(key):
                continue
            try:
                target.graph.node_coordinates(key)
            except KeyError:
                # The display uses default coordinates that Core's node anchor cannot resolve.
                continue
            eligible.append((index, key))
        if eligible:
            indices, keys = zip(*eligible, strict=True)
            anchors = AnchorPoints(target.guid, "node", rows[list(indices), :3], keys)
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components), anchors=anchors)


def _is_anchor_key(key: object) -> TypeGuard["ComponentKey"]:
    """Check whether Core can serialize a graph key in a component anchor.

    Parameters
    ----------
    key
        The graph node key.

    Returns
    -------
    bool
        Whether the key consists of integers, strings, or tuples of those values.

    Examples
    --------
    >>> _is_anchor_key(("layer", 2))
    True
    >>> _is_anchor_key(1.5)
    False

    """
    if isinstance(key, tuple):
        return all(_is_anchor_key(part) for part in key)
    return isinstance(key, (int, str)) and not isinstance(key, bool)
