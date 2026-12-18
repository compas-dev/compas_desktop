"""Check the Core Scene to viewport boundary without a graphics context."""

from math import pi
from math import tau

import numpy as np
import pytest

from compas.colors import Color
from compas.colors import ColorMap
from compas.datastructures import Graph
from compas.datastructures import Mesh
from compas.datastructures import VolMesh
from compas.geometry import Arc
from compas.geometry import Bezier
from compas.geometry import Box
from compas.geometry import Capsule
from compas.geometry import Circle
from compas.geometry import Cone
from compas.geometry import ConicalSurface
from compas.geometry import Cylinder
from compas.geometry import CylindricalSurface
from compas.geometry import Ellipse
from compas.geometry import Frame
from compas.geometry import GaussianSplats
from compas.geometry import Hyperbola
from compas.geometry import Line
from compas.geometry import LineCurve
from compas.geometry import NurbsCurve
from compas.geometry import NurbsSurface
from compas.geometry import Parabola
from compas.geometry import PlanarRegion
from compas.geometry import PlanarSurface
from compas.geometry import Plane
from compas.geometry import Point
from compas.geometry import Pointcloud
from compas.geometry import Polygon
from compas.geometry import PolygonalSurface
from compas.geometry import Polyhedron
from compas.geometry import Polyline
from compas.geometry import Quaternion
from compas.geometry import Scale
from compas.geometry import Sphere
from compas.geometry import SphericalSurface
from compas.geometry import ToroidalSurface
from compas.geometry import Torus
from compas.geometry import Translation
from compas.geometry import Vector
from compas.scene import BoxObject
from compas.scene import ComponentAnchor
from compas.scene import CurveObject
from compas.scene import MeshObject
from compas.scene import Scene
from compas.scene import ShapeObject
from compas.scene import register_scene_operation
from compas_desktop import CutMode
from compas_desktop import CuttingPlane
from compas_desktop import GridSettings
from compas_desktop import ViewportConfig
from compas_desktop.__main__ import _example_document
from compas_desktop.editor import DocumentChange
from compas_desktop.editor import SceneDocument
from compas_desktop.interaction import Camera
from compas_desktop.interaction import View
from compas_desktop.mesh_colormap import map_vertex_colors
from compas_desktop.mesh_colormap import numeric_vertex_attributes
from compas_desktop.mesh_colormap import vertex_scalars
from compas_desktop.rendering import ComponentDrawing
from compas_desktop.rendering import MeshRenderer
from compas_desktop.rendering import ObjectDrawing
from compas_desktop.rendering import Primitive
from compas_desktop.rendering import ScenePresenter
from compas_desktop.rendering import SceneRenderer
from compas_desktop.rendering.scene_colors import channel_color
from compas_desktop.rendering.viewport_helpers import grid_vertices
from compas_desktop.rendering.window_picking import WindowPicker
from compas_desktop.theme import LIGHT_THEME


def test_mesh_vertex_colormap_handles_defaults_missing_values_and_fixed_ranges():
    mesh = Mesh(default_vertex_attributes={"stress": 5.0})
    mesh.add_vertex(key=2, stress=-5, label="left")
    mesh.add_vertex(key=5, stress=float("nan"))
    mesh.add_vertex(key=9)
    mesh.add_vertex(key=20, stress=15)
    assert numeric_vertex_attributes(mesh) == ("stress", "x", "y", "z")
    values = vertex_scalars(mesh, "stress")
    assert values == {2: -5, 9: 5, 20: 15}
    assert vertex_scalars(mesh, lambda key: key if key != 5 else None) == {2: 2, 9: 9, 20: 20}
    palette = ColorMap.from_mpl("viridis")
    colors = map_vertex_colors(values, palette, (0, 10), Color.white())
    assert [colors[key] for key in (2, 5, 9, 20)] == [palette(0.0), Color.white(), palette(0.5), palette(1.0)]
    assert map_vertex_colors({2: 12, 5: 12}, palette, None, None)[2] == palette(0.5)
    with pytest.raises(ValueError, match="minimum below the maximum"):
        map_vertex_colors(values, palette, (0, 0), None)


def test_mesh_conversion_keeps_occurrence_placement_and_visibility():
    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    scene.add(mesh)
    visible = scene.add(mesh)
    visible.transformation = Translation.from_vector([2, 0, 0])
    scene.add(mesh, show=False)

    vertices = SceneRenderer().draw(scene).vertices
    assert vertices.shape == (72, 6)
    np.testing.assert_allclose(vertices[:36, :3] + [2, 0, 0], vertices[36:, :3])
    assert mesh.number_of_faces() == 12


def test_gaussian_drawing_projects_rotated_axes_and_clips_splat_centers():
    half_turn = np.sqrt(0.5)
    splats = GaussianSplats(
        [[0, 0, 0], [-0.4, 0, 0]],
        [[0.15, 0.03, 0.05]] * 2,
        [[half_turn, 0, 0, half_turn]] * 2,
        [0.8, 0.8],
        [[[1, 0, 0]]] * 2,
    )
    scene = Scene()
    matrix = np.eye(4, dtype=np.float32)
    placement = Translation.from_vector([0.2, 0, 0]) * Scale.from_factors([2, 1, 1])
    occurrence = scene.add(splats, transformation=placement)
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    np.testing.assert_allclose(drawing.positions(), [[-0.78, -0.45, -0.15], [0.38, 0.45, 0.15]], atol=1e-6)
    assert drawing.pick(matrix, 60, 31, 100, 100) == occurrence.guid
    assert drawing.pick(matrix, 67, 50, 100, 100) == occurrence.guid
    assert drawing.pick(matrix, 74, 50, 100, 100) is None
    assert drawing.pick_window(matrix, (66, 31), (54, 34), 100, 100) == (occurrence.guid,)

    plane = Plane([0, 0, 0], [1, 0, 0])
    clipped = renderer.draw(scene, cut=(plane, CutMode.CLIP))
    assert clipped.pick(matrix, 60, 50, 100, 100) is None
    assert clipped.pick(matrix, 20, 50, 100, 100) == occurrence.guid
    assert not renderer.draw(scene, cut=(plane, CutMode.SECTION)).splats
    assert scene.object(occurrence.guid).item is splats


def test_plane_cut_shares_world_space_geometry_between_display_pick_and_snap():
    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 0, 0], [-1, 0, 0]], [[0, 1, 2, 3]])
    group = scene.add_group("Translated assembly")
    group.transformation = Translation.from_vector([0, 0.5, 0])
    surface = group.add(mesh, show_edges=False, show_vertices=True)
    stroke = scene.add(Line([-0.5, 0.75, 0], [0.8, 0.75, 0]))
    point = scene.add(Point(0.7, 0.7, 0))
    plane = Plane([0.25, 0, 0], [1, 0, 0])
    renderer = SceneRenderer()
    matrix = np.eye(4, dtype=np.float32)

    clipped = renderer.draw(scene, cut=(plane, CutMode.CLIP))
    assert clipped.object_guids == {surface.guid, stroke.guid}
    assert clipped.positions()[:, 0].max() == 0.25
    assert clipped.pick(matrix, 25, 50, 100, 100) == surface.guid
    assert clipped.pick(matrix, 80, 50, 100, 100) is None
    assert clipped.pick_window(matrix, (98, 10), (75, 75), 100, 100) == ()
    assert clipped.snap_point(matrix, (62.5, 25), (100, 100), GridSettings(visible=False)) == (0.25, 0.5, 0.0)
    assert clipped.snap_point(matrix, (100, 25), (100, 100), GridSettings(visible=False)) is None
    anchors = clipped.snap_query(matrix, (200, 200), associative=True)
    point_on_line, reference = anchors.anchor_at((120, 25))
    assert point_on_line == pytest.approx((0.2, 0.75, 0))
    assert reference.object_guid == stroke.guid and reference.parameter == pytest.approx(0.7 / 1.3)
    assert anchors.anchor_at((170, 30)) is None  # Both this end of the line and the standalone point were clipped.
    assert anchors.anchor_at((125, 50)) is None  # A new intersection has no source vertex key.

    reversed_cut = renderer.draw(scene, cut=(Plane(plane.point, [-1, 0, 0]), CutMode.CLIP))
    assert reversed_cut.object_guids == {surface.guid, stroke.guid, point.guid}
    assert reversed_cut.positions()[:, 0].min() == 0.25

    section = renderer.draw(scene, cut=(plane, CutMode.SECTION), wireframe=True)
    assert not len(section.vertices)
    assert section.object_guids == {surface.guid}
    assert np.all(section.positions()[:, 0] == 0.25)
    assert section.pick(matrix, 62.5, 50, 100, 100) == surface.guid
    assert section.snap_query(matrix, (100, 100), associative=True).anchor_at((62.5, 50)) is None


