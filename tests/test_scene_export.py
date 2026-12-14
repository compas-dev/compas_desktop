"""Exercise lossless scene exchange and rendered geometry exports."""

import json

import pytest

from compas.colors import Color
from compas.files import read_gltf
from compas.geometry import Box
from compas.geometry import Line
from compas.geometry import Point
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop.persistence import export_scene
from compas_desktop.persistence import load_scene_json


def test_json_export_preserves_bound_items_and_standalone_selection(tmp_path):
    scene = Scene("Survey")
    parent = scene.add_group("Outer", transformation=Translation.from_vector([10, 0, 0]))
    group = scene.add_group("Inner", parent=parent, transformation=Translation.from_vector([0, 20, 0]))
    shared = Point(1, 2, 3)
    marker = scene.add(shared, parent=group, color=Color.red())
    hidden = scene.add(shared, parent=group, show=False)
    outside = scene.add(Point(4, 5, 6))
    unplaced = Point(9, 9, 9)
    document = SceneDocument(scene, item_store={unplaced.guid: unplaced})

    full_path = tmp_path / "full.json"
    export_scene(document.scene, full_path)
    full = load_scene_json(full_path)
    assert unplaced.guid not in full.item_store
    assert full.object(parent.guid).children == (full.object(group.guid),)
    assert full.object(outside.guid).item == outside.item

    selected_path = tmp_path / "selected.json"
    export_scene(scene, selected_path, selection=[marker.guid, group.guid])
    selected = load_scene_json(selected_path)
    assert selected.root.children == (selected.object(group.guid),)
    assert list(selected.item_store) == [shared.guid]
    assert selected.object(marker.guid).item is selected.object(hidden.guid).item
    assert selected.object(marker.guid).worldtransformation == marker.worldtransformation
    assert selected.object(marker.guid).color == Color.red()
    assert selected.object(hidden.guid).show is False
    assert group.parent is parent


def test_scene_gltf_writes_visible_primitives_and_rotates_to_y_up(tmp_path):
    scene = Scene("Survey")
    group = scene.add_group("Assembly", transformation=Translation.from_vector([10, 0, 0]))
    scene.add(Point(1, 2, 3), parent=group, name="Marker", color=Color.red(), opacity=0.5)
    scene.add(Line([0, 0, 0], [1, 0, 0]), parent=group, name="Stroke")
    scene.add(Box(1, 1, 1).to_polygonal_surface().to_mesh(), parent=group, name="Surface")
    scene.add(Point(1, 2, 3), name="Outside selection")
    scene.add(Point(1, 2, 3), parent=group, name="Hidden point", show=False)
    path = tmp_path / "selected.gltf"
    export_scene(scene, path, selection=[group.guid])

    raw = json.loads(path.read_text())
    assert raw["buffers"][0]["uri"].startswith("data:")
    document = read_gltf(path)
    nodes = {node.name: node for node in document.nodes.values()}
    assert set(nodes) == {"Assembly", "Marker", "Stroke", "Surface", "Hidden point"}
    assert nodes["Marker"].key in nodes["Assembly"].children
    marker = document.meshes[nodes["Marker"].mesh_key].primitive_data_list[0]
    assert marker.mode == 0
    assert marker.attributes["POSITION"][0] == pytest.approx([11, 3, -2])
    assert marker.attributes["COLOR_0"][0] == pytest.approx([1, 0, 0])
    assert document.materials[marker.material].pbr_metallic_roughness.base_color_factor[3] == 0.5
    assert document.meshes[nodes["Stroke"].mesh_key].primitive_data_list[0].mode == 1
    assert document.meshes[nodes["Surface"].mesh_key].primitive_data_list[0].mode == 4
    assert nodes["Hidden point"].mesh_key is None


@pytest.mark.parametrize("suffix", [".usda", ".usd"])
def test_scene_usd_writes_visible_points_curves_and_meshes(tmp_path, suffix):
    scene = Scene("Survey")
    scene.add(Point(1, 2, 3), name="Marker", opacity=0.5)
    scene.add(Line([0, 0, 0], [1, 0, 0]), name="Stroke")
    scene.add(Box(1, 1, 1).to_polygonal_surface().to_mesh(), name="Surface")
    path = tmp_path / ("scene" + suffix)
    export_scene(scene, path)

    text = path.read_text()
    assert text.startswith("#usda 1.0\n")
    assert 'upAxis = "Z"' in text
    assert 'def Points "Geometry_0"' in text
    assert 'def BasisCurves "Geometry_0"' in text
    assert 'def Mesh "Geometry_0"' in text
    assert "point3f[] points = [(1.0, 2.0, 3.0)]" in text
    assert "float[] primvars:displayOpacity = [0.5]" in text


def test_invalid_export_preserves_destination(tmp_path):
    scene = Scene("Survey")
    scene.add_reference(Point(1, 2, 3).guid, name="Unbound")
    path = tmp_path / "scene.json"
    path.write_text("existing export")
    with pytest.raises(ValueError, match="Unbound"):
        export_scene(scene, path)
    assert path.read_text() == "existing export"
