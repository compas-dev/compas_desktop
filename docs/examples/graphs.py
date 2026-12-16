"""Display a spatial graph with styled nodes and edges."""

from compas.colors import ColorDict
from compas.datastructures import Graph
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import View
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

graph = Graph(default_node_attributes={"enabled": True})
graph.add_node(
    "inlet",
    x=-2.4,
    y=0,
    role="Supply",
    capacity=18.5,
    tags=["water", "north"],
)
graph.add_node(
    "junction",
    x=0,
    y=0,
    role="Distribution",
    capacity=12.0,
    tags=["water"],
)
graph.add_node(
    "north",
    x=2.3,
    y=1.3,
    role="Outlet",
    capacity=8.0,
    tags=["water", "north"],
)
graph.add_node(
    "south",
    x=2.3,
    y=-1.3,
    role="Outlet",
    capacity=4.0,
    enabled=False,
    tags=["water", "south"],
)
for edge in [
    ("inlet", "junction"),
    ("junction", "north"),
    ("junction", "south"),
]:
    graph.add_edge(*edge)

scene = Scene("Water network")
node_colors = ColorDict(default="88B8DD")
node_colors["inlet"] = "63C8B3"
node_colors["south"] = "DD9C69"
scene.add(
    graph,
    name="Water network",
    color="88B8DD",
    node_color=node_colors,
    node_size=14,
    edge_width=2,
)

Viewer(
    SceneDocument(scene),
    config=ViewerConfig(
        viewport=ViewportConfig(initial_view=View.TOP, show_grid=False),
    ),
).show()