@pytest.mark.parametrize("wireframe", [False, True])
def test_styled_sections_fill_closed_areas_with_holes_and_follow_clips(wireframe):
    loops = [[(-r, -r), (r, -r), (r, r), (-r, r)] for r in (0.8, 0.3)]
    vertices = [[x, y, z] for loop in loops for z in (-0.5, 0.5) for x, y in loop]
    faces = [[base + key, base + following, base + following + 4, base + key + 4] for base in (0, 8) for key in range(4) for following in ((key + 1) % 4,)]
    scene = Scene()
    tube = scene.add(Mesh.from_vertices_and_faces(vertices, faces))
    sheet = scene.add(Mesh.from_vertices_and_faces([[0.95, -0.5, -0.4], [0.95, -0.5, 0.4], [0.95, 0.5, 0.4], [0.95, 0.5, -0.4]], [[0, 1, 2, 3]]))
    section = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Floor", line_weight=5, line_color=(0, 0, 1), fill_color=(1, 0, 0))
    renderer = SceneRenderer()
    drawing = renderer.draw(scene, cuts=(section,), wireframe=wireframe)
    (fill,) = [batch for batch in drawing.components if batch.primitive is Primitive.TRIANGLES]
    assert fill.guid == tube.guid
    assert np.all(fill.rows[:, 3:] == (1, 0, 0))
    outlines = [batch for batch in drawing.components if batch.primitive is Primitive.LINES]
    assert {batch.guid for batch in outlines} == {tube.guid, sheet.guid}
    assert all(batch.size == 5 and batch.round_caps and np.all(batch.rows[:, 3:] == (0, 0, 1)) for batch in outlines)
    triangles = fill.rows[:, :3].reshape(-1, 3, 3)
    areas = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1) / 2
    assert areas.sum() == pytest.approx(2.2)
    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 150, 100, 200, 200) == tube.guid
    assert drawing.pick(matrix, 100, 100, 200, 200) is None
    assert drawing.pick(matrix, 195, 48, 200, 200) == sheet.guid
    assert drawing.pick_window(matrix, (155, 105), (145, 95), 200, 200) == (tube.guid,)

    clip = CuttingPlane(Plane([0, 0, 0], [1, 0, 0]), CutMode.CLIP, "West side")
    clipped = renderer.draw(scene, cuts=(section, clip), wireframe=wireframe)
    (fill,) = [batch for batch in clipped.components if batch.primitive is Primitive.TRIANGLES]
    assert np.max(fill.rows[:, 0]) == 0
    assert clipped.pick(matrix, 50, 100, 200, 200) == tube.guid
    assert clipped.pick(matrix, 150, 100, 200, 200) is None


def test_associative_snap_converts_a_perspective_line_hit_to_its_source_parameter():
    scene = Scene()
    line = scene.add(Line([-1, 0, -1.5], [1, 0, 0.5]))
    matrix = np.eye(4, dtype=np.float32)
    matrix[3, 2:] = [0.5, 1]
    query = SceneRenderer().draw(scene).snap_query(matrix, (300, 200), associative=True)
    expected = np.array([*line.item.point_at(0.75), 1.0])
    clip = matrix @ expected
    point, anchor = query.anchor_at((150 * (1 + clip[0] / clip[3]), 104))
    assert anchor.object_guid == line.guid and anchor.parameter == pytest.approx(0.75)
    assert point == pytest.approx(expected[:3])


def test_associative_snap_keeps_mesh_and_volmesh_keys_on_drawn_components():
    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[-0.6, -0.5, 0], [-0.2, -0.5, 0], [-0.6, -0.1, 0]], [[0, 1, 2]])
    surface = scene.add(mesh, show_edges=True, show_faces=False, show_vertices=False)
    grid = VolMesh.from_meshgrid(1, 1, 1, 1, 1, 1)
    key = next(iter(grid.vertices()))
    x, y, z = grid.vertex_coordinates(key)
    solid = scene.add(grid, show_edges=False, show_faces=False, show_vertices=True, vertex_keys=[key], transformation=Translation.from_vector([0.5 - x, 0.5 - y, -z]))
    matrix = np.eye(4, dtype=np.float32)
    renderer = SceneRenderer()
    query = renderer.draw(scene).snap_query(matrix, (200, 200), associative=True)
    assert query.anchor_at((40, 150))[1] == ComponentAnchor(surface.guid, "vertex", 0)
    assert query.anchor_at((150, 50))[1] == ComponentAnchor(solid.guid, "vertex", key)
    isolated = renderer.draw(scene, include=frozenset({solid.guid})).snap_query(matrix, (200, 200), associative=True)
    assert isolated.anchor_at((40, 150)) is None


def test_plane_section_of_coplanar_face_omits_tessellation_diagonal():
    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], [[0, 1, 2, 3]])
    _ = scene.add(mesh)
    section = SceneRenderer().draw(scene, cut=(Plane.worldXY(), CutMode.SECTION))
    (contour,) = section.components
    segments = contour.rows[:, :3].reshape(-1, 2, 3)
    np.testing.assert_allclose(np.linalg.norm(segments[:, 0] - segments[:, 1], axis=1), [1, 1, 1, 1])


@pytest.mark.parametrize("wireframe", [False, True])
def test_multiple_clips_limit_the_drawing_and_section_to_the_shared_half_spaces(wireframe):
    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [[0, 1, 2, 3]])
    surface = scene.add(mesh, show_edges=False, show_vertices=False)
    planes = (
        (Plane([-0.5, 0, 0], [1, 0, 0]), CutMode.SECTION),
        (Plane([0, 0, 0], [1, 0, 0]), CutMode.CLIP),
        (Plane([0, 0, 0], [0, 1, 0]), CutMode.CLIP),
    )
    drawing = SceneRenderer().draw(scene, wireframe=wireframe, cuts=planes)
    assert drawing.object_guids == {surface.guid}
    np.testing.assert_allclose(drawing.positions().max(axis=0), [0, 0, 0])
    section = drawing.components[-1]
    np.testing.assert_allclose(section.rows[:, 0], -0.5)
    np.testing.assert_allclose([section.rows[:, 1].min(), section.rows[:, 1].max()], [-1, 0])
    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 25, 75, 100, 100) == surface.guid
    assert drawing.pick(matrix, 25, 25, 100, 100) is None
    assert drawing.snap_point(matrix, (25, 50), (100, 100), GridSettings(visible=False)) == (-0.5, 0, 0)


def test_window_picking_uses_drawn_primitives_and_all_channels_per_occurrence():
    scene = Scene(context="ViewerPrototype")
    inner = scene.add(Point(0, 0, 0), point_size=5)
    behind = scene.add(Point(0, 0, 0.5), point_size=5)
    wide = scene.add(Point(0.18, 0, 0), point_size=8)
    line = scene.add(Line([-0.9, 0.1, 0], [0.9, 0.1, 0]), stroke_width=2)
    face = scene.add(Mesh.from_vertices_and_faces([[-0.8, -0.7, 0.3], [0.8, -0.7, 0.3], [0, 0.8, 0.3]], [[0, 1, 2]]))
    scene.add(Circle(0.8))
    scene.add(Point(0, 0, 1.2))
    scene.add(Point(0, 0, 0), show=False)
    scene.add(Mesh.from_vertices_and_faces([[-0.2, 0, -0.1], [0.2, 0, -0.1], [0, 0, 0.2]], [[0, 1, 2]]), show_edges=False, show_vertices=False)
    corner = scene.add(Mesh.from_vertices_and_faces([[0.45, -0.8, 0], [0.8, -0.8, 0], [0.8, -0.45, 0]], [[0, 1, 2]]))
    drawing = SceneRenderer().draw(scene)
    matrix = np.eye(4, dtype=np.float32)
    start, end = (38, 38), (62, 62)

    assert set(drawing.pick_window(matrix, start, end, 100, 100)) == {inner.guid, behind.guid}
    assert set(drawing.pick_window(matrix, end, start, 100, 100)) == {inner.guid, behind.guid, wide.guid, line.guid, face.guid}
    # The rightmost triangle overlaps these bounds, but the triangle itself misses the window.
    assert corner.guid not in drawing.pick_window(matrix, (78, 75), (74, 73), 100, 100)

    scene = Scene(context="ViewerPrototype")
    circle = scene.add(Circle(0.8), show_center=True)
    drawing = SceneRenderer().draw(scene)
    assert drawing.pick_window(matrix, start, end, 100, 100) == ()
    assert drawing.pick_window(matrix, end, start, 100, 100) == (circle.guid,)

    scene = Scene(context="ViewerPrototype")
    scene.add(Point(1.1, 0, 0), point_size=40)
    drawing = SceneRenderer().draw(scene)
    assert drawing.pick_window(matrix, (100, 60), (95, 40), 100, 100) == ()


def test_window_picking_clips_strokes_and_faces_at_the_camera_depth_limits():
    scene = Scene(context="ViewerPrototype")
    stroke = scene.add(Line([-1, 0, -2], [1, 0, 0]), stroke_width=6)
    face = scene.add(Mesh.from_vertices_and_faces([[-1, -0.8, 2], [0.8, -0.8, 0], [0.8, 0.8, 0]], [[0, 1, 2]]))
    drawing = SceneRenderer().draw(scene)
    matrix = np.eye(4, dtype=np.float32)

    assert drawing.pick_window(matrix, (43, 80), (15, 20), 100, 100) == ()
    assert set(drawing.pick_window(matrix, (67, 76), (55, 37), 100, 100)) == {stroke.guid, face.guid}
    assert drawing.pick_window(matrix, (55, 51), (65, 52), 100, 100) == ()
    assert set(drawing.pick_window(matrix, (65, 52), (55, 51), 100, 100)) == {stroke.guid, face.guid}


def test_window_picking_filters_distant_batches_and_keeps_wide_and_near_clipped_strokes(monkeypatch):
    """Keep pixel-width and depth-clipped hits while filtering a distant stroke."""
    scene = Scene()
    near = scene.add(Line([0, 0, -1], [0.1, 0, 1]))
    wide = scene.add(Line([0.32, -0.2, 1], [0.32, 0.2, 1]), stroke_width=16)
    scene.add(Line([0.7, -0.2, 1], [0.7, 0.2, 1]), stroke_width=2)
    drawing = SceneRenderer().draw(scene)
    matrix = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -1], [0, 0, 1, 0]], dtype=np.float32)
    exact_matches = WindowPicker.matches
    tested = []

    def count_match(picker, positions, count, **kwargs):
        tested.append(positions)
        return exact_matches(picker, positions, count, **kwargs)

    monkeypatch.setattr(WindowPicker, "matches", count_match)
    assert drawing.pick_window(matrix, (60, 55), (45, 45), 100, 100) == (near.guid, wide.guid)
    assert len(tested) == 2


