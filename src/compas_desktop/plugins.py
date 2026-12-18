"""Register the Desktop drawing handlers with COMPAS."""

from __future__ import annotations

from collections.abc import Callable
from functools import cache
from typing import TYPE_CHECKING

from compas.plugins import plugin
from compas.scene import SceneObject
from compas.scene import register_scene_operation

if TYPE_CHECKING:
    from compas.scene import GeometryObject
    from compas.scene import Group
    from compas.scene import Scene

    from .rendering.scene_drawing import ObjectDrawing

DESKTOP_CONTEXT = "ViewerPrototype"
_stock_draw_handlers: set[Callable[..., object]] = set()


@cache
def _scene_draw[T: SceneObject](draw: Callable[[T], ObjectDrawing]) -> Callable[[Scene | None, T, object], list[ObjectDrawing]]:
    """Adapt a Desktop draw function to the Core scene operation signature.

    Parameters
    ----------
    draw
        Function that prepares the drawing for a typed occurrence.

    Returns
    -------
    Callable[[Scene | None, T, object], list[ObjectDrawing]]
        Scene handler that returns the prepared CPU drawing in a list.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import PointObject
    >>> from compas_desktop.rendering.point_renderer import draw_point
    >>> len(_scene_draw(draw_point)(None, PointObject(Point(0, 0, 0)), None))
    1

    """

    def handler(scene: Scene | None, target: T, runtime: object) -> list[ObjectDrawing]:
        """Prepare the CPU drawing from the occurrence's state."""
        return [draw(target)]

    return handler


def _draw_generic_geometry(scene: Scene | None, target: GeometryObject, runtime: object) -> list[ObjectDrawing]:
    """Draw supported items paired with Core's generic geometry occurrence.

    Parameters
    ----------
    scene
        Owning scene, when attached.
    target
        A generic occurrence with a Gaussian splat or legacy BRep binding.
    runtime
        Optional Desktop runtime.

    Returns
    -------
    list[ObjectDrawing]
        The prepared drawing.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import GeometryObject
    >>> _draw_generic_geometry(None, GeometryObject(Point(0, 0, 0), name="Marker"), None)
    Traceback (most recent call last):
        ...
    TypeError: No renderer for GeometryObject 'Marker'.

    """
    from compas.geometry import Brep
    from compas.geometry import GaussianSplats
    from compas.scene import GeometryObject

    from .rendering.brep_renderer import draw_brep
    from .rendering.gaussian_renderer import draw_gaussian_splats

    if type(target) is GeometryObject:
        if isinstance(target.item, GaussianSplats):
            return [draw_gaussian_splats(target, target.item)]
        if isinstance(target.item, Brep):
            return [draw_brep(target)]
    raise TypeError(f"No renderer for {type(target).__name__} {target.name!r}.")


def _draw_group(scene: Scene | None, target: Group, runtime: object) -> list[ObjectDrawing]:
    """Return no drawing batches for a spatial group.

    Parameters
    ----------
    scene
        Owning scene, when attached.
    target
        A group of scene objects.
    runtime
        Optional Desktop runtime.

    Returns
    -------
    list[ObjectDrawing]
        An empty list.

    Examples
    --------
    >>> from compas.scene import Group
    >>> _draw_group(None, Group(), None)
    []

    """
    return []


def _clear_cpu_drawing(scene: Scene, target: SceneObject, runtime: object, resources: tuple[object, ...]) -> None:
    """Leave CPU drawing cleanup to the owner of the returned batches.

    Parameters
    ----------
    scene
        Owning scene.
    target
        The scene occurrence.
    runtime
        Optional Desktop runtime.
    resources
        CPU drawings returned by the handler.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> scene = Scene(context=DESKTOP_CONTEXT)
    >>> _clear_cpu_drawing(scene, scene.root, None, ())

    """


