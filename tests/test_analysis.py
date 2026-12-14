"""Exercise scene-space measurements and the distance snap contract."""

import numpy as np
import pytest

from compas.datastructures import VolMesh
from compas.geometry import Box
from compas.geometry import Circle
from compas.geometry import CylindricalSurface
from compas.geometry import Frame
from compas.geometry import PlanarRegion
from compas.geometry import PolygonalSurface
from compas.geometry import Polyhedron
from compas.geometry import Scale
from compas.geometry import Sphere
from compas.scene import Scene
from compas_desktop import GridSettings
from compas_desktop.analysis import object_area
from compas_desktop.analysis import object_volume
from compas_desktop.rendering import SceneRenderer
from compas_desktop.rendering.snap_query import SnapQuery


@pytest.mark.parametrize("representation", ["shape", "mesh", "polygonal surface", "polyhedron"])
def test_measure_a_closed_box_after_parent_scale(representation):
    box = Box(2, 3, 4)
    surface = box.to_polygonal_surface()
    item = {"shape": box, "mesh": surface.to_mesh(), "polygonal surface": surface, "polyhedron": Polyhedron(surface.vertices, surface.faces)}[representation]
    scene = Scene()
    parent = scene.add_group("Scaled", transformation=Scale.from_factors([-2, 3, 0.5]))
    occurrence = scene.add(item, parent=parent, show=False)

    assert object_area(occurrence) == (124.0, False)
    assert object_volume(occurrence) == pytest.approx(72.0)
    assert box.volume == 24.0


def test_planar_region_area_subtracts_holes_after_scene_scale():
    region = PlanarRegion(
        [[0, 0, 0], [4, 0, 0], [4, 4, 0], [0, 4, 0]],
        holes=[[[1, 1, 0], [1, 3, 0], [3, 3, 0], [3, 1, 0]]],
    )
    scene = Scene()
    occurrence = scene.add(region, transformation=Scale.from_factors([2, 3, 1]))
    assert object_area(occurrence) == (72.0, False)


def test_measure_curved_geometry_and_open_surfaces():
    scene = Scene()
    sphere = scene.add(Sphere(2), transformation=Scale.from_factors([2, 2, 2]))
    assert object_area(sphere) == (64 * np.pi, False)
    assert object_volume(sphere) == pytest.approx(256 * np.pi / 3)

    sphere.transformation = Scale.from_factors([2, 3, 1])
    area, estimated = object_area(sphere)
    assert estimated
    assert 160 < area < 200
    assert object_volume(sphere) == pytest.approx(64 * np.pi)

    cylinder = scene.add(CylindricalSurface(1.0))
    assert object_area(cylinder) == (cylinder.item.area, False)
    with pytest.raises(ValueError, match="encloses a solid"):
        object_volume(cylinder)

    circle = scene.add(Circle(1, frame=Frame.worldYZ()), transformation=Scale.from_factors([2, 3, 4]))
    assert object_area(circle) == (12 * np.pi, False)
    with pytest.raises(ValueError, match="encloses a solid"):
        object_volume(circle)


def test_measure_boundary_area_and_cell_volume_of_volmesh():
    scene = Scene()
    occurrence = scene.add(VolMesh.from_meshgrid(2, 1, 1, 2, 1, 1))
    assert object_area(occurrence) == (10.0, False)
    assert object_volume(occurrence) == pytest.approx(2.0)


def test_distance_snaps_respect_visibility_and_ignore_curve_samples():
    scene = Scene()
    circle = scene.add(Circle(0.5), show_center=True)
    face = scene.add(PolygonalSurface([[-0.8, -0.8, -0.4], [0.8, -0.8, -0.4], [0.0, 0.8, -0.4]], [[0, 1, 2]]))
    renderer = SceneRenderer()
    projection = np.eye(4, dtype=np.float32)
    grid = GridSettings(visible=False)

    drawing = renderer.draw(scene)
    assert drawing.snap_point(projection, (75, 50), (100, 100), grid) is None
    assert drawing.snap_point(projection, (50, 50), (100, 100), grid) is None

    face.show = False
    drawing = renderer.draw(scene)
    assert drawing.snap_point(projection, (50, 50), (100, 100), grid) == (0.0, 0.0, 0.0)
    assert drawing.snap_point(projection, (75, 50), (100, 100), grid) is None

    circle.show = False
    drawing = renderer.draw(scene)
    assert drawing.snap_point(projection, (50, 50), (100, 100), grid) is None


def test_distance_snaps_respect_occlusion_from_face_crossing_the_eye():
    points = np.array([[0, 0, -5], [0.6, 0, -5]], dtype=np.float32)
    triangle = np.array([[[-0.12, -2, -3], [0.12, -2, -3], [0, 2, 0.5]]], dtype=np.float32)
    projection = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -11 / 9, -20 / 9], [0, 0, -1, 0]], dtype=np.float32)
    query = SnapQuery(points, triangle, projection, (100, 100))
    assert query.point_at((50, 50), GridSettings(visible=False)) == tuple(points[1])