@pytest.mark.parametrize("crossing", [False, True])
def test_window_picking_accepts_contained_geometry_without_reordering_hits(monkeypatch, crossing):
    """Keep projection-degenerate and depth-clipped batches on the exact path."""
    scene = Scene()
    edge_on = scene.add(Mesh.from_vertices_and_faces([[0, -0.2, -0.1], [0, 0.2, -0.1], [0, -0.2, 0.2]], [[0, 1, 2]]), show_edges=True)
    box = scene.add(Box(0.2, 0.2, 0.2), transformation=Translation.from_vector([-0.15, 0, 0]))
    scene.add(Point(0, 0, 1.2))
    marker = scene.add(Point(0.2, 0, 0), point_size=6)
    stroke = scene.add(Line([-0.8, 0.2, 0], [0.8, 0.2, 0]))
    drawing = SceneRenderer().draw(scene)
    matrix = np.eye(4, dtype=np.float32)
    corners = ((30, 30), (70, 70))
    start, end = corners[::-1] if crossing else corners
    expected = (box.guid, edge_on.guid, marker.guid)
    if crossing:
        expected += (stroke.guid,)

    exact_matches = WindowPicker.matches
    tested = []

    def record_match(picker, positions, count, **kwargs):
        tested.append(positions)
        return exact_matches(picker, positions, count, **kwargs)

    monkeypatch.setattr(WindowPicker, "matches", record_match)
    assert drawing.pick_window(matrix, start, end, 100, 100) == expected
    span = drawing.ranges[box.guid]
    assert not any(np.shares_memory(positions, drawing.vertices[span.start : span.stop]) for positions in tested)

    classify = WindowPicker.classify_batches

    def classify_without_containment(picker, positions, padding, counts=None):
        return classify(picker, positions, padding)

    monkeypatch.setattr(WindowPicker, "classify_batches", classify_without_containment)
    assert drawing.pick_window(matrix, start, end, 100, 100) == expected


def test_click_filter_keeps_marker_width_and_nearby_line_endpoints(monkeypatch):
    """Filter a distant batch while preserving marker hits and thin-line fallback."""
    scene = Scene()
    stroke = scene.add(Line([-0.1, 0, 0], [0.5, 0, 0]), stroke_width=1)
    marker = scene.add(Point(-0.4, 0.4, 0), point_size=20)
    scene.add(Line([-0.8, -0.8, 0], [0.8, -0.8, 0]))
    drawing = SceneRenderer().draw(scene)
    matrix = np.eye(4, dtype=np.float32)
    exact_hit = ComponentDrawing._pick_hit
    tested = set()

    def record_hit(batch, *args):
        tested.add(batch.guid)
        return exact_hit(batch, *args)

    monkeypatch.setattr(ComponentDrawing, "_pick_hit", record_hit)
    assert drawing.pick(matrix, 77, 50, 100, 100) == stroke.guid
    assert drawing.pick(matrix, 39, 34, 100, 100) == marker.guid
    assert tested == {stroke.guid, marker.guid}


def test_mesh_drawing_uses_independent_component_sets_and_colors():
    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    edge = next(mesh.edges())
    face = next(mesh.faces())
    vertex = next(mesh.vertices())
    target = scene.add(
        mesh,
        show_edges=True,
        edge_keys=[edge],
        show_vertices=True,
        vertex_keys=[vertex],
        face_keys=[face],
        face_color=Color.red(),
        edge_color=Color.green(),
        vertex_color=Color.blue(),
    )
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    np.testing.assert_array_equal(drawing.vertices[:, 3:], [Color.red().rgb] * 3)
    lines, points = drawing.components
    np.testing.assert_array_equal(lines.rows[:, :3], mesh.edge_coordinates(edge))
    np.testing.assert_array_equal(lines.rows[:, 3:], [Color.green().rgb] * 2)
    np.testing.assert_array_equal(points.rows[0, :3], mesh.vertex_coordinates(vertex))
    np.testing.assert_array_equal(points.rows[0, 3:], Color.blue().rgb)
    target.show_edges = False
    target.show_faces = False
    target.show_vertices = False
    assert not renderer.draw(scene).object_guids
    assert target.edge_keys == [edge] and target.vertex_keys == [vertex] and target.face_keys == [face]
    target.show_vertices = True
    assert renderer.draw(scene).object_guids == {target.guid}


@pytest.mark.parametrize("position", [(4, -5, 6), (1, 2, 9), (1, 2, -3)])
def test_camera_looks_from_position_to_target(position):
    camera = Camera(View.FRONT, field_of_view=55)
    target = (1, 2, 3)
    settings = camera.settings.with_position(position, target)
    camera.set_settings(settings)
    assert camera.settings.view is View.PERSPECTIVE
    assert camera.settings.field_of_view == 55
    assert camera.settings.position == pytest.approx(position)
    clip = camera.matrix(800, 600) @ (*target, 1)
    np.testing.assert_allclose(clip[:2] / clip[3], (0, 0), atol=1e-6)
    with pytest.raises(ValueError, match="positive, finite distance"):
        settings.with_position(target, target)
    with pytest.raises(ValueError, match="three finite coordinates"):
        settings.with_position((1, 2, float("inf")), target)


def test_top_view_fits_geometry_in_a_portrait_viewport():
    camera = Camera()
    corners = np.array([[-3, -2, 1], [3, 2, 1]], dtype=np.float32)
    camera.fit(corners)
    camera.set_view(View.TOP)
    points = np.column_stack((corners, np.ones(2)))
    clip = points @ camera.matrix(240, 420).T
    assert np.max(np.abs(clip[:, :2] / clip[:, 3:])) < 1


def test_world_axes_follow_camera_orientation_without_pan_or_zoom():
    camera = Camera()
    for view, expected_axes in (
        (View.TOP, np.eye(3)),
        (View.FRONT, [[1, 0, 0], [0, 0, -1], [0, 1, 0]]),
        (View.RIGHT, [[0, 0, 1], [1, 0, 0], [0, 1, 0]]),
    ):
        camera.set_view(view)
        axes = camera.world_axes_in_view()
        np.testing.assert_allclose(axes, expected_axes, atol=1e-12)
        target, distance = camera.target.copy(), camera.distance
        camera.pan(20, 40, 640, 480)
        camera.zoom(3)
        assert not np.array_equal(camera.target, target)
        assert camera.distance < distance
        camera.orbit(30, 10)
        np.testing.assert_array_equal(camera.world_axes_in_view(), axes)

    camera.set_view(View.PERSPECTIVE)
    axes = camera.world_axes_in_view()
    camera.orbit(30, 10)
    assert not np.allclose(camera.world_axes_in_view(), axes)


@pytest.mark.parametrize("view", [View.PERSPECTIVE, View.FRONT])
@pytest.mark.parametrize(("size", "zoom_events"), [(1.0, 1), (0.002, 3)])
def test_zoom_out_keeps_the_full_world_grid_in_the_clip_volume(view, size, zoom_events):
    camera = Camera(view)
    center = np.array([0, 0, 4])
    scene = np.array([center - size / 2, center + size / 2], dtype=np.float32)
    config = ViewportConfig()
    guides = grid_vertices(config.grid_spacing, config.grid_steps, LIGHT_THEME)[:, :3]
    camera.fit(scene)
    fitted_distance = camera.distance
    camera.set_clip_bounds(scene, guides)
    np.testing.assert_array_equal(camera.target, center)
    assert camera.distance == fitted_distance

    for _ in range(zoom_events):
        camera.zoom(-20)

    positions = np.concatenate((scene, guides))
    points = np.column_stack((positions, np.ones(len(positions))))
    clip = points @ camera.matrix(800, 600).T
    assert np.all(clip[:, 3] > 0)
    assert np.max(np.abs(clip[:, :3] / clip[:, 3:])) < 1


def test_desktop_and_core_resolve_the_same_registered_handler():
    class WallObject(MeshObject):
        pass

    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    wall = WallObject(item=mesh, show_edges=False, show_vertices=False)
    scene.add_object(wall)
    fallback = SceneRenderer().draw(scene).vertices

    def draw_wall(owner, target: WallObject, runtime):
        assert owner is scene
        assert target is wall
        drawing = MeshRenderer.draw(target)
        drawing.faces[:, 3:] = [0, 1, 0]
        return [ObjectDrawing(drawing.faces, drawing.components)]

    assert not np.all(fallback[:, 3:] == [0, 1, 0])
    register_scene_operation("ViewerPrototype", WallObject, "draw", draw_wall)
    expected = np.broadcast_to([0, 1, 0], (36, 3))
    renderer = SceneRenderer()
    assert renderer.supports(WallObject)
    np.testing.assert_allclose(renderer.draw(scene).vertices[:, 3:], expected)
    np.testing.assert_allclose(SceneRenderer().draw(scene).vertices[:, 3:], expected)
    assert not renderer.draw(scene, wireframe=True).components
    (drawing,) = scene.draw()
    assert isinstance(drawing, ObjectDrawing)
    np.testing.assert_allclose(drawing.faces[:, 3:], expected)
    scene.clear(clear_scene=False)
    assert scene.objects == [wall]

    with pytest.raises(ValueError, match="already registered"):
        register_scene_operation("ViewerPrototype", WallObject, "draw", lambda scene, target, runtime: [])


@pytest.mark.parametrize("example", ["bundled", "masonry"])
def test_wireframe_sample_boxes_draw_their_twelve_original_edges(example, masonry_document):
    scene = _example_document().scene if example == "bundled" else masonry_document.scene
    boxes = [obj for obj in scene.objects if isinstance(obj, MeshObject)]
    assert boxes
    drawing = SceneRenderer().draw(scene, include=frozenset(obj.guid for obj in boxes), wireframe=True)
    strokes = [batch for batch in drawing.components if batch.primitive is Primitive.LINES]
    assert not len(drawing.vertices) and len(strokes) == len(boxes)

    for batch in strokes:
        assert batch.rows.shape == (24, 6)
        segments = batch.rows[:, :3].reshape(12, 2, 3)
        np.testing.assert_array_equal(np.count_nonzero(segments[:, 0] != segments[:, 1], axis=1), np.ones(12))