@plugin(category="factories")
def register_scene_operations() -> None:
    """Register the stock Desktop drawing and cleanup operations.

    Examples
    --------
    >>> from compas.scene import PointObject
    >>> from compas.scene import get_scene_operation
    >>> register_scene_operations()
    >>> callable(get_scene_operation(DESKTOP_CONTEXT, PointObject, "draw"))
    True

    """
    from compas.scene import ArcObject
    from compas.scene import BoxObject
    from compas.scene import BrepObject
    from compas.scene import CircleObject
    from compas.scene import CurveObject
    from compas.scene import EllipseObject
    from compas.scene import FrameObject
    from compas.scene import GeometryObject
    from compas.scene import GraphObject
    from compas.scene import Group
    from compas.scene import HyperbolaObject
    from compas.scene import LineObject
    from compas.scene import MeshObject
    from compas.scene import ParabolaObject
    from compas.scene import PlanarRegionObject
    from compas.scene import PlaneObject
    from compas.scene import PointcloudObject
    from compas.scene import PointObject
    from compas.scene import PolygonalSurfaceObject
    from compas.scene import PolygonObject
    from compas.scene import PolyhedronObject
    from compas.scene import PolylineObject
    from compas.scene import ShapeObject
    from compas.scene import SurfaceObject
    from compas.scene import VectorObject
    from compas.scene import VolMeshObject

    from .rendering.box_renderer import draw_box
    from .rendering.brep_renderer import draw_brep
    from .rendering.conic_renderer import draw_closed_conic
    from .rendering.graph_renderer import draw_graph
    from .rendering.mesh_renderer import MeshRenderer
    from .rendering.point_renderer import draw_point
    from .rendering.point_renderer import draw_pointcloud
    from .rendering.polygon_renderer import draw_polygon
    from .rendering.reference_renderer import draw_frame
    from .rendering.reference_renderer import draw_plane
    from .rendering.reference_renderer import draw_vector
    from .rendering.shape_renderer import draw_shape
    from .rendering.stroke_renderer import draw_arc
    from .rendering.stroke_renderer import draw_curve
    from .rendering.stroke_renderer import draw_line
    from .rendering.stroke_renderer import draw_polyline
    from .rendering.stroke_renderer import draw_unbounded_conic
    from .rendering.surface_renderer import draw_surface
    from .rendering.volmesh_renderer import draw_volmesh

    def register_draw[T: SceneObject](scene_object_type: type[T], draw: Callable[[T], ObjectDrawing]) -> None:
        """Register a stock drawing and its cleanup handler."""
        handler = _scene_draw(draw)
        register_scene_operation(DESKTOP_CONTEXT, scene_object_type, "draw", handler)
        _stock_draw_handlers.add(handler)
        register_scene_operation(DESKTOP_CONTEXT, scene_object_type, "clear", _clear_cpu_drawing)

    register_draw(MeshObject, MeshRenderer.draw)
    register_draw(GraphObject, draw_graph)
    register_draw(VolMeshObject, draw_volmesh)
    register_draw(PolygonalSurfaceObject, MeshRenderer.draw)
    register_draw(PolyhedronObject, MeshRenderer.draw)
    register_draw(BrepObject, draw_brep)
    register_draw(BoxObject, draw_box)
    register_draw(ShapeObject, draw_shape)
    register_draw(SurfaceObject, draw_surface)
    register_draw(PointObject, draw_point)
    register_draw(PointcloudObject, draw_pointcloud)
    register_draw(LineObject, draw_line)
    register_draw(CurveObject, draw_curve)
    register_draw(ArcObject, draw_arc)
    register_draw(CircleObject, draw_closed_conic)
    register_draw(EllipseObject, draw_closed_conic)
    register_draw(HyperbolaObject, draw_unbounded_conic)
    register_draw(ParabolaObject, draw_unbounded_conic)
    register_draw(PolygonObject, draw_polygon)
    register_draw(PlanarRegionObject, draw_polygon)
    register_draw(PolylineObject, draw_polyline)
    register_draw(FrameObject, draw_frame)
    register_draw(PlaneObject, draw_plane)
    register_draw(VectorObject, draw_vector)
    register_scene_operation(DESKTOP_CONTEXT, GeometryObject, "draw", _draw_generic_geometry)
    _stock_draw_handlers.add(_draw_generic_geometry)
    register_scene_operation(DESKTOP_CONTEXT, GeometryObject, "clear", _clear_cpu_drawing)
    register_scene_operation(DESKTOP_CONTEXT, Group, "draw", _draw_group)
    register_scene_operation(DESKTOP_CONTEXT, Group, "clear", _clear_cpu_drawing)
