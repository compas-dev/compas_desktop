"""Exercise the document command path without Qt or OpenGL."""

import pytest

from compas.colors import Color
from compas.datastructures import Graph
from compas.geometry import Point
from compas.geometry import Scale
from compas.geometry import Translation
from compas.scene import PointObject
from compas.scene import Scene
from compas_desktop.editor import DeleteObjects
from compas_desktop.editor import DocumentChange
from compas_desktop.editor import DocumentEditor
from compas_desktop.editor import InsertObjects
from compas_desktop.editor import MoveObjects
from compas_desktop.editor import RenameObject
from compas_desktop.editor import SceneDocument
from compas_desktop.editor import SetObjectAttribute


def test_rename_is_undoable_and_publishes_only_committed_changes():
    scene = Scene(context="ViewerPrototype")
    marker = scene.add(Point(0, 0, 0), name="Marker")
    editor = DocumentEditor(SceneDocument(scene))
    changes = []
    unsubscribe = editor.subscribe(lambda change: changes.append((change, marker.name)))

    assert editor.execute(RenameObject(marker.guid, "Survey marker"))
    assert not editor.execute(RenameObject(marker.guid, "Survey marker"))
    assert editor.undo()
    assert not editor.undo()
    assert editor.redo()
    assert changes == [
        (DocumentChange.OBJECT_NAME, "Survey marker"),
        (DocumentChange.OBJECT_NAME, "Marker"),
        (DocumentChange.OBJECT_NAME, "Survey marker"),
    ]

    unsubscribe()
    assert editor.undo()
    assert editor.execute(RenameObject(marker.guid, "Control point"))
    assert not editor.redo()
    assert changes[-1][1] == "Survey marker"


def test_refresh_discards_undo_after_external_scene_edit():
    scene = Scene(context="ViewerPrototype")
    marker = scene.add(Point(0, 0, 0), name="Marker")
    editor = DocumentEditor(SceneDocument(scene))
    changes = []
    editor.subscribe(changes.append)

    editor.execute(RenameObject(marker.guid, "Survey marker"))
    marker.name = "Updated in Core"
    editor.refresh_scene()
    assert marker.name == "Updated in Core"
    assert changes[-1] is DocumentChange.SCENE
    assert not editor.undo()


def test_failed_edit_leaves_history_intact():
    scene = Scene(context="ViewerPrototype")
    marker = scene.add(Point(0, 0, 0), name="Marker")
    editor = DocumentEditor(SceneDocument(scene))
    editor.execute(RenameObject(marker.guid, "Survey marker"))

    with pytest.raises(KeyError):
        editor.execute(RenameObject(scene.guid, "Other object"))
    assert editor.undo()
    assert marker.name == "Marker"


def test_delete_preserves_document_data_and_undo_of_import_restores_saved_store():
    preexisting = Point(1, 0, 0)
    imported = Point(2, 0, 0)
    first = PointObject(preexisting)
    second = PointObject(imported)
    document = SceneDocument(Scene(), item_store={preexisting.guid: preexisting})
    editor = DocumentEditor(document)
    editor.mark_saved()

    assert editor.execute(InsertObjects((first, second)))
    assert document.item_store[imported.guid] is imported
    assert editor.execute(DeleteObjects((second.guid,)))
    assert document.item_store[imported.guid] is imported
    assert editor.undo()
    assert second.item is imported
    assert editor.undo()
    assert document.item_store == {preexisting.guid: preexisting}
    assert not editor.is_modified
    assert editor.redo()
    assert second.item is imported
    assert editor.undo()
    assert document.item_store == {preexisting.guid: preexisting}


def test_failed_insertion_releases_only_its_new_items():
    original = Point(0, 0, 0)
    new = PointObject(Point(1, 0, 0))
    document = SceneDocument(Scene(), item_store={original.guid: original})
    editor = DocumentEditor(document)

    with pytest.raises(ValueError, match="already belongs"):
        editor.execute(InsertObjects((new, new)))

    assert not document.scene.objects
    assert document.item_store == {original.guid: original}
    assert not editor.undo()


def test_failed_redo_preserves_a_conflicting_external_item():
    first = PointObject(Point(1, 0, 0))
    second_item = Point(2, 0, 0)
    second = PointObject(second_item)
    store = {}
    document = SceneDocument(Scene(), item_store=store)
    editor = DocumentEditor(document)
    assert editor.execute(InsertObjects((first, second)))
    assert editor.undo()

    conflict = second_item.copy(copy_guid=True)
    store[conflict.guid] = conflict
    with pytest.raises(ValueError, match="different data item"):
        editor.redo()

    assert not document.scene.objects
    assert list(document.item_store) == [conflict.guid]
    assert document.item_store[conflict.guid] is conflict