def test_polygonal_surface_uses_source_topology_for_drawing_and_picking():
    """Keep the shared edge of three faces and exclude triangulation edges."""
    surface = PolygonalSurface(
        [[-0.75, -0.5, 0], [0, -0.5, 0], [0.75, -0.5, 0], [-0.75, 0.5, 0], [0, 0.5, 0], [0.75, 0.5, 0], [0.25, 0, 0.5]],
        [[0, 1, 4, 3], [1, 2, 5, 4], [1, 4, 6]],
    )
    scene = Scene()
    target = scene.add(
        surface,
        show_edges=True,
        edge_keys=[(1, 4), (0, 4)],
        show_vertices=True,
        vertex_keys=[0],
        face_keys=[0],
        face_color={0: Color.red()},
        edge_color=Color.green(),
        vertex_color=Color.blue(),
    )
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    np.testing.assert_array_equal(drawing.vertices[:, 3:], [Color.red().rgb] * 6)
    lines, points = drawing.components
    np.testing.assert_array_equal(lines.rows[:, :3], [surface.vertices[1], surface.vertices[4]])
    np.testing.assert_array_equal(lines.rows[:, 3:], [Color.green().rgb] * 2)
    np.testing.assert_array_equal(points.rows[0, :3], surface.vertices[0])
    np.testing.assert_array_equal(points.rows[0, 3:], Color.blue().rgb)

    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 62.5, 100, 200, 200) == target.guid
    wireframe = renderer.draw(scene, wireframe=True)
    assert wireframe.pick(matrix, 62.5, 100, 200, 200) is None
    assert wireframe.pick(matrix, 100, 100, 200, 200) == target.guid
    assert sum(len(batch.rows) // 2 for batch in wireframe.components if batch.primitive is Primitive.LINES) == 4

    target.face_keys = []
    assert target.item is surface and len(renderer.draw(scene).vertices) == 15
    source_edges = renderer.draw(scene, wireframe=True).components
    assert sum(len(batch.rows) // 2 for batch in source_edges if batch.primitive is Primitive.LINES) == len(surface.edges) == 9


def test_unsupported_visible_objects_report_the_scene_object_type():
    scene = Scene(context="ViewerPrototype")
    target = scene.add(Quaternion(1, 0, 0, 0), name="Orientation data")
    with pytest.raises(TypeError, match=f"No renderer for {type(target).__name__} 'Orientation data'"):
        SceneRenderer().draw(scene)

    target.show = False
    assert SceneRenderer().draw(scene).vertices.shape == (0, 6)


def test_planar_region_draws_and_picks_both_loops_without_filling_the_hole():
    region = PlanarRegion(
        [[-0.8, -0.8, 0], [0.8, -0.8, 0], [0.8, 0.8, 0], [-0.8, 0.8, 0]],
        holes=[[[-0.2, -0.2, 0], [-0.2, 0.2, 0], [0.2, 0.2, 0], [0.2, -0.2, 0]]],
    )
    scene = Scene()
    target = scene.add(region, show_boundary=False)
    renderer = SceneRenderer()
    matrix = np.eye(4, dtype=np.float32)
    filled = renderer.draw(scene)
    assert target.item is region
    assert filled.vertices.shape == (24, 6)
    assert filled.pick(matrix, 75, 50, 100, 100) == target.guid
    assert filled.pick(matrix, 50, 50, 100, 100) is None

    wireframe = renderer.draw(scene, wireframe=True)
    assert wireframe.components[0].rows.shape == (16, 6)
    assert wireframe.pick(matrix, 60, 52, 100, 100) == target.guid
    assert wireframe.pick(matrix, 75, 50, 100, 100) is None
    target.show_fill, target.show_boundary = False, True
    boundary_only = renderer.draw(scene)
    assert len(boundary_only.vertices) == 0
    np.testing.assert_array_equal(boundary_only.components[0].rows, wireframe.components[0].rows)


def test_polyhedron_reuses_source_edges_and_vertex_adjacency():
    solid = Polyhedron.from_platonicsolid(6)
    scene = Scene()
    target = scene.add(solid, show_vertices=True)
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    assert target.item is solid
    assert drawing.vertices.shape == (36, 6)
    assert drawing.components[0].vertex_keys == tuple(range(8))
    assert drawing.face_vertex_keys[target.guid][:2] == (tuple(solid.faces[0]),) * 2

    wireframe = renderer.draw(scene, wireframe=True)
    outline = next(batch for batch in wireframe.components if batch.primitive is Primitive.LINES)
    assert outline.vertex_keys is not None
    edges = {tuple(sorted(edge)) for edge in zip(outline.vertex_keys[::2], outline.vertex_keys[1::2])}
    assert edges == {tuple(sorted(edge)) for edge in solid.edges}
    assert len(edges) == 12 and outline.rows.shape == (24, 6)


def test_pointcloud_instances_pick_independently_and_do_not_supply_measurement_snaps():
    cloud = Pointcloud([[-0.5, 0, 0], [-0.5, 0.2, 0]])
    scene = Scene()
    left = scene.add(cloud, point_size=7)
    right = scene.add(cloud, transformation=Translation.from_vector([1, 0, 0]))
    empty = scene.add(Pointcloud([]))
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    matrix = np.eye(4, dtype=np.float32)
    assert left.item is right.item is cloud
    assert empty.guid not in drawing.object_guids
    assert drawing.components[0].size == 7
    assert drawing.pick(matrix, 25, 50, 100, 100) == left.guid
    assert drawing.pick(matrix, 28, 47, 100, 100) is None
    assert drawing.pick(matrix, 75, 50, 100, 100) == right.guid
    assert drawing.snap_point(matrix, (25, 50), (100, 100), GridSettings(visible=False)) is None
    left.show_points = False
    assert renderer.draw(scene).object_guids == {right.guid}


def test_graph_draws_selected_nodes_and_edges_for_owner_picking():
    graph = Graph()
    graph.add_node("outside", x=-3)
    graph.add_node(("level", 2), x=-0.5, y=0, z=0.25)
    graph.add_node(7, x=0.5, z=0.25)
    graph.add_node("front-a", x=-0.7, z=-0.25)
    graph.add_node("front-b", x=0.2, z=-0.25)
    graph.add_edge("front-a", "front-b")
    scene = Scene()
    target = scene.add(
        graph,
        node_keys=["outside", ("level", 2), 7],
        node_color={("level", 2): Color.red()},
        node_size=10,
        edge_width=3,
        transformation=Translation.from_vector([0.25, 0, 0]),
    )
    renderer = SceneRenderer()
    matrix = np.eye(4, dtype=np.float32)
    drawing = renderer.draw(scene)
    edges, nodes = drawing.components
    assert edges.primitive is Primitive.LINES and edges.size == 3
    assert nodes.primitive is Primitive.POINTS and nodes.size == 10 and len(nodes.rows) == 3
    np.testing.assert_array_equal(nodes.rows[1], [-0.25, 0, 0.25, 1, 0, 0])
    assert drawing.pick(matrix, 37.5, 50, 100, 100) == target.guid
    assert drawing.pick(matrix, 59, 50, 100, 100) == target.guid
    assert renderer.draw(scene, wireframe=True).pick(matrix, 87.5, 50, 100, 100) == target.guid
    node, anchor = drawing.snap_query(matrix, (100, 100), associative=True).anchor_at((37.5, 50))
    assert anchor == ComponentAnchor(target.guid, "node", ("level", 2))
    assert tuple(anchor.resolve(scene)) == node
    assert drawing.snap_query(matrix, (100, 100), associative=True).anchor_at((87.5, 50)) is None

    cover = scene.add(Polygon([[-0.4, -0.1, -0.5], [-0.1, -0.1, -0.5], [-0.25, 0.15, -0.5]]))
    assert renderer.draw(scene).pick(matrix, 37.5, 50, 100, 100) == cover.guid
    assert renderer.draw(scene).snap_query(matrix, (100, 100), associative=True).anchor_at((37.5, 50)) is None
    cover.show = False
    target.show_nodes = False
    assert renderer.draw(scene).snap_query(matrix, (100, 100), associative=True).anchor_at((37.5, 50)) is None
    assert renderer.draw(scene).pick(matrix, 37.5, 50, 100, 100) == target.guid
    assert renderer.draw(scene).pick(matrix, 87.5, 50, 100, 100) is None
    target.show_edges = False
    assert renderer.draw(scene).pick(matrix, 37.5, 50, 100, 100) is None


@pytest.mark.parametrize(("middle_slice", "face_count", "edge_count"), [(False, 52, 75), (True, 20, 33)])
def test_volmesh_grid_draws_unique_faces_and_edges(middle_slice, face_count, edge_count):
    grid = VolMesh.from_meshgrid(3, 2, 2, 3, 2, 2)
    cells = [cell for cell in grid.cells() if not middle_slice or 1 < grid.cell_centroid(cell).x < 2]
    edges = [edge for cell in cells for edge in grid.cell_edges(cell)]
    scene = Scene()
    scene.add(grid, cell_keys=cells, edge_keys=[*edges, *(edge[::-1] for edge in edges)])
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    assert len(drawing.vertices) == face_count * 6
    triangles = {frozenset(map(tuple, triangle)) for triangle in drawing.vertices[:, :3].reshape(-1, 3, 3)}
    assert len(triangles) == face_count * 2
    (strokes,) = drawing.components
    assert strokes.primitive is Primitive.LINES and len(strokes.rows) == edge_count * 2
    segments = {frozenset(map(tuple, edge)) for edge in strokes.rows[:, :3].reshape(-1, 2, 3)}
    assert len(segments) == edge_count
    wireframe = renderer.draw(scene, wireframe=True)
    assert not len(wireframe.vertices) and len(wireframe.components) == 1
    np.testing.assert_array_equal(wireframe.components[0].rows, strokes.rows)


def test_volmesh_tetrahedra_keep_all_incident_faces_at_a_shared_edge():
    vertices = [[0, 0, -1], [0, 0, 1], [1, 0, 0], [-0.5, 1, 0], [-0.5, -1, 0]]
    cells = [[[b, c, d], [a, d, c], [a, b, d], [a, c, b]] for a, b, c, d in ((0, 1, 2, 3), (0, 1, 3, 4), (0, 1, 4, 2))]
    scene = Scene()
    target = scene.add(VolMesh.from_vertices_and_cells(vertices, cells), edge_keys=[(0, 1)], show_faces=False, show_cells=True)
    renderer = SceneRenderer()

    (edge,) = renderer.draw(scene).components
    supports = edge.edge_surfaces
    assert supports is not None and supports.offsets == (0, 3)
    assert set(map(tuple, supports.points)) == set(map(tuple, vertices[2:]))

    plane = Plane([0, 0, -0.1], [0, 0, 1])
    (clipped_edge,) = [batch for batch in renderer.draw(scene, cut=(plane, CutMode.CLIP)).components if batch.edge_surfaces is not None]
    np.testing.assert_allclose(clipped_edge.rows[:, 2], [-1.0, -0.1])
    assert clipped_edge.edge_surfaces.offsets == supports.offsets
    np.testing.assert_array_equal(clipped_edge.edge_surfaces.points, supports.points)

    target.cell_keys = [0]
    (selected_edge,) = renderer.draw(scene).components
    assert selected_edge.edge_surfaces.offsets == (0, 2)
    assert set(map(tuple, selected_edge.edge_surfaces.points)) == set(map(tuple, vertices[2:4]))
    assert all(batch.edge_surfaces is None for batch in renderer.draw(scene, wireframe=True).components)


def test_volmesh_vertex_channel_draws_each_selected_key_once():
    grid = VolMesh.from_meshgrid(2, 1, 1, 2, 1, 1)
    key = next(iter(grid.vertices()))
    scene = Scene()
    parent = scene.add_group("Moved", transformation=Translation.from_vector([0.25, 0, 0]))
    target = scene.add(grid, parent=parent, show_edges=False, show_cells=False, show_vertices=True, vertex_keys=[key, key, -1], vertex_color=Color.green(), vertex_size=10)
    renderer = SceneRenderer()
    matrix = np.eye(4, dtype=np.float32)
    drawing = renderer.draw(scene, wireframe=True)
    (markers,) = drawing.components
    assert not drawing.vertices.size and markers.primitive is Primitive.POINTS and markers.size == 10
    np.testing.assert_array_equal(markers.rows, [[0.25, 0, 0, 0, 1, 0]])
    assert drawing.pick(matrix, 62.5, 50, 100, 100) == target.guid
    target.show_vertices = False
    assert not renderer.draw(scene).object_guids


def test_volmesh_shared_face_appearance_and_wireframe_edge_union():
    grid = VolMesh.from_meshgrid(2, 1, 1, 2, 1, 1)
    first, second = grid.cells()
    shared = next(face for face in grid.cell_faces(first) if grid.halfface_opposite_halfface(face) is not None)
    opposite = grid.halfface_opposite_halfface(shared)
    scene = Scene()
    parent = scene.add_group("Volume", transformation=Translation.from_vector([1, 0, 0]))
    edge = next(iter(grid.edges()))
    target = scene.add(
        grid,
        parent=parent,
        transformation=Translation.from_vector([2, 0, 0]),
        cell_keys=[second, first],
        face_keys=[opposite, shared],
        edge_keys=[edge[::-1], edge],
        edge_color={edge[::-1]: Color.yellow()},
        cell_color={first: Color.red(), second: Color.blue()},
        face_color=Color.green(),
    )
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    assert len(drawing.vertices) == 66
    triangles = drawing.vertices.reshape(-1, 3, 6)
    interface = triangles[np.all(triangles[:, :, 0] == 4, axis=1)].reshape(-1, 6)
    np.testing.assert_array_equal(interface[:, 3:], [Color.red().rgb] * 6)
    (stroke,) = drawing.components
    np.testing.assert_array_equal(stroke.rows[:, 3:], [Color.yellow().rgb] * 2)

    target.cell_keys = [second]
    drawing = renderer.draw(scene)
    assert len(drawing.vertices) == 36
    triangles = drawing.vertices.reshape(-1, 3, 6)
    interface = triangles[np.all(triangles[:, :, 0] == 4, axis=1)].reshape(-1, 6)
    np.testing.assert_array_equal(interface[:, 3:], [Color.blue().rgb] * 6)

    target.show_faces = True
    drawing = renderer.draw(scene)
    assert len(drawing.vertices) == 36
    triangles = drawing.vertices.reshape(-1, 3, 6)
    interface = triangles[np.all(triangles[:, :, 0] == 4, axis=1)].reshape(-1, 6)
    np.testing.assert_array_equal(interface[:, 3:], [Color.green().rgb] * 6)
    target.show_cells = False
    drawing = renderer.draw(scene)
    assert len(drawing.vertices) == 6 and np.all(drawing.vertices[:, 0] == 4)
    np.testing.assert_array_equal(drawing.vertices[:, 3:], [Color.green().rgb] * 6)
    u, v, *_ = grid.halfface_vertices(shared)
    target.edge_keys = [(v, u), (u, v)]
    wireframe = renderer.draw(scene, wireframe=True)
    assert [len(batch.rows) for batch in wireframe.components] == [6, 2]


@pytest.mark.parametrize(
    ("shape", "triangles", "segments"),
    [(Box(), 12, 12), (Cylinder(1, 2), 32, 17), (Cone(1, 2), 16, 9), (Sphere(1), 80, 6), (Torus(2, 1), 96, 14), (Capsule(1, 2), 96, 7)],
)
def test_shapes_draw_analytic_fills_edges_and_seams(shape, triangles, segments):
    scene = Scene()
    target = scene.add(shape, u_resolution=8, v_resolution=6, edge_color=Color.green(), edge_width=3)
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    assert drawing.vertices.shape == (3 * triangles, 6)
    if isinstance(shape, Box):
        assert isinstance(target, BoxObject) and target.box is shape and not target.show_vertices
        assert drawing.normals is None
    else:
        assert isinstance(target, ShapeObject) and target.shape is shape
        np.testing.assert_allclose(np.linalg.norm(drawing.normals, axis=1), 1, atol=1e-6)
    (edges,) = drawing.components
    assert edges.guid == target.guid and edges.size == 3
    assert len(edges.rows) == 2 * segments
    np.testing.assert_array_equal(edges.rows[:, 3:], [Color.green().rgb] * len(edges.rows))
    pairs = edges.rows[:, :3].reshape(-1, 6)
    assert len(np.unique(pairs.round(6), axis=0)) == segments

    target.show_edges = False
    assert not renderer.draw(scene).components
    (outline,) = renderer.draw(scene, wireframe=True).components
    np.testing.assert_array_equal(outline.rows, edges.rows)
    target.show_fill = False
    assert not renderer.draw(scene).object_guids
    target.show_edges = True
    edge_only = renderer.draw(scene)
    assert not edge_only.vertices.size and edge_only.normals is None
    np.testing.assert_array_equal(edge_only.components[0].rows, edges.rows)


@pytest.mark.parametrize("shape", [Cylinder(1, 2), Cone(1, 2)])
def test_capped_shapes_keep_the_rim_sharp_under_nonuniform_scaling(shape):
    scene = Scene()
    parent = scene.add_group("Scaled", transformation=Scale.from_factors([2, 1, 3]))
    scene.add(shape, parent=parent, u_resolution=8, show_edges=False)
    drawing = SceneRenderer().draw(scene)
    corners = drawing.vertices[:, :3].reshape(-1, 3, 3)
    normals = drawing.normals.reshape(-1, 3, 3)
    caps = np.ptp(corners[:, :, 2], axis=1) == 0
    np.testing.assert_array_equal(normals[caps, :, :2], 0)
    np.testing.assert_array_equal(np.abs(normals[caps, :, 2]), 1)
    assert np.any(np.linalg.norm(normals[~caps, 1] - normals[~caps, 0], axis=1) > 0.1)
    ring = np.all(np.isclose(drawing.vertices[:, :3], [2, 0, -3 if isinstance(shape, Cylinder) else 0]), axis=1)
    assert len(np.unique(drawing.normals[ring].round(6), axis=0)) == 2


@pytest.mark.parametrize(
    ("shape", "triangles", "segments"),
    [(Box(2, 1, 0), 2, 4), (Box(2, 0, 0), 0, 1), (Box(0), 0, 0), (Capsule(1, 0), 80, 6), (Capsule(0, 2), 0, 1)],
)
def test_degenerate_shapes_draw_their_remaining_extent(shape, triangles, segments):
    scene = Scene()
    scene.add(shape, u_resolution=8, v_resolution=6)
    drawing = SceneRenderer().draw(scene)
    assert len(drawing.vertices) == 3 * triangles
    assert sum(len(batch.rows) for batch in drawing.components) == 2 * segments


@pytest.mark.parametrize(("dimensions", "vertices"), [((2, 2, 2), 8), ((2, 1, 0), 4), ((2, 0, 0), 2), ((0, 0, 0), 1)])
def test_box_corners_draw_independently_with_unique_source_keys(dimensions, vertices):
    scene = Scene()
    box = Box(*dimensions)
    group = scene.add_group("Assembly", transformation=Translation.from_vector([3, 4, 5]))
    target = scene.add(box, parent=group, show_vertices=True, show_edges=False, vertex_color=Color.green(), vertex_size=9)
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    (corners,) = drawing.components
    assert corners.primitive is Primitive.POINTS and corners.guid == target.guid and corners.size == 9
    assert corners.vertex_keys == tuple(range(vertices)) and len(corners.rows) == vertices
    expected = list(dict.fromkeys(tuple(point + [3, 4, 5]) for point in box.points))
    np.testing.assert_array_equal(corners.rows[:, :3], expected)
    np.testing.assert_array_equal(corners.rows[:, 3:], [Color.green().rgb] * vertices)
    for face in drawing.face_vertex_keys.get(target.guid, ()):
        assert len(face) == 4 and set(face) <= set(corners.vertex_keys)
    wireframe = renderer.draw(scene, wireframe=True)
    assert wireframe.components[-1].primitive is Primitive.POINTS
    target.show_fill = False
    assert renderer.draw(scene).object_guids == {target.guid}
    target.show_vertices = False
    assert not renderer.draw(scene).object_guids


def test_parametric_surface_fill_boundary_and_grid_are_independent_and_pickable():
    scene = Scene()
    patch = PlanarSurface(1, 1, frame=Frame([-0.6, -0.7, 0]))
    parent = scene.add_group("Surfaces", transformation=Translation.from_vector([0.1, 0.2, 0]))
    target = scene.add(
        patch,
        parent=parent,
        u_resolution=2,
        v_resolution=3,
        color=Color.red(),
        boundary_color=Color.blue(),
        boundary_width=2,
        isocurve_color=Color.green(),
        isocurve_width=3,
        show_isocurves=True,
    )
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    assert target.surface is patch
    assert drawing.vertices.shape == (36, 6)
    np.testing.assert_allclose(drawing.normals, [[0, 0, 1]] * 36)
    boundary, grid = drawing.components
    assert boundary.primitive is Primitive.LINES and boundary.size == 2 and boundary.rows.shape == (20, 6)
    assert grid.primitive is Primitive.LINES and grid.size == 3 and grid.rows.shape == (14, 6)
    np.testing.assert_array_equal(boundary.rows[:, 3:], [Color.blue().rgb] * 20)
    np.testing.assert_array_equal(grid.rows[:, 3:], [Color.green().rgb] * 14)
    for component in (boundary, grid):
        segments = component.rows[:, :3].reshape(-1, 2, 3)
        assert np.all(np.count_nonzero(segments[:, 1] - segments[:, 0], axis=1) == 1)

    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 75, 100, 200, 200) == target.guid
    target.show_fill = False
    assert renderer.draw(scene).pick(matrix, 75, 100, 200, 200) is None
    assert renderer.draw(scene).normals is None
    target.show_boundary = False
    assert renderer.draw(scene).pick(matrix, 50, 100, 200, 200) is None
    assert renderer.draw(scene).pick(matrix, 100, 100, 200, 200) == target.guid

    target.show_fill = True
    target.show_isocurves = False
    assert not renderer.draw(scene).components
    wireframe = renderer.draw(scene, wireframe=True)
    (outline,) = wireframe.components
    assert not wireframe.vertices.size
    assert wireframe.normals is None
    np.testing.assert_array_equal(outline.rows, boundary.rows)
    assert wireframe.pick(matrix, 50, 100, 200, 200) == target.guid
    assert wireframe.pick(matrix, 75, 100, 200, 200) is None


@pytest.mark.parametrize(
    ("surface", "boundary_segments", "isocurve_segments", "triangles"),
    [(CylindricalSurface(1), 8, 7, 12), (ConicalSurface(1, 2), 5, 7, 9), (SphericalSurface(1), 2, 7, 6), (ToroidalSurface(2, 1), 6, 12, 18)],
)
def test_coarse_periodic_surfaces_draw_each_seam_once_in_the_boundary_channel(surface, boundary_segments, isocurve_segments, triangles):
    scene = Scene()
    target = scene.add(surface, u_resolution=1, v_resolution=1, boundary_color=Color.blue(), isocurve_color=Color.green(), show_isocurves=True)
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    assert drawing.vertices.shape == (triangles * 3, 6)
    np.testing.assert_allclose(np.linalg.norm(drawing.normals, axis=1), 1)
    boundary, isocurves = drawing.components
    assert len(boundary.rows) == 2 * boundary_segments
    assert len(isocurves.rows) == 2 * isocurve_segments
    np.testing.assert_array_equal(boundary.rows[:, 3:], [Color.blue().rgb] * len(boundary.rows))
    np.testing.assert_array_equal(isocurves.rows[:, 3:], [Color.green().rgb] * len(isocurves.rows))
    segments = np.concatenate((boundary.rows[:, :3], isocurves.rows[:, :3])).reshape(-1, 6)
    assert len(np.unique(segments.round(6), axis=0)) == len(segments)

    target.show_boundary = False
    (interior,) = renderer.draw(scene).components
    np.testing.assert_array_equal(interior.rows, isocurves.rows)
    outline, _ = renderer.draw(scene, wireframe=True).components
    np.testing.assert_array_equal(outline.rows, boundary.rows)
    target.show_fill = False
    (interior,) = renderer.draw(scene, wireframe=True).components
    np.testing.assert_array_equal(interior.rows, isocurves.rows)


def test_nurbs_surface_uses_its_rational_geometry_and_native_parameter_domains():
    patch = NurbsSurface.from_parameters(
        [[[0, 0, 0], [1, 0, 0]], [[0, 1, 0], [1, 1, 1]]],
        [[1, 0.7], [1, 1]],
        [3, 8],
        [2, 4],
        [2, 2],
        [2, 2],
        1,
        1,
    )
    scene = Scene()
    target = scene.add(patch, u_resolution=4, v_resolution=2, show_isocurves=True)
    drawing = SceneRenderer().draw(scene)
    assert (patch.domain_u, patch.domain_v) == ((3.0, 8.0), (2.0, 4.0))
    assert target.surface is patch
    assert drawing.vertices.shape == (48, 6)
    expected = patch.point_at(5.5, 3)
    assert any(np.allclose(corner, list(expected)) for corner in drawing.vertices[:, :3])
    assert [len(batch.rows) for batch in drawing.components] == [24, 20]


@pytest.mark.parametrize("curve_type", [Bezier, LineCurve, NurbsCurve])
def test_parametric_curve_samples_its_domain_and_preserves_authored_channels(curve_type):
    points = [[-0.75, -0.25, 0], [0, 0.75, 0], [0.75, -0.25, 0]]
    if curve_type is NurbsCurve:
        curve = NurbsCurve.from_parameters(points, [1, 0.5, 1], [4, 8], [3, 3], 2)
        assert curve.domain == (4.0, 8.0)
    elif curve_type is LineCurve:
        curve = LineCurve(points[0], points[-1])
    else:
        curve = Bezier(points)
    scene = Scene()
    parent = scene.add_group("Curves", transformation=Translation.from_vector([0.1, 0.1, 0]))
    target = scene.add(curve, parent=parent, resolution=8, stroke_width=2, color=Color.red(), show_endpoints=True, endpoint_color=Color.blue(), endpoint_size=9)
    assert isinstance(target, CurveObject) and target.curve is curve
    renderer = SceneRenderer()
    matrix = np.eye(4, dtype=np.float32)
    start, end = curve.domain
    expected = [list(curve.point_at(parameter).transformed(target.worldtransformation)) for parameter in (start, (start + end) / 2, end)]

    for wireframe in (False, True):
        drawing = renderer.draw(scene, wireframe=wireframe)
        stroke, markers = drawing.components
        assert stroke.primitive is Primitive.LINES and stroke.size == 2 and stroke.rows.shape == (16, 6)
        assert markers.primitive is Primitive.POINTS and markers.size == 9
        np.testing.assert_allclose(stroke.rows[[0, 8, -1], :3], expected, atol=1e-7)
        np.testing.assert_allclose(markers.rows[:, :3], [expected[0], expected[-1]], atol=1e-7)
        np.testing.assert_array_equal(markers.rows[:, 3:], [Color.blue().rgb] * 2)
        x, y, _ = expected[1]
        assert drawing.pick(matrix, 100 * (1 + x), 100 * (1 - y), 200, 200) == target.guid

    target.show_stroke = False
    (markers,) = renderer.draw(scene).components
    np.testing.assert_allclose(markers.rows[:, :3], [expected[0], expected[-1]], atol=1e-7)
    target.show_endpoints = False
    assert not renderer.draw(scene).object_guids


@pytest.mark.parametrize(("start", "end"), [(0.2, 1.7), (1.7, 0.2), (0, tau - 1e-6), (tau, 0)])
def test_arc_preserves_endpoints_and_sweep_under_occurrence_placement(start, end):
    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Survey")
    group.transformation = Translation.from_vector([0.25, -0.15, 0.2])
    arc = Arc(0.65, start, end, frame=Frame([0.1, 0, 0], [0, 1, 0], [-1, 0, 0]))
    target = group.add(arc, color=Color.blue(), stroke_width=3)
    scene.add(Arc(1, 0.5, 0.5))
    renderer = SceneRenderer()
    expected = [list(arc.point_at(t).transformed(target.worldtransformation)) for t in (0, 1 / 128, 1)]

    for wireframe in (False, True):
        drawing = renderer.draw(scene, wireframe=wireframe)
        assert len(drawing.components) == 1
        assert not len(drawing.vertices) and drawing.object_guids == {target.guid}
        stroke = drawing.components[0]
        assert stroke.primitive is Primitive.LINES and stroke.size == 3
        np.testing.assert_allclose(stroke.rows[[0, 1, -1], :3], expected, atol=1e-7)
        np.testing.assert_allclose(stroke.rows[:, 3:], np.broadcast_to(channel_color(target, "stroke_color").rgb, (len(stroke.rows), 3)))
        if abs(end - start) == tau:
            np.testing.assert_array_equal(stroke.rows[0], stroke.rows[-1])
        else:
            assert not np.array_equal(stroke.rows[0], stroke.rows[-1])
    assert target.item is arc


@pytest.mark.parametrize("conic", [Parabola(0.6), Hyperbola(0.35, 0.24, branch=1), Hyperbola(0.35, 0.24, branch=-1)])
def test_unbounded_conic_drawing_uses_the_authored_ordered_span(conic):
    scene = Scene()
    group = scene.add_group("Survey", transformation=Translation.from_vector([0.1, -0.1, 0]))
    target = scene.add(conic, parent=group, start_parameter=0.8, end_parameter=-1.2, color=Color.red(), stroke_width=3, show_endpoints=True, endpoint_size=8)
    renderer = SceneRenderer()
    ends = [list(conic.point_at(parameter).transformed(target.worldtransformation)) for parameter in target.display_domain]
    midpoint = conic.point_at(0).transformed(target.worldtransformation)

    for wireframe in (False, True):
        drawing = renderer.draw(scene, wireframe=wireframe)
        stroke, markers = drawing.components
        assert drawing.object_guids == {target.guid}
        assert stroke.primitive is Primitive.LINES and stroke.size == 3
        assert markers.primitive is Primitive.POINTS and markers.size == 8
        np.testing.assert_allclose(stroke.rows[[0, -1], :3], ends, atol=1e-7)
        np.testing.assert_allclose(markers.rows[:, :3], ends, atol=1e-7)
        np.testing.assert_array_equal(markers.rows[:, 3:], [channel_color(target, "endpoint_color").rgb] * 2)
        assert drawing.pick(np.eye(4, dtype=np.float32), 100 * (1 + midpoint.x), 100 * (1 - midpoint.y), 200, 200) == target.guid

    target.show_endpoints = False
    assert len(renderer.draw(scene).components) == 1
    assert target.item is conic


def test_frame_axes_and_marker_follow_the_item_and_scene_placement():
    scene = Scene()
    group = scene.add_group("References", transformation=Translation.from_vector([1, 0, 0]))
    frame = Frame([0, 2, 0], [0, 1, 0], [-1, 0, 0])
    target = scene.add(frame, parent=group, axis_length=2, axis_width=3, show_origin=True, origin_color=Color.yellow(), origin_size=5)
    renderer = SceneRenderer()

    drawing = renderer.draw(scene, wireframe=True)
    origin, xaxis, yaxis, zaxis = drawing.components
    assert drawing.object_guids == {target.guid}
    np.testing.assert_array_equal(origin.rows, [[1, 2, 0, 1, 1, 0]])
    assert origin.primitive is Primitive.POINTS and origin.size == 5
    for batch, endpoint, rgb in zip((xaxis, yaxis, zaxis), ([1, 4, 0], [-1, 2, 0], [1, 2, 2]), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), strict=True):
        assert batch.primitive is Primitive.LINES and batch.size == 3
        np.testing.assert_array_equal(batch.rows, [[1, 2, 0, *rgb], [*endpoint, *rgb]])

    target.axis_length = 0
    (marker,) = renderer.draw(scene).components
    np.testing.assert_array_equal(marker.rows, origin.rows)
    assert target.item is frame


