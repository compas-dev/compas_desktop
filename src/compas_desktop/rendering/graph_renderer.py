"""Draw Core graph nodes and edges with their occurrence settings."""

from typing import cast

import numpy as np

from compas.colors import ColorDict
from compas.scene import GraphObject

from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive


def draw_graph(target: GraphObject) -> ObjectDrawing:
    """Prepare the visible graph nodes and edges.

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
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components))
