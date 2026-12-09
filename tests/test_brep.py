"""Verify the BRep scene, renderer, and archive contract with Open CASCADE."""

import numpy as np
import pytest

from compas.colors import Color
from compas.geometry import Brep
from compas.geometry import Cylinder
from compas.scene import BrepObject
from compas.scene import GeometryObject
from compas.scene import Scene
from compas_viewer_prototype import SceneDocument
from compas_viewer_prototype.persistence import SceneFileStore
from compas_viewer_prototype.rendering import Primitive
from compas_viewer_prototype.rendering import SceneRenderer


def test_capped_brep_has_smooth_sides_and_sharp_rims():
    pytest.importorskip("compas_occ")
    pytest.importorskip("OCC.Core.BRep")
    scene = Scene()
    brep = Brep.from_cylinder(Cylinder(1, 2))
    target = scene.add(brep)
    drawing = SceneRenderer().draw(scene)
    assert isinstance(target, BrepObject) and target.brep is brep
    assert not drawing.components
    positions = drawing.vertices[:, :3]
    np.testing.assert_allclose(np.linalg.norm(drawing.normals, axis=1), 1, atol=1e-6)
    top_rim = np.isclose(positions[:, 2], 1) & np.isclose(np.linalg.norm(positions[:, :2], axis=1), 1)
    alignment = np.abs(drawing.normals[top_rim, 2])
    assert np.any(alignment < 1e-6) and np.any(alignment > 1 - 1e-6)
    normals = drawing.normals.reshape(-1, 3, 3)
    assert np.any(np.linalg.norm(normals[:, 0] - normals[:, 1], axis=1) > 0.01)


def test_brep_archive_preserves_trimmed_topology_and_legacy_binding(tmp_path):
    pytest.importorskip("compas_occ")
    pytest.importorskip("OCC.Core.BRep")
    from docs.examples.breps import brep_scene

    scene = brep_scene()
    _, trimmed = scene.objects
    legacy = scene.add_object(GeometryObject(item=trimmed.brep, show=False))
    trimmed.show_edges = True
    trimmed.show_vertices = True
    store = SceneFileStore(brep_backend="occ")
    path = tmp_path / "breps.compasscene"
    store.save(SceneDocument(scene), path)
    loaded = store.load(path).scene
    restored = loaded.object(trimmed.guid)
    old = loaded.object(legacy.guid)
    assert isinstance(restored, BrepObject) and type(old) is GeometryObject
    assert restored.brep is old.geometry and restored.brep.guid == trimmed.brep.guid
    assert restored.brep.units == "mm" and len(restored.brep.faces[0].loops) == 2
    assert restored.brep.area == pytest.approx(trimmed.brep.area)
    assert restored.show_edges and restored.show_vertices and restored.vertex_color == Color.from_hex("#FFCC80")

    renderer = SceneRenderer()
    drawing = renderer.draw(loaded, include=frozenset({restored.guid}))
    edges, markers = drawing.components
    assert edges.primitive is Primitive.LINES and markers.primitive is Primitive.POINTS
    assert {edges.guid, markers.guid} == {restored.guid}
    assert len(markers.rows) == len(restored.brep.points) == 2
    assert len(edges.rows) > len(markers.rows)
    np.testing.assert_allclose(markers.rows[:, :3], [tuple(point.transformed(restored.worldtransformation)) for point in restored.brep.points])
    wireframe = renderer.draw(loaded, include=frozenset({restored.guid}), wireframe=True)
    np.testing.assert_array_equal(wireframe.components[0].rows, edges.rows)
    old.show = True
    assert renderer.draw(loaded, include=frozenset({old.guid})).vertices.shape == drawing.vertices.shape