def test_plane_draws_its_base_point_and_perimeter_in_wireframe():
    scene = Scene()
    plane = Plane([0, 0, 0], [0, 0, 1])
    target = scene.add(
        plane, base_size=1, color=Color.blue(), boundary_color=Color.red(), normal_color=Color.yellow(), boundary_width=2, normal_width=3, base_point_color=Color.green()
    )
    renderer = SceneRenderer()
    matrix = np.eye(4, dtype=np.float32)
    drawing = renderer.draw(scene)
    assert drawing.vertices.shape == (6, 6)
    np.testing.assert_array_equal(drawing.vertices[:, 3:], np.tile([0, 0, 1], (6, 1)))
    assert drawing.pick(matrix, 100, 100, 200, 200) == target.guid
    base_point, boundary = drawing.components
    assert base_point.primitive is Primitive.POINTS and base_point.size == 6
    np.testing.assert_array_equal(base_point.rows, [[0, 0, 0, 0, 1, 0]])

    wireframe = renderer.draw(scene, wireframe=True)
    marker, perimeter = wireframe.components
    np.testing.assert_array_equal(marker.rows, base_point.rows)
    np.testing.assert_array_equal(perimeter.rows, boundary.rows)
    assert perimeter.rows.shape == (8, 6)
    assert wireframe.pick(matrix, 150, 100, 200, 200) == target.guid
    assert wireframe.pick(matrix, 100, 100, 200, 200) == target.guid
    assert wireframe.pick(matrix, 125, 125, 200, 200) is None
    edges = perimeter.rows[:, :3].reshape(4, 2, 3)
    np.testing.assert_allclose(np.linalg.norm(edges[:, 1] - edges[:, 0], axis=1), 1)

    target.show_base = False
    assert target.guid not in renderer.draw(scene).object_guids
    target.show_normal = True
    drawing = renderer.draw(scene)
    assert not len(drawing.vertices)
    (normal,) = drawing.components
    assert normal.arrowhead and normal.size == 3
    np.testing.assert_array_equal(normal.rows[:, 3:], [Color.yellow().rgb] * 2)
    np.testing.assert_array_equal(normal.rows[:, :3], [[0, 0, 0], [0, 0, 1]])
    assert target.item is plane


