"""Round-trip scene documents through the file adapter."""

import json
from uuid import uuid4
from zipfile import ZipFile

import pytest

from compas.data import json_dumps
from compas.data import json_loads
from compas.geometry import Box
from compas.geometry import Point
from compas.geometry import Translation
from compas.scene import PointObject
from compas.scene import Scene
from compas.scene import TextAnnotation
from compas_desktop import SceneDocument
from compas_desktop.editor import DocumentEditor
from compas_desktop.editor.document_scenes import AddScene
from compas_desktop.interaction import Camera
from compas_desktop.interaction import View
from compas_desktop.persistence import SceneFileStore
from compas_desktop.persistence import load_scene_json


def test_round_trip_preserves_scene_identity_hierarchy_and_shared_binding(tmp_path):
    scene = Scene(name="Wall", context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    first = scene.add(mesh, name="First block")
    second = scene.add(mesh, parent=first, name="Second block")
    second.transformation = Translation.from_vector([2, 0, 0])
    path = tmp_path / "wall.compasscene"

    store = SceneFileStore()
    store.save(SceneDocument(scene), path)
    with ZipFile(path) as archive:
        plain_scene = json_loads(archive.read("scene.json").decode("utf-8"))
        items = json_loads(archive.read("items.json").decode("utf-8"))
    assert not plain_scene.item_store
    assert [item.guid for item in items] == [mesh.guid]

    restored = store.load(path).scene
    target = restored.object(second.guid)
    assert restored.guid == scene.guid
    assert restored.name == "Wall"
    assert target.name == second.name
    assert target.parent is restored.object(first.guid)
    assert target.item is target.parent.item
    assert target.item.guid == mesh.guid
    assert target.worldtransformation == second.worldtransformation


def test_failed_save_leaves_existing_document_readable(tmp_path, monkeypatch):
    scene = Scene(name="Wall", context="ViewerPrototype")
    path = tmp_path / "wall.compasscene"
    store = SceneFileStore()
    store.save(SceneDocument(scene), path)

    def fail_write(*args, **kwargs):
        raise OSError("Write failed")

    monkeypatch.setattr(ZipFile, "writestr", fail_write)
    with pytest.raises(OSError, match="Write failed"):
        store.save(SceneDocument(scene), path)
    assert store.load(path).scene.name == "Wall"
    assert list(tmp_path.iterdir()) == [path]


def test_scene_archive_preserves_multiple_scenes_and_active_scene(tmp_path):
    fabrication = Scene("Fabrication")
    point = Point(1, 2, 3)
    original = fabrication.add(point, pointsize=5)
    views = {"Plan": Camera().settings.with_view(View.TOP)}
    document = SceneDocument(fabrication, saved_views=views)
    editor = DocumentEditor(document)
    inspection = Scene("Inspection")
    assert editor.execute(AddScene(inspection))
    duplicate = inspection.add_reference(point.guid, object_type=PointObject, name="Inspection marker", pointsize=12, transformation=Translation.from_vector([0, 0, 10]))
    store = SceneFileStore()
    path = tmp_path / "scenes.compasscene"
    store.save(document, path)

    with ZipFile(path) as archive:
        items = json_loads(archive.read("items.json").decode("utf-8"))
    assert [item.guid for item in items] == [point.guid]

    restored = store.load(path)
    assert tuple(restored.scenes) == (fabrication.guid, inspection.guid)
    assert restored.scene.guid == inspection.guid
    before = restored.scenes[fabrication.guid].object(original.guid)
    after = restored.scene.object(duplicate.guid)
    assert before.item is after.item is restored.item_store[point.guid]
    assert (before.pointsize, after.pointsize) == (5, 12)
    assert before.worldtransformation != after.worldtransformation
    assert restored.saved_views == views

    restored.scene.remove(after)
    assert not restored._discard_unreferenced_items((point.guid,))
    assert restored.item_store[point.guid] is before.item

    inactive = restored.scenes[fabrication.guid]
    missing = uuid4()
    inactive.add_reference(missing, name="Missing marker", object_type=PointObject)
    with pytest.raises(ValueError, match=str(missing)):
        store.save(restored, path)
    assert store.load(path).scene.guid == inspection.guid


def test_scene_archive_round_trips_named_camera_settings(tmp_path):
    camera = Camera()
    views = {
        "Overview": camera.settings.with_position((7, -8, 9), (1, 2, 3)),
        "Plan": camera.settings.with_view(View.TOP),
    }
    store = SceneFileStore()
    path = tmp_path / "views.compasscene"
    store.save(SceneDocument(Scene(), saved_views=views), path)
    restored = store.load(path)
    assert tuple(restored.saved_views) == tuple(views)
    assert restored.saved_views == views

    legacy = tmp_path / "legacy.compasscene"
    with ZipFile(path) as archive, ZipFile(legacy, "w") as copy:
        for filename in ("scene.json", "items.json"):
            copy.writestr(filename, archive.read(filename))
    assert not store.load(legacy).saved_views


def test_document_persists_unplaced_items_and_can_reuse_them_after_open(tmp_path):
    placed = Point(1, 2, 3)
    unplaced = Point(4, 5, 6)
    scene = Scene()
    occurrence = scene.add(placed)
    document = SceneDocument(scene, item_store={unplaced.guid: unplaced})
    scene.remove(occurrence)
    assert document.item_store[placed.guid] is placed
    assert document.item_store[unplaced.guid] is unplaced

    path = tmp_path / "unplaced.compasscene"
    store = SceneFileStore()
    store.save(document, path)
    restored = store.load(path)
    assert not restored.scene.objects
    assert set(restored.item_store) == {placed.guid, unplaced.guid}
    reference = restored.scene.add_reference(placed.guid, name="Placed again", object_type=PointObject)
    assert reference.item is restored.item_store[placed.guid]
    assert reference.item == placed


@pytest.mark.parametrize("version", [6, 9])
@pytest.mark.parametrize("suffix", [".compasscene", ".json"])
def test_legacy_scene_settings_are_migrated_before_binding_the_saved_items(tmp_path, suffix, version):
    scene = Scene("Survey")
    mesh = Box(1).to_polygonal_surface().to_mesh()
    first = scene.add(mesh, name="First")
    second = scene.add(mesh, name="Second", parent=first, transformation=Translation.from_vector([2, 0, 0]))
    point = scene.add(Point(1, 0, 0))
    payload = json.loads(json_dumps(scene))
    payload["data"]["version"] = version
    records = {entry["guid"]: entry["data"]["extensions"] for entry in payload["data"]["objects"]}
    state = records[str(second.guid)]["compas.scene.MeshObject"]
    edge = next(mesh.edges())
    if version == 6:
        del payload["data"]["annotation_groups"]
        records[str(point.guid)]["compas.scene.PointObject"] = {"pointsize": 13}
        del state["edgekeys"]
        state.update(show_edges=[edge], edgewidth=3)
    else:
        records[str(point.guid)]["compas.scene.PointObject"] = {"point_size": 13}
        del state["edgekeys"], state["edgewidth"]
        state.update(show_edges=True, edge_keys=[edge], edge_width=3)
    items = json_dumps(list(scene.item_store.values()))
    store = SceneFileStore()
    path = tmp_path / f"legacy{suffix}"
    if suffix == ".compasscene":
        with ZipFile(path, "w") as archive:
            archive.writestr("scene.json", json.dumps(payload))
            archive.writestr("items.json", items)
        restored = store.load(path).scene
    else:
        path.write_text(json.dumps({"scene": payload, "items": json.loads(items)}))
        restored = load_scene_json(path)

    target = restored.object(second.guid)
    assert target.parent is restored.object(first.guid)
    assert target.item is target.parent.item
    assert target.worldtransformation == second.worldtransformation
    assert target.show_edges and target.edgekeys == [edge] and target.edgewidth == 3
    assert restored.object(point.guid).pointsize == 13
    updated = tmp_path / "current.compasscene"
    store.save(SceneDocument(restored), updated)
    with ZipFile(updated) as archive:
        saved = json.loads(archive.read("scene.json"))
    assert saved["data"]["version"] == Scene.SCHEMA_VERSION
    assert store.load(updated).scene.object(second.guid).edgekeys == [edge]


@pytest.mark.parametrize("annotation", [False, True], ids=["point", "annotation"])
def test_document_requires_all_referenced_items(tmp_path, annotation):
    store = SceneFileStore()
    path = tmp_path / "scene.compasscene"
    store.save(SceneDocument(Scene(name="Saved document")), path)
    original = path.read_bytes()

    scene = Scene()
    if annotation:
        item = TextAnnotation("Label", [0, 0, 0])
        scene.add_annotation_reference(item.guid, name="Missing reference", show=False)
    else:
        item = Point(0, 0, 0)
        scene.add_reference(item.guid, name="Missing reference", object_type=PointObject, show=False)

    message = rf"Missing reference.*references missing item {item.guid}"
    with pytest.raises(ValueError, match=message):
        store.save(SceneDocument(scene), path)
    assert path.read_bytes() == original

    with ZipFile(path, "w") as archive:
        archive.writestr("scene.json", json_dumps(scene))
        archive.writestr("items.json", json_dumps([]))
    with pytest.raises(ValueError, match=message):
        store.load(path)

    scene.bind(item)
    store.save(SceneDocument(scene), path)
    assert list(store.load(path).scene.item_store) == [item.guid]