def test_move_branches_uses_new_ancestors_and_restores_sibling_order():
    scene = Scene()
    outer = scene.add_group("Campus", transformation=Translation.from_vector([0, 0, 100]))
    first = scene.add_group("First", parent=outer, transformation=Translation.from_vector([10, 0, 0]))
    second = scene.add_group("Second", parent=outer, transformation=Scale.from_factors([2, 3, 4]))
    detail = scene.add_group("Detail", parent=first)
    local = Translation.from_vector([1, 2, 3])
    point = scene.add(Point(1, 2, 3), parent=detail, transformation=local)
    graph = Graph()
    key = graph.add_node(x=1, y=2, z=3)
    graph_object = scene.add(graph, parent=detail, transformation=local)
    existing = scene.add(Point(0, 0, 0), parent=second)
    last = scene.add(Point(4, 5, 6), parent=first)
    editor = DocumentEditor(SceneDocument(scene))

    assert graph_object.node_xyz[key] == [12, 4, 106]
    assert editor.execute(MoveObjects((last.guid, point.guid, detail.guid), second.guid, 0))
    assert second.children == (detail, last, existing)
    assert first.children == ()
    assert point.parent is detail
    assert detail.transformation is None
    assert point.transformation is local
    assert tuple(point.item.transformed(point.worldtransformation)) == (4, 12, 124)
    assert graph_object.node_xyz[key] == [4, 12, 124]
    assert scene.item(point.item_guid) is point.item
    assert editor.undo()
    assert first.children == (detail, last)
    assert second.children == (existing,)
    assert point.transformation is local
    assert graph_object.node_xyz[key] == [12, 4, 106]
    assert editor.redo()
    assert graph_object.node_xyz[key] == [4, 12, 124]
    assert editor.execute(MoveObjects((detail.guid,), None, 1))
    assert scene.root.children == (outer, detail)
    assert point.transformation is local
    assert tuple(point.item.transformed(point.worldtransformation)) == (2, 4, 6)
    assert graph_object.node_xyz[key] == [2, 4, 6]


def test_move_rejects_cycles_and_no_op_drops():
    scene = Scene()
    group = scene.add_group("Group")
    child = scene.add_group("Child", parent=group)
    editor = DocumentEditor(SceneDocument(scene))

    with pytest.raises(ValueError, match="own branch"):
        editor.execute(MoveObjects((group.guid,), child.guid))
    assert not editor.execute(MoveObjects((child.guid,), group.guid))
    assert not editor.history
    assert group.children == (child,)


def test_batch_attribute_edit_is_atomic_and_restores_each_value():
    scene = Scene(context="ViewerPrototype")
    first = scene.add(Point(0, 0, 0), color=Color.red())
    second = scene.add(Point(1, 0, 0), color=Color.green())
    editor = DocumentEditor(SceneDocument(scene))
    command = SetObjectAttribute("color", {first.guid: Color.blue(), second.guid: "invalid"})

    with pytest.raises(ValueError):
        editor.execute(command)
    assert first.color == Color.red()
    assert second.color == Color.green()
    assert not editor.undo()

    command = SetObjectAttribute("color", {first.guid: Color.blue(), second.guid: Color.blue()})
    assert editor.execute(command)
    assert first.color == second.color == Color.blue()
    assert editor.undo()
    assert first.color == Color.red()
    assert second.color == Color.green()
    assert editor.redo()
    assert first.color == second.color == Color.blue()


def test_saved_state_tracks_undo_redo_and_divergent_edits():
    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Original")
    editor = DocumentEditor(SceneDocument(scene))
    assert not editor.is_modified
    assert editor.execute(RenameObject(group.guid, "Saved"))
    editor.mark_saved()
    assert not editor.is_modified
    assert editor.undo() and editor.is_modified
    assert editor.redo() and not editor.is_modified
    assert editor.undo()
    assert editor.execute(RenameObject(group.guid, "Different edit"))
    assert editor.is_modified
    editor.mark_saved()
    editor.refresh_scene()
    assert editor.is_modified


def test_seek_replays_multiple_edits_and_publishes_the_final_state_once():
    scene = Scene(context="ViewerPrototype")
    marker = scene.add(Point(0, 0, 0), name="Marker")
    editor = DocumentEditor(SceneDocument(scene))
    editor.execute(RenameObject(marker.guid, "Pier"))
    editor.mark_saved()
    editor.execute(SetObjectAttribute("show", {marker.guid: False}), label="Hide Selected")
    assert [(entry.label, entry.change) for entry in editor.history] == [
        ("Rename to 'Pier'", DocumentChange.OBJECT_NAME),
        ("Hide Selected", DocumentChange.SCENE),
    ]
    changes = []
    editor.subscribe(lambda change: changes.append((change, editor.history_position, marker.name, marker.show)))

    assert editor.seek(0)
    assert editor.is_modified
    assert not editor.seek(0)
    assert editor.seek(2)
    assert changes == [
        (DocumentChange.SCENE, 0, "Marker", True),
        (DocumentChange.SCENE, 2, "Pier", False),
    ]
    assert editor.undo() and not editor.is_modified
    assert editor.saved_history_position == editor.history_position == 1
    with pytest.raises(IndexError):
        editor.seek(3)
    assert not editor.execute(RenameObject(marker.guid, "Pier"))
    assert editor.redo()

    assert editor.seek(0)
    assert editor.execute(RenameObject(marker.guid, "Footing"))
    assert [entry.label for entry in editor.history] == ["Rename to 'Footing'"]
    assert editor.saved_history_position is None
    assert not editor.redo()


def test_seek_keeps_completed_replays_if_a_step_fails():
    scene = Scene(context="ViewerPrototype")
    first = scene.add_group("First")
    second = scene.add_group("Second")
    editor = DocumentEditor(SceneDocument(scene))
    editor.execute(RenameObject(first.guid, "Renamed first"))
    editor.execute(RenameObject(second.guid, "Renamed second"))
    first.name = "First"
    changes = []
    editor.subscribe(changes.append)

    with pytest.raises(RuntimeError, match="Renamed first"):
        editor.seek(0)
    assert editor.history_position == 1
    assert second.name == "Second"
    assert changes == [DocumentChange.OBJECT_NAME]
    assert editor.redo()
    assert editor.history_position == 2
    assert second.name == "Renamed second"