def test_vector_draws_its_anchored_direction_and_handles_zero_length():
    scene = Scene()
    group = scene.add_group("References", transformation=Translation.from_vector([-0.5, 0, 0]))
    vector = Vector(1, 0, 0)
    target = scene.add(vector, parent=group, anchor=Point(0, 0, 0), color=Color.red(), stroke_width=3)
    zero = scene.add(Vector(0, 0, 0), anchor=Point(-0.8, -0.8, 0), show_anchor=True, anchor_size=8, anchor_color=Color.blue())
    drawing = SceneRenderer().draw(scene)
    shaft, origin = drawing.components
    assert drawing.object_guids == {target.guid, zero.guid}
    np.testing.assert_array_equal(shaft.rows, [[-0.5, 0, 0, 1, 0, 0], [0.5, 0, 0, 1, 0, 0]])
    assert origin.primitive is Primitive.POINTS and origin.size == 8
    matrix = np.eye(4, dtype=np.float32)
    (head,) = drawing.arrowheads(matrix, (200, 200))
    assert head.guid == target.guid and shaft.arrowhead
    np.testing.assert_array_equal(head.polygon, [[150, 100], [138, 105], [138, 95]])
    assert drawing.pick(matrix, 140, 96, 200, 200) == target.guid
    assert drawing.pick(matrix, 100, 100, 200, 200) == target.guid
    assert drawing.pick_window(matrix, (142, 97), (139, 94), 200, 200) == (target.guid,)
    assert drawing.pick_window(matrix, (48, 98), (155, 103), 200, 200) == ()
    matrix[0, 0] = 0.5
    (zoomed_head,) = drawing.arrowheads(matrix, (200, 200))
    np.testing.assert_array_equal(head.polygon - head.polygon[0], zoomed_head.polygon - zoomed_head.polygon[0])
    assert target.item is vector and target.anchor == Point(0, 0, 0)


def test_arc_picks_the_open_stroke_and_leaves_the_gap_and_interior_empty():
    scene = Scene(context="ViewerPrototype")
    target = scene.add(Arc(0.6, 0, pi))
    drawing = SceneRenderer().draw(scene)
    matrix = np.eye(4, dtype=np.float32)

    assert drawing.pick(matrix, 50, 20, 100, 100) == target.guid
    assert drawing.pick(matrix, 50, 80, 100, 100) is None
    assert drawing.pick(matrix, 50, 50, 100, 100) is None


@pytest.mark.parametrize(("sweep", "parameters"), [(0, [0]), (pi, [0, 1]), (tau - 1e-6, [0, 1]), (tau, [0])])
def test_arc_endpoint_markers_use_only_distinct_endpoints(sweep, parameters):
    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Survey")
    group.transformation = Translation.from_vector([0.25, -0.15, 0.2])
    arc = Arc(0.65, 0, sweep)
    target = group.add(arc, color=Color.blue(), show_endpoints=True, endpoint_size=8)
    expected = [list(arc.point_at(t).transformed(target.worldtransformation)) for t in parameters]
    renderer = SceneRenderer()

    for wireframe in (False, True):
        drawing = renderer.draw(scene, wireframe=wireframe)
        markers = [batch for batch in drawing.components if batch.primitive is Primitive.POINTS]
        assert len(markers) == 1
        marker = markers[0]
        assert marker.guid == target.guid and marker.size == 8
        np.testing.assert_allclose(marker.rows[:, :3], expected, atol=1e-7)
        np.testing.assert_allclose(marker.rows[:, 3:], np.broadcast_to(channel_color(target, "endpoint_color").rgb, (len(parameters), 3)))

    target.update_editable_attribute("show_endpoints", False)
    assert all(batch.primitive is Primitive.LINES for batch in renderer.draw(scene).components)


def test_polyline_keeps_original_segments_and_owner_in_all_modes():
    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Survey")
    group.transformation = Translation.from_vector([0.25, 0, 0])
    path = Polyline([[-0.75, -0.3, 0], [-0.25, -0.3, 0], [-0.25, 0.3, 0]])
    occurrence = group.add(path, color=Color.blue(), stroke_width=3.0)
    scene.add(Polyline([]))
    scene.add(Polyline([[0, 0, 0]]))
    renderer = SceneRenderer()

    for wireframe in (False, True):
        drawing = renderer.draw(scene, wireframe=wireframe)
        assert drawing.object_guids == {occurrence.guid}
        assert len(drawing.components) == 1
        batch = drawing.components[0]
        assert batch.primitive is Primitive.LINES and batch.size == 3.0
        np.testing.assert_allclose(batch.rows[:, :3], [[-0.5, -0.3, 0], [0, -0.3, 0], [0, -0.3, 0], [0, 0.3, 0]])
        np.testing.assert_allclose(batch.rows[:, 3:], np.broadcast_to(channel_color(occurrence, "stroke_color").rgb, (4, 3)))
        matrix = np.eye(4, dtype=np.float32)
        assert drawing.pick(matrix, 50, 42, 100, 100) == occurrence.guid
        assert drawing.pick(matrix, 38, 50, 100, 100) is None


def test_concave_polygon_picks_fill_and_preserves_the_original_perimeter():
    scene = Scene(context="ViewerPrototype")
    polygon = Polygon([[-0.8, -0.8, 0], [0.8, -0.8, 0], [0.8, 0, 0], [0, 0, 0], [0, 0.8, 0], [-0.8, 0.8, 0]])
    occurrence = scene.add(polygon, color=Color.red(), boundary_color=Color.blue(), boundary_width=4)
    renderer = SceneRenderer()
    matrix = np.eye(4, dtype=np.float32)

    lit = renderer.draw(scene)
    assert lit.ranges[occurrence.guid] == range(12)
    np.testing.assert_allclose(lit.vertices[:, 3:], np.broadcast_to(Color.red().rgb, (12, 3)))
    assert lit.pick(matrix, 30, 30, 100, 100) == occurrence.guid
    assert lit.pick(matrix, 70, 30, 100, 100) is None

    for show_boundary in (True, False):
        occurrence.show_boundary = show_boundary
        wireframe = renderer.draw(scene, wireframe=True)
        assert not len(wireframe.vertices)
        assert len(wireframe.components) == 1
        perimeter = wireframe.components[0]
        assert perimeter.guid == occurrence.guid and perimeter.size == 4
        segments = [[list(a), list(b)] for a, b in zip(polygon.points, [*polygon.points[1:], polygon.points[0]])]
        np.testing.assert_allclose(perimeter.rows[:, :3].reshape(-1, 2, 3), segments)
        np.testing.assert_allclose(perimeter.rows[:, 3:], np.broadcast_to(Color.blue().rgb, (12, 3)))
        assert wireframe.pick(matrix, 10, 30, 100, 100) == occurrence.guid
        assert wireframe.pick(matrix, 30, 30, 100, 100) is None

    occurrence.show_fill = False
    assert not renderer.draw(scene).object_guids
    occurrence.show_boundary = True
    boundary = renderer.draw(scene)
    assert not len(boundary.vertices) and boundary.object_guids == {occurrence.guid}


def test_line_drawing_uses_original_endpoints_and_pick_tolerance():
    scene = Scene()
    group = scene.add_group("Survey", transformation=Translation.from_vector([0.25, 0.25, 0]))
    line = Line([-0.5, 0, 0], [0.5, 0, 0])
    occurrence = scene.add(line, parent=group, color=Color.blue())
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    (stroke,) = drawing.components

    assert stroke.primitive is Primitive.LINES and stroke.size == 1
    rgb = channel_color(occurrence, "stroke_color").rgb
    np.testing.assert_array_equal(stroke.rows, [[-0.25, 0.25, 0, *rgb], [0.75, 0.25, 0, *rgb]])
    assert occurrence.item is line and list(line.start) == [-0.5, 0, 0]
    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 125, 78, 200, 200) == occurrence.guid
    assert drawing.pick(matrix, 125, 80, 200, 200) is None

    group.show = False
    assert not renderer.draw(scene).components


def test_point_drawing_uses_core_placement_appearance_and_visibility():
    scene = Scene()
    group = scene.add_group("Survey")
    group.transformation = Translation.from_vector([0.25, 0, 0])
    point = Point(0, 0, 0)
    target = scene.add(point, parent=group, color=Color.blue(), point_size=10)
    renderer = SceneRenderer()

    drawing = renderer.draw(scene)
    (marker,) = drawing.components
    assert marker.size == 10
    np.testing.assert_array_equal(marker.rows, [[0.25, 0, 0, 0, 0, 1]])
    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 125, 100, 200, 200) == target.guid
    assert drawing.pick(matrix, 129, 96, 200, 200) is None
    assert drawing.pick_window(matrix, (130, 96), (129, 95), 200, 200) == ()
    assert drawing.pick_window(matrix, (130, 101), (129, 99), 200, 200) == (target.guid,)
    assert drawing.pick_window(matrix, (120, 95), (130, 105), 200, 200) == (target.guid,)
    assert point == Point(0, 0, 0)

    group.show = False
    assert not renderer.draw(scene).components


@pytest.mark.parametrize("conic", [Circle(0.5), Ellipse(0.5, 0.24)])
def test_closed_conic_drawing_keeps_analytic_binding_and_projects_each_enabled_channel(conic):
    scene = Scene()
    group = scene.add_group("Survey", transformation=Translation.from_vector([0.25, 0, 0]))
    target = scene.add(conic, parent=group, color=Color.red(), center_color=Color.blue(), center_size=8)
    renderer = SceneRenderer()
    drawing = renderer.draw(scene)
    (stroke,) = drawing.components
    assert stroke.primitive is Primitive.LINES and stroke.size == 1
    samples = conic.to_polyline().points
    assert len(stroke.rows) == 2 * (len(samples) - 1)
    np.testing.assert_allclose(stroke.rows[[0, -1], :3], [[0.75, 0, 0], [0.75, 0, 0]])
    assert stroke.rows[:, 1].max() == pytest.approx(conic.point_at(0.25).y)
    np.testing.assert_allclose(stroke.rows[0, 3:], channel_color(target, "stroke_color").rgb)
    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 175, 100, 200, 200) == target.guid
    assert drawing.pick(matrix, 178, 100, 200, 200) == target.guid
    assert drawing.pick(matrix, 180, 100, 200, 200) is None
    assert drawing.pick(matrix, 125, 100, 200, 200) is None

    point = scene.add(Point(0.78, 0, 0.1))
    drawing = renderer.draw(scene)
    assert drawing.pick(matrix, 178, 100, 200, 200) == point.guid
    point.show = False

    target.show_stroke = False
    target.show_center = True
    drawing = renderer.draw(scene)
    (center,) = drawing.components
    assert center.primitive is Primitive.POINTS and center.size == 8
    np.testing.assert_array_equal(center.rows, [[0.25, 0, 0, 0, 0, 1]])
    assert drawing.pick(matrix, 125, 100, 200, 200) == target.guid
    assert drawing.pick(matrix, 175, 100, 200, 200) is None
    assert drawing.pick(matrix, 178, 100, 200, 200) is None
    assert target.item is conic and conic.center == Point(0, 0, 0)


def test_picking_returns_foreground_object_and_ignores_empty_pixels():
    scene = Scene(context="ViewerPrototype")
    triangle = Mesh.from_vertices_and_faces([[-0.5, -0.5, 0], [0.5, -0.5, 0], [0, 0.5, 0]], [[0, 1, 2]])
    scene.add(triangle, name="Back")
    front = scene.add(triangle, name="Front")
    front.transformation = Translation.from_vector([0, 0, -0.5])
    drawing = SceneRenderer().draw(scene)
    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 50, 50, 100, 100) == front.guid
    assert drawing.pick(matrix, 5, 5, 100, 100) is None
    assert drawing.pick(matrix, -1, 50, 100, 100) is None


def test_groups_highlight_drawable_descendants_without_own_geometry():
    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    group = scene.add_group("Building")
    branch = scene.add_group("Floor", parent=group)
    child = branch.add(mesh, name="Child")
    other = scene.add(mesh, name="Independent")
    presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())

    assert set(presenter.drawing.ranges) == {child.guid, other.guid}
    assert presenter.highlighted_objects((group.guid, child.guid)) == (child.guid,)

    group.show = False
    presenter.refresh(DocumentChange.SCENE)
    assert set(presenter.drawing.ranges) == {other.guid}
    assert presenter.highlighted_objects((group.guid, other.guid)) == (other.guid,)


def test_mesh_placement_reuses_precise_local_geometry_and_rebuilds_active_cut(monkeypatch):
    """Keep cached source geometry precise, and rebuild when clipping changes topology."""
    scene = Scene()
    coordinate = 1e8
    mesh = Mesh.from_vertices_and_faces([[coordinate, 0, 0], [coordinate + 1, 0, 0], [coordinate, 1, 0]], [[0, 1, 2]])
    assembly = scene.add_group("Assembly")
    mesh_object = assembly.add(mesh, show_edges=False, show_vertices=False)
    presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
    previous = presenter.drawing

    def unexpected_prepare(target):
        pytest.fail("A placement edit should reuse the local mesh template.")

    with monkeypatch.context() as context:
        context.setattr(MeshRenderer, "prepare", unexpected_prepare)
        assembly.transformation = Translation.from_vector([-coordinate, 0, -1])
        assert presenter.refresh(DocumentChange.PLACEMENT)
        assert presenter.placement_updates == {mesh_object.guid}
        np.testing.assert_array_equal(presenter.drawing.vertices[:, :3], [[0, 0, -1], [1, 0, -1], [0, 1, -1]])
        np.testing.assert_array_equal(previous.vertices[:, 0], [coordinate, coordinate, coordinate])
        assert presenter.drawing.anchors[0].keys == (0, 1, 2)

    presenter.set_cutting_planes([CuttingPlane(Plane.worldXY(), CutMode.CLIP, "Level cut")])
    assert presenter.drawing.object_guids == {mesh_object.guid}
    assembly.transformation = Translation.from_vector([-coordinate, 0, 1])
    assert presenter.refresh(DocumentChange.PLACEMENT)
    assert presenter.placement_updates is None
    assert not presenter.drawing.object_guids


def test_world_grid_has_fixed_extent_and_separate_colored_axes():
    defaults = ViewportConfig()
    vertices = grid_vertices(defaults.grid_spacing, defaults.grid_steps, LIGHT_THEME)
    expected_axes = [[-10, 0], [10, 0], [0, -10], [0, 10]]
    np.testing.assert_array_equal(vertices[-4:, :2], expected_axes)
    np.testing.assert_allclose(vertices[-4:, 3:], [LIGHT_THEME.x_axis] * 2 + [LIGHT_THEME.y_axis] * 2)
    regular_lines = vertices[:-4, :2].reshape(-1, 2, 2)
    assert len(regular_lines) == 40
    assert not np.any((regular_lines == 0).all(axis=1))
    np.testing.assert_array_equal(vertices[:, :2].min(axis=0), [-10, -10])
    np.testing.assert_array_equal(vertices[:, :2].max(axis=0), [10, 10])

    scaled = grid_vertices(0.5, 3, LIGHT_THEME)
    np.testing.assert_array_equal(scaled[:, :2].max(axis=0), [1.5, 1.5])
