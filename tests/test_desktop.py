"""Exercise the bare, bundled, and app-owned layouts through the desktop host."""

import sys
from dataclasses import replace
from json import dumps
from json import loads
from math import pi
from pathlib import Path
from shutil import which
from subprocess import check_output
from threading import Event
from unittest.mock import patch
from xml.etree.ElementTree import parse
from zipfile import ZipFile

import numpy as np
import pytest
from OpenGL import GL
from PySide6.QtCore import QEvent
from PySide6.QtCore import QPoint
from PySide6.QtCore import QPointF
from PySide6.QtCore import QRect
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor
from PySide6.QtGui import QDropEvent
from PySide6.QtGui import QIcon
from PySide6.QtGui import QImage
from PySide6.QtGui import QMouseEvent
from PySide6.QtGui import QPalette
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QCheckBox
from PySide6.QtWidgets import QColorDialog
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox
from PySide6.QtWidgets import QDockWidget
from PySide6.QtWidgets import QDoubleSpinBox
from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QListWidget
from PySide6.QtWidgets import QMenuBar
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QPlainTextEdit
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QScrollArea
from PySide6.QtWidgets import QSlider
from PySide6.QtWidgets import QSpinBox
from PySide6.QtWidgets import QSplitter
from PySide6.QtWidgets import QStyle
from PySide6.QtWidgets import QStyleOptionButton
from PySide6.QtWidgets import QTableWidget
from PySide6.QtWidgets import QTabWidget
from PySide6.QtWidgets import QTextBrowser
from PySide6.QtWidgets import QToolBar
from PySide6.QtWidgets import QToolButton
from PySide6.QtWidgets import QTreeWidget
from PySide6.QtWidgets import QWidget

from compas.colors import Color
from compas.colors import ColorDict
from compas.colors import ColorMap
from compas.data import json_dump
from compas.data import json_dumps
from compas.data import json_load
from compas.datastructures import Graph
from compas.datastructures import Mesh
from compas.datastructures import VolMesh
from compas.geometry import Arc
from compas.geometry import Bezier
from compas.geometry import Box
from compas.geometry import Circle
from compas.geometry import Cylinder
from compas.geometry import CylindricalSurface
from compas.geometry import Ellipse
from compas.geometry import Frame
from compas.geometry import GaussianSplats
from compas.geometry import Hyperbola
from compas.geometry import Line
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
from compas.geometry import Rotation
from compas.geometry import Scale
from compas.geometry import Torus
from compas.geometry import Transformation
from compas.geometry import Translation
from compas.geometry import Vector
from compas.scene import ArcObject
from compas.scene import ArrowAnnotation
from compas.scene import BoxObject
from compas.scene import BrepObject
from compas.scene import CircleObject
from compas.scene import ComponentAnchor
from compas.scene import CurveObject
from compas.scene import DimensionStyle
from compas.scene import DistanceDimension
from compas.scene import DistanceDimensionLayout
from compas.scene import EllipseObject
from compas.scene import FrameObject
from compas.scene import HyperbolaObject
from compas.scene import LineObject
from compas.scene import MeshObject
from compas.scene import ParabolaObject
from compas.scene import PlanarRegionObject
from compas.scene import PlaneObject
from compas.scene import PointAnchor
from compas.scene import PointcloudObject
from compas.scene import PointObject
from compas.scene import PolygonalSurfaceObject
from compas.scene import PolygonObject
from compas.scene import PolyhedronObject
from compas.scene import PolylineObject
from compas.scene import Scene
from compas.scene import SceneAnnotation
from compas.scene import SceneStateField
from compas.scene import ShapeObject
from compas.scene import SurfaceObject
from compas.scene import TextAnnotation
from compas.scene import VectorObject
from compas.scene import VolMeshObject
from compas.scene import register_scene_operation
from compas_desktop import CameraMove
from compas_desktop import CutMode
from compas_desktop import CuttingPlane
from compas_desktop import GridSettings
from compas_desktop import RenderMode
from compas_desktop import SceneDocument
from compas_desktop import View
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportColors
from compas_desktop import ViewportConfig
from compas_desktop import WindowConfig
from compas_desktop.assets import icon_resource
from compas_desktop.desktop.distance_overlay import DistanceOverlay
from compas_desktop.desktop.orientation_overlay import OrientationOverlay
from compas_desktop.desktop.theme import muted_sidebar_icon_color
from compas_desktop.desktop.viewport import surface_format
from compas_desktop.editor import RenameObject
from compas_desktop.editor import SetObjectAttribute
from compas_desktop.extensions import Action
from compas_desktop.extensions import ExtensionRegistry
from compas_desktop.extensions import Menu
from compas_desktop.extensions import Panel
from compas_desktop.extensions import WindowLayout
from compas_desktop.persistence import SceneFileStore
from compas_desktop.persistence import load_scene_json
from compas_desktop.rendering import MeshRenderer
from compas_desktop.rendering import SceneDrawing
from compas_desktop.rendering.scene_colors import channel_color
from compas_desktop.standard import DefaultViewerUI
from compas_desktop.standard import register_cut_plane_actions
from compas_desktop.standard import register_sidebar_actions
from compas_desktop.standard import scene_panel
from compas_desktop.standard.geometry_dialog import GeometryDialog
from compas_desktop.theme import DARK_THEME
from compas_desktop.theme import LIGHT_THEME


@pytest.fixture(scope="module", autouse=True)
def application():
    with pytest.MonkeyPatch.context() as environment:
        if not QApplication.instance():
            import os

            if "QT_QPA_PLATFORM" not in os.environ:
                environment.setenv("QT_QPA_PLATFORM", "offscreen")
            QSurfaceFormat.setDefaultFormat(surface_format())
        app = QApplication.instance() or QApplication([])
        yield app


def test_first_scene_tutorial_shares_data_across_placements(tmp_path, example_viewer_call):
    launch = example_viewer_call("first_scene")
    viewer = Viewer(*launch.args, **launch.kwargs)
    try:
        first, second = viewer.scene.objects
        assert isinstance(first, BoxObject) and first.show_vertices
        assert first.item is second.item and first.transformation != second.transformation
        assert tuple(viewer.editor.document.item_store) == (first.item_guid,)
        sidebar = viewer.window.findChild(QTabWidget, "viewerSidebarTabs")
        assert [sidebar.tabText(index) for index in range(sidebar.count())] == ["Scene", "Data", "Annotations", "Cutting Planes"]

        viewer.select_object(second.guid)
        assert viewer.selected_object_guids == (second.guid,)
        archive = tmp_path / "first-scene.compasscene"
        viewer.save_document(archive)
        viewer.open_document(archive)
        restored_first, restored_second = viewer.scene.objects
        assert (restored_first.guid, restored_second.guid) == (first.guid, second.guid)
        assert restored_first.item is restored_second.item
    finally:
        viewer.window.close()


def test_default_scene_panel_tracks_editor_and_edit_menu(masonry_document):
    scene = masonry_document.scene
    viewer = Viewer(masonry_document)
    window = viewer._window
    panel = window.findChild(QTreeWidget, "viewerSceneTree")
    assert panel.topLevelItemCount() == len(scene.objects)
    assert panel.topLevelItem(0).text(0) == scene.objects[0].name

    obj = scene.objects[0]
    original = obj.name
    panel.topLevelItem(0).setText(0, "Renamed block")
    assert obj.name == "Renamed block"
    assert panel.topLevelItem(0).text(0) == "Renamed block"

    toolbar = window.findChild(QToolBar)
    menu_bar = window.findChild(QMenuBar)
    edit = next(action for action in menu_bar.actions() if action.text() == "Edit")
    assert toolbar.actions() == [
        *[_menu_action(viewer, "View", view.value) for view in View],
        _menu_action(viewer, "View", "Fit Scene"),
        _menu_action(viewer, "View", "Toggle Grid"),
    ]
    assert all(not action.icon().isNull() and action.isIconVisibleInMenu() for action in toolbar.actions())
    assert toolbar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
    undo, redo, *_ = edit.menu().actions()
    undo.trigger()
    assert obj.name == original
    assert panel.topLevelItem(0).text(0) == original
    redo.trigger()
    assert obj.name == "Renamed block"
    assert panel.topLevelItem(0).text(0) == "Renamed block"
    window.close()


def test_scene_menu_places_existing_items_and_exports_selection(tmp_path, monkeypatch):
    viewer = Viewer(SceneDocument(Scene()))
    add_group = _menu_action(viewer, "Scene", "Add Group…")
    add_object = _menu_action(viewer, "Scene", "Add Object…")
    export_selected = _menu_action(viewer, "Scene", "Export Selected…")
    assert not add_object.isEnabled() and not export_selected.isEnabled()

    monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("Survey", True))
    add_group.trigger()
    group = viewer.scene.objects[0]
    assert group.name == "Survey"
    assert viewer.selected_object_guids == (group.guid,)

    source = tmp_path / "points.json"
    points = [Point(1, 2, 3), Point(4, 5, 6)]
    json_dump(points, source)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(source), ""))
    _menu_action(viewer, "Data", "Import…").trigger()
    assert add_object.isEnabled() and not group.children
    store = viewer.editor.document.item_store
    assert tuple(store) == tuple(point.guid for point in points)
    monkeypatch.setattr(QInputDialog, "getItem", lambda parent, title, label, choices, *, current, editable: (choices[current], True))
    for point in points:
        viewer.select_items((point.guid,))
        viewer.select_object(group.guid)
        add_object.trigger()
    occurrences = group.children
    assert [obj.item is store[point.guid] for obj, point in zip(occurrences, points, strict=True)] == [True, True]
    viewer.select_objects(obj.guid for obj in occurrences)
    assert viewer.selected_object_guids == tuple(obj.guid for obj in occurrences)
    assert export_selected.isEnabled()

    destination = tmp_path / "detail"
    monkeypatch.setattr(QFileDialog, "exec", lambda self: 1)
    monkeypatch.setattr(QFileDialog, "selectedFiles", lambda self: [str(destination)])
    export_selected.trigger()
    assert tuple(obj.guid for obj in load_scene_json(destination.with_suffix(".json")).root.children) == viewer.selected_object_guids

    def choose_gltf(dialog):
        dialog.filterSelected.emit(dialog.nameFilters()[-1])
        return 1

    monkeypatch.setattr(QFileDialog, "exec", choose_gltf)
    _menu_action(viewer, "Scene", "Export…").trigger()
    assert destination.with_suffix(".gltf").is_file()
    assert viewer.document_path is None
    assert [entry.label for entry in viewer.editor.history] == ["Add group", "Add data", "Add items", "Add items"]

    assert viewer.editor.undo()
    assert viewer.editor.undo()
    assert not group.children and len(store) == 2
    assert viewer.editor.redo()
    assert viewer.editor.redo()
    assert group.children == occurrences
    viewer.window.close()


def test_scene_selector_switches_shared_data_and_preserves_history(application, tmp_path, monkeypatch):
    fabrication = Scene("Fabrication")
    point = Point(1, 2, 3)
    original = fabrication.add(point, name="Survey point")
    viewer = Viewer(SceneDocument(fabrication))
    window = viewer.window
    selector = window.findChild(QComboBox, "viewerActiveScene")
    tree = window.findChild(QTreeWidget, "viewerSceneTree")
    window.show()
    try:
        if application.platformName() in {"cocoa", "windows", "xcb"}:
            assert QTest.qWaitForWindowExposed(window, 4000)
        assert selector.isHidden()
        assert viewer.editor.execute(RenameObject(original.guid, "Control point"))
        monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("Inspection", True))
        _menu_action(viewer, "Scene", "New Scene…").trigger()
        inspection = viewer.scene
        assert not selector.isHidden() and selector.currentText() == "Inspection"
        assert tree.topLevelItemCount() == 0

        monkeypatch.setattr(QInputDialog, "getItem", lambda parent, title, label, choices, *, current, editable: (choices[current], True))
        _menu_action(viewer, "Scene", "Add Object…").trigger()
        placed = inspection.objects[0]
        assert placed.item is original.item is point
        assert viewer._viewport._drawing.object_guids == {placed.guid}

        viewer.select_items((point.guid,))
        viewer.isolate_selected()
        viewer.set_cutting_planes([CuttingPlane(Plane((0, 0, 5), (0, 0, 1)), CutMode.CLIP, "Inspection clip")])
        assert viewer.is_isolated and viewer.cutting_planes
        selector.setFocus()
        QTest.keyClick(selector, Qt.Key.Key_Up)
        assert selector.currentText() == "Fabrication" and viewer.scene is fabrication
        assert tree.topLevelItem(0).text(0) == "Control point"
        assert viewer.selected_object_guids == (original.guid,)
        assert viewer._viewport._drawing.object_guids == {original.guid}
        assert not viewer.is_isolated and not viewer.cutting_planes

        assert viewer.editor.seek(0)
        assert tuple(viewer.scenes.values()) == (fabrication,)
        assert selector.isHidden() and original.name == "Survey point"
        assert viewer.editor.seek(4)
        assert viewer.scene is fabrication and original.name == "Control point"
        assert inspection.objects[0].guid == placed.guid
        assert inspection.objects[0].item is point

        assert viewer.activate_scene(inspection.guid)
        path = tmp_path / "inspection.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        assert viewer.scene.guid == inspection.guid and selector.currentText() == "Inspection"
        assert tree.topLevelItemCount() == 1
        assert viewer.scene.objects[0].item is viewer.scenes[fabrication.guid].objects[0].item
    finally:
        window.close()


def test_data_menu_creates_and_exports_unplaced_items(tmp_path, monkeypatch):
    scene = Scene()
    existing = scene.add(Box(name="Sample box"))
    viewer = Viewer(SceneDocument(scene))
    archive = tmp_path / "inventory.compasscene"
    try:
        viewer.save_document(archive)
        table = viewer.window.findChild(QTableWidget, "viewerDataTable")
        export_selected = _menu_action(viewer, "Data", "Export Selected…")
        assert not export_selected.isEnabled()
        add_point = _menu_action(viewer, "Data", "Add Primitive", "Point…")
        monkeypatch.setattr(GeometryDialog, "exec", lambda dialog: 0)
        add_point.trigger()
        assert table.rowCount() == 1 and not viewer.has_unsaved_changes

        def create_point(dialog):
            name, coordinates = dialog.findChildren(QLineEdit)
            name.setText("Survey marker")
            coordinates.setText("nan, 2, 3")
            dialog.accept()
            assert dialog.item is None
            coordinates.setText("1, 2, 3")
            dialog.accept()
            return dialog.result()

        monkeypatch.setattr(GeometryDialog, "exec", create_point)
        add_point.trigger()
        _, point = viewer.editor.document.item_store.values()
        assert point.name == "Survey marker" and tuple(point) == (1.0, 2.0, 3.0)
        assert scene.objects == [existing] and viewer.has_unsaved_changes

        table.selectRow(1)
        assert viewer.selected_item_guids == (point.guid,) and not viewer.selected_object_guids
        assert export_selected.isEnabled()
        selected_path = tmp_path / "marker.json"
        all_path = tmp_path / "inventory.json"
        destinations = {"Export Data": all_path, "Export Selected Data": selected_path}
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda parent, title, **kwargs: (str(destinations[title].with_suffix("")), ""))
        export_selected.trigger()
        _menu_action(viewer, "Data", "Export…").trigger()
        assert [item.guid for item in json_load(selected_path)] == [point.guid]
        assert [item.guid for item in json_load(all_path)] == [existing.item_guid, point.guid]
        assert viewer.editor.undo() and not export_selected.isEnabled()
        assert table.rowCount() == 1 and viewer.editor.redo()
        assert viewer.editor.document.item_store[point.guid] is point

        viewer.save_document()
        viewer.open_document(archive)
        assert tuple(viewer.editor.document.item_store[point.guid]) == tuple(point)
        assert len(viewer.scene.objects) == 1
    finally:
        viewer.window.close()


def test_scene_tree_drop_moves_rows_into_and_out_of_a_group(monkeypatch):
    scene = Scene()
    group = scene.add_group("Assembly", transformation=Translation.from_vector([10, 0, 0]))
    local = Translation.from_vector([0, 2, 0])
    point = scene.add(Point(1, 2, 3), transformation=local)
    viewer = Viewer(SceneDocument(scene))
    tree = viewer.window.findChild(QTreeWidget, "viewerSceneTree")
    viewer.window.show()
    assert QTest.qWaitForWindowExposed(viewer.window, 4000)
    group_row = tree.topLevelItem(0)
    point_row = tree.topLevelItem(1)
    mime = tree.model().mimeData([tree.indexFromItem(point_row, 0)])

    class TreeDrop(QDropEvent):
        def source(self):
            return tree

    def drop_at(position, indicator):
        monkeypatch.setattr(tree, "dropIndicatorPosition", lambda: indicator)
        event = TreeDrop(QPointF(position), Qt.DropAction.MoveAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        tree.dropEvent(event)
        assert event.isAccepted()

    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=tree.visualItemRect(point_row).center())
    assert viewer.selected_object_guids == (point.guid,)
    drop_at(tree.visualItemRect(group_row).center(), QAbstractItemView.DropIndicatorPosition.OnItem)
    assert group.children == (point,)
    assert point.transformation is local
    assert viewer._presenter.drawing.components[0].rows[0, :3] == pytest.approx([11, 4, 3])
    assert tree.topLevelItemCount() == 1
    assert tree.topLevelItem(0).child(0).isSelected()

    drop_at(tree.viewport().rect().bottomRight(), QAbstractItemView.DropIndicatorPosition.OnViewport)
    assert scene.root.children == (group, point)
    assert point.transformation is local
    assert viewer._presenter.drawing.components[0].rows[0, :3] == pytest.approx([1, 4, 3])
    assert viewer.editor.undo()
    assert group.children == (point,)
    assert viewer._presenter.drawing.components[0].rows[0, :3] == pytest.approx([11, 4, 3])
    assert tree.topLevelItem(0).child(0).isSelected()
    viewer.window.close()


def test_scene_tree_keeps_hierarchy_selection_and_expansion():
    scene = Scene(context="ViewerPrototype")
    meshes = Box(1, 1, 1).to_tessellation().to_mesh()
    group = scene.add_group("Building")
    branch = scene.add_group("Floor", parent=group)
    child = branch.add(meshes, name="Inside")
    outside = scene.add(meshes, name="Outside")
    viewer = Viewer(SceneDocument(scene))
    try:
        tree = viewer.window.findChild(QTreeWidget, "viewerSceneTree")
        assert tree.topLevelItemCount() == 2
        root_item = tree.topLevelItem(0)
        branch_item = root_item.child(0)
        child_item = branch_item.child(0)
        assert (root_item.text(0), branch_item.text(0), child_item.text(0)) == ("Building", "Floor", "Inside")
        assert tree.topLevelItem(1).text(0) == "Outside"
        assert tuple(scene.item_store) == (meshes.guid,)

        branch_item.setExpanded(False)
        viewer.editor.execute(RenameObject(child.guid, "Renamed"))
        assert child_item.text(0) == "Renamed"
        assert not branch_item.isExpanded()

        viewer.select_object(child.guid)
        assert tree.currentItem() is child_item
        assert branch_item.isExpanded()
        branch_item.setExpanded(False)
        group.add(meshes, name="New sibling")
        viewer.refresh_scene()
        new_branch = tree.topLevelItem(0).child(0)
        assert not new_branch.isExpanded()
        assert tree.currentItem() is new_branch.child(0)
        assert viewer.selected_object_guid == child.guid
        assert tree.topLevelItem(0).child(1).text(0) == "New sibling"

        viewer.select_objects((outside.guid, child.guid))
        assert tree.currentItem() is tree.topLevelItem(1)
        assert set(tree.selectedItems()) == {tree.topLevelItem(1), new_branch.child(0)}
        viewer.select_objects(())
        assert tree.currentItem() is None
        assert not tree.selectedItems()
    finally:
        viewer.window.close()


def test_scene_visibility_controls_update_and_save_the_scene(tmp_path):
    scene = Scene()
    group = scene.add_group("Survey")
    child = group.add(Point(1, 0, 0), name="Marker")
    hidden = group.add(Point(2, 0, 0), show=False)
    outside = scene.add(Point(3, 0, 0))
    viewer = Viewer(SceneDocument(scene))
    tree = viewer.window.findChild(QTreeWidget, "viewerSceneTree")
    try:
        parent_row = tree.topLevelItem(0)
        child_row = parent_row.child(0)
        assert all(row.data(0, Qt.ItemDataRole.CheckStateRole) is None for row in (parent_row, child_row, parent_row.child(1)))

        viewer.select_object(group.guid)
        _menu_action(viewer, "Edit", "Hide Selected").trigger()
        assert not group.show and child.show and not hidden.show
        assert viewer._presenter.drawing.object_guids == {outside.guid}
        assert viewer.editor.undo()
        assert group.show
        assert viewer._presenter.drawing.object_guids == {child.guid, outside.guid}
        assert viewer.editor.redo()
        visible = viewer.window.findChild(QCheckBox, "object.show")
        assert not visible.isChecked()
        visible.click()
        assert group.show and not hidden.show

        viewer.select_object(child.guid)
        viewer.window.findChild(QCheckBox, "object.show").click()
        assert not child.show and child.name == "Marker"
        assert viewer._presenter.drawing.object_guids == {outside.guid}

        path = tmp_path / "visibility.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        assert viewer.scene.object(group.guid).show
        assert not viewer.scene.object(child.guid).show
        assert tree.topLevelItem(0).child(0).data(0, Qt.ItemDataRole.CheckStateRole) is None
    finally:
        viewer.window.close()


def test_object_settings_edit_multiple_selected_objects_once_per_change(monkeypatch, masonry_document):
    scene = masonry_document.scene
    first, second = scene.objects[:2]
    previous_colors = (first.color.hex, second.color.hex)
    second.show = False
    viewer = Viewer(masonry_document)
    try:
        viewer.select_objects((first.guid, second.guid))
        panel = viewer.window.findChild(QTreeWidget, "viewerSceneTree")
        assert [item.text(0) for item in panel.selectedItems()] == [first.name, second.name]
        color = viewer.window.findChild(QToolButton, "object.color")
        visible = viewer.window.findChild(QCheckBox, "object.show")
        name = viewer.window.findChild(QLineEdit, "object.name")
        inspector = viewer.window.findChild(QWidget, "viewerObjectSettings")
        assert not isinstance(inspector, QGroupBox)
        groups = {group.title(): group for group in inspector.findChildren(QGroupBox)}
        assert groups["Info"].isAncestorOf(name)
        assert groups["Visibility"].isAncestorOf(visible)
        assert groups["Visibility"].findChild(QLineEdit, "object.edgekeys") is not None
        assert groups["Color"].isAncestorOf(color)
        assert groups["Color"].findChild(QToolButton, "object.facecolor") is not None
        assert groups["Color"].findChild(QLineEdit, "object.color") is None
        assert groups["Display"].findChild(QLineEdit, "object.vertexsize") is not None
        assert not color.text() and color.width() == color.height()
        assert color.accessibleDescription() == "Mixed colors" and name.placeholderText() == "Mixed"
        mixed = color.icon().pixmap(16, 16).toImage()
        assert (mixed.pixelColor(3, 8).name(), mixed.pixelColor(12, 8).name()) == previous_colors
        assert visible.checkState() == Qt.CheckState.PartiallyChecked

        visible.click()
        assert first.show is True and second.show is True
        viewer.run_action("viewer.undo")
        assert first.show is True and second.show is False
        assert visible.checkState() == Qt.CheckState.PartiallyChecked

        monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor())
        color.click()
        assert (first.color.hex, second.color.hex) == previous_colors
        assert not viewer.editor.undo()

        monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#00ff00"))
        color.click()
        assert first.color.hex == second.color.hex == "#00ff00"
        assert color.icon().pixmap(16, 16).toImage().pixelColor(8, 8).name() == "#00ff00"
        viewer.run_action("viewer.undo")
        assert (first.color.hex, second.color.hex) == previous_colors
        assert color.accessibleDescription() == "Mixed colors"
        viewer.run_action("viewer.redo")
        assert first.color.hex == second.color.hex == "#00ff00"
        assert viewer.selected_object_guids == (first.guid, second.guid)
    finally:
        viewer.window.close()


def test_object_settings_edit_local_transformations_independently(tmp_path):
    scene = Scene()
    parent = scene.add_group("Assembly", transformation=Translation.from_vector([10, 0, 0]))
    point = Point(0, 0, 0)
    original = Scale.from_factors([2, 3, 4])
    moved = Translation.from_vector([0, 1, 0])
    first = scene.add(point, parent=parent, transformation=original)
    second = scene.add(point, transformation=moved)
    viewer = Viewer(SceneDocument(scene))
    try:
        settings = next(group for group in viewer.window.findChildren(QGroupBox) if group.title() == "Transformation")
        assert settings.isHidden()
        viewer.select_objects((first.guid, second.guid))
        assert not settings.isHidden()
        translation = settings.findChild(QLineEdit, "object.translation")
        rotation = settings.findChild(QLineEdit, "object.rotation")
        scale = settings.findChild(QLineEdit, "object.scale")
        assert translation.placeholderText() == scale.placeholderText() == "Mixed"

        translation.selectAll()
        QTest.keyClicks(translation, "[3, 4, 5]")
        QTest.keyClick(translation, Qt.Key.Key_Return)
        shift = Translation.from_vector([3, 4, 5])
        assert first.transformation == shift * original and second.transformation == shift
        assert tuple(first.worldtransformation.translation_vector) == (13.0, 4.0, 5.0)
        assert tuple(second.worldtransformation.translation_vector) == (3.0, 4.0, 5.0)
        assert first.item is second.item is point and tuple(point) == (0.0, 0.0, 0.0)
        drawing = viewer._presenter.drawing
        np.testing.assert_allclose(drawing.positions(frozenset({first.guid})), [[13.0, 4.0, 5.0]])
        assert len(viewer.editor.history) == 1
        assert viewer.editor.undo()
        assert first.transformation == original and second.transformation == moved
        assert translation.placeholderText() == "Mixed"
        assert viewer.editor.redo()

        rotation.selectAll()
        QTest.keyClicks(rotation, "[0, 0, 90]")
        QTest.keyClick(rotation, Qt.Key.Key_Return)
        turn = Rotation.from_euler_angles([0, 0, pi / 2])
        assert first.transformation == shift * turn * original and second.transformation == shift * turn

        scale.selectAll()
        QTest.keyClicks(scale, "[2, 2, 2]")
        QTest.keyClick(scale, Qt.Key.Key_Return)
        expected = shift * turn * Scale.from_factors([2, 2, 2])
        assert first.transformation == second.transformation == expected

        settings.findChild(QPushButton, "object.transformation.reset").click()
        assert first.transformation is second.transformation is None
        assert viewer.editor.undo()
        assert first.transformation == second.transformation == expected
        path = tmp_path / "transformed.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored, other = (viewer.scene.object(obj.guid) for obj in (first, second))
        assert restored.item is other.item
        assert restored.transformation == other.transformation == expected
        assert tuple(restored.worldtransformation.translation_vector) == (13.0, 4.0, 5.0)
        assert settings.isHidden()
    finally:
        viewer.window.close()


def test_transformation_matrix_handles_non_affine_placements(monkeypatch):
    scene = Scene()
    projection = Transformation([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0.1, 0, 0, 1]])
    group = scene.add_group("Assembly", transformation=projection)
    viewer = Viewer(SceneDocument(scene))
    try:
        viewer.select_object(group.guid)
        settings = next(group for group in viewer.window.findChildren(QGroupBox) if group.title() == "Transformation")
        assert not settings.findChild(QLineEdit, "object.rotation").isEnabled()
        edit_matrix = settings.findChild(QPushButton, "object.transformation.matrix")
        monkeypatch.setattr(QInputDialog, "getMultiLineText", lambda *args: ("[[1, 0]]", True))
        edit_matrix.click()
        assert not viewer.editor.history and group.transformation == projection
        assert "four rows" in viewer.window.findChild(QLabel, "objectSettingsError").text()

        monkeypatch.setattr(QInputDialog, "getMultiLineText", lambda *args: ("[[1, 0, 0, 2], [0, 1, 0, 3], [0, 0, 1, 4], [0, 0, 0, 1]]", True))
        edit_matrix.click()
        assert group.transformation == Translation.from_vector([2, 3, 4])
        assert settings.findChild(QLineEdit, "object.rotation").isEnabled()
        assert viewer.editor.undo() and group.transformation == projection
    finally:
        viewer.window.close()


def test_object_settings_discover_core_fields_and_preserve_mesh_colors(tmp_path, monkeypatch, masonry_document):
    def update_spacing(target, value):
        if value <= 0:
            raise ValueError("Spacing must be positive.")
        target.spacing = value

    class WallObject(MeshObject):
        __scene_state_namespace__ = "example.WallObject"
        __scene_state_fields__ = (SceneStateField("spacing", float, editable=True, update=update_spacing),)
        spacing = 1.0

    scene = masonry_document.scene
    block = scene.objects[0]
    extension = scene.add_object(WallObject(item=block.item))
    block.facecolor[0] = Color.blue()
    block.show_edges = False
    original = block.facecolor.default
    viewer = Viewer(SceneDocument(scene))
    try:
        viewer.select_object(extension.guid)
        spacing = viewer.window.findChild(QLineEdit, "object.spacing")
        assert spacing.text() == "1.0"
        spacing.selectAll()
        QTest.keyClicks(spacing, "0")
        QTest.keyClick(spacing, Qt.Key.Key_Return)
        assert extension.spacing == 1.0
        assert not viewer.editor.undo()

        spacing.selectAll()
        QTest.keyClicks(spacing, "2.5")
        QTest.keyClick(spacing, Qt.Key.Key_Return)
        assert extension.spacing == 2.5
        assert viewer.editor.undo()
        assert extension.spacing == 1.0

        viewer.select_object(block.guid)
        assert viewer.window.findChild(QLineEdit, "object.spacing") is None
        face_color = viewer.window.findChild(QToolButton, "object.facecolor")

        def choose_green(initial, *_):
            assert initial.name() == original.hex
            return QColor("#00ff00")

        monkeypatch.setattr(QColorDialog, "getColor", choose_green)
        face_color.click()
        assert block.facecolor.default == Color.green()
        assert block.facecolor[0] == Color.blue()
        assert viewer.editor.undo()
        assert block.facecolor.default == original
        assert block.facecolor[0] == Color.blue()
        assert viewer.editor.redo()

        key_field = viewer.window.findChild(QLineEdit, "object.edgekeys")
        edge = next(block.mesh.edges())
        assert key_field.text() == "All"
        key_field.selectAll()
        QTest.keyClicks(key_field, f"[[{edge[0]}, {edge[1]}]]")
        QTest.keyClick(key_field, Qt.Key.Key_Return)
        toggle = viewer.window.findChild(QCheckBox, "object.show_edges")
        assert block.edgekeys == [edge]
        assert not block.show_edges
        toggle.click()
        assert block.show_edges and block.selected_edges() == [edge]
        toggle.click()
        assert not block.show_edges
        assert block.edgekeys == [edge]

        scene.remove(extension)
        path = tmp_path / "settings.compasscene"
        viewer.save_document(path)
        restored = SceneFileStore().load(path).scene.object(block.guid)
        assert restored.facecolor.default == Color.green()
        assert restored.facecolor[0] == Color.blue()
        assert not restored.show_edges and restored.edgekeys == [edge]
    finally:
        viewer.window.close()


def test_app_can_place_an_action_and_run_it_from_python():
    calls = []

    class App:
        def register(self, registry):
            registry.add_action(Action("app.inspect", "Inspect", calls.append))
            registry.add_panel(Panel("app.info", "Info", lambda viewer: QLabel(viewer.scene.name)))
            registry.set_layout(WindowLayout(toolbar=("app.inspect",), left_panel="app.info"))

    scene = Scene(name="Custom test", context="ViewerPrototype")
    viewer = Viewer(SceneDocument(scene), extensions=[App()])
    window = viewer._window
    assert window.findChild(QMenuBar) is None
    dock = window.findChild(QDockWidget, "app.info")
    assert window.dockWidgetArea(dock) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert dock.widget().text() == "Custom test"

    window.findChild(QToolBar).actions()[0].trigger()
    viewer.run_action("app.inspect")
    assert calls == [viewer, viewer]
    with pytest.raises(KeyError, match="app.inspect"):
        Viewer(SceneDocument(scene), extensions=[]).run_action("app.inspect")
    window.close()


def test_viewer_uses_registered_scene_operation_at_startup_and_refresh(masonry_document):
    class WallObject(MeshObject):
        pass

    calls = []

    def draw_wall(scene, target: WallObject, runtime):
        calls.append(target.name)
        return [MeshRenderer.draw(target)]

    register_scene_operation("ViewerPrototype", WallObject, "draw", draw_wall)

    source = masonry_document.scene.objects[0]
    scene = Scene(context="ViewerPrototype")
    obj = WallObject(item=source.item, name="Wall")
    scene.add_object(obj)
    viewer = Viewer(SceneDocument(scene), extensions=[])
    assert calls == ["Wall"]

    viewer.editor.execute(RenameObject(obj.guid, "Renamed wall"))
    assert calls == ["Wall"]

    obj.name = "Changed through Core"
    viewer.refresh_scene()
    assert calls == ["Wall", "Changed through Core"]
    viewer._window.close()


@pytest.fixture
def selection_ui():
    """Supply a custom layout for the action and selection integration checks."""

    class SelectionUI:
        def register(self, registry: ExtensionRegistry) -> None:
            registry.add_action(Action("app.elevation", "Elevation", self.show_elevation, shortcut="Shift+E"))
            registry.add_action(Action("app.fit", "Fit Scene", Viewer.fit_scene))
            registry.add_panel(Panel("app.selection", "Selection Summary", self.selection_summary))
            registry.add_panel(scene_panel())
            registry.set_layout(
                WindowLayout(
                    menus=(Menu("View", ("app.elevation", None, "app.fit")),),
                    toolbar=("app.elevation", "app.fit"),
                    left_panel="app.selection",
                    right_panel="viewer.scene",
                )
            )

        def show_elevation(self, viewer: Viewer) -> None:
            viewer.set_view(View.FRONT)
            viewer.fit_scene()

        def selection_summary(self, viewer: Viewer) -> QLabel:
            label = QLabel()

            def update() -> None:
                names = [viewer.scene.object(guid).name for guid in viewer.selected_object_guids]
                label.setText("\n".join(names) if names else "Select an object in the scene.")

            viewer.selection_changed.connect(update)
            viewer.scene_refreshed.connect(update)
            update()
            return label

    return SelectionUI()


def test_custom_layout_shares_actions_and_tracks_the_active_selection(selection_ui):
    scene = Scene()
    scene.add(Box(2.4, 1.2, 0.65), name="Base")
    viewer = Viewer(SceneDocument(scene), extensions=(selection_ui,))
    window = viewer.window
    try:
        elevation = _menu_action(viewer, "View", "Elevation")
        fit_scene = _menu_action(viewer, "View", "Fit Scene")
        assert window.findChild(QToolBar).actions() == [elevation, fit_scene]
        assert viewer.has_sidebar("left") and viewer.has_sidebar("right")
        summary = window.findChild(QDockWidget, "app.selection").findChild(QLabel)
        assert summary.text() == "Select an object in the scene."
        elevation.trigger()
        assert viewer.view is View.FRONT

        target = viewer.scene.objects[0]
        viewer.select_object(target.guid)
        assert summary.text() == target.name
        viewer.editor.execute(RenameObject(target.guid, "Renamed base"))
        assert summary.text() == "Renamed base"
        assert viewer.editor.undo()
        assert summary.text() == "Base"
    finally:
        window.close()


def test_open_action_replaces_document_and_updates_scene_panel(tmp_path, monkeypatch, masonry_document):
    initial = Scene(name="Initial", context="ViewerPrototype")
    path = tmp_path / "wall.compasscene"
    SceneFileStore().save(masonry_document, path)
    config = ViewerConfig(window=WindowConfig(width=900, height=540))
    viewer = Viewer(SceneDocument(initial), config=config)
    assert viewer.window.width() == 900
    assert viewer.window.height() == 540

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(path), ""))
    viewer.run_action("viewer.open")
    assert viewer.window.findChild(QTreeWidget, "viewerSceneTree").topLevelItemCount() == 12
    assert len(viewer.scene.objects) == 12

    previous = viewer.editor
    unsupported = Scene(context="ViewerPrototype")
    unsupported.add(Quaternion(1, 0, 0, 0))
    SceneFileStore().save(SceneDocument(unsupported), path)
    with pytest.raises(TypeError, match="No renderer"):
        viewer.open_document(path)
    assert viewer.editor is previous
    assert viewer.window.findChild(QTreeWidget, "viewerSceneTree").topLevelItemCount() == 12

    saved = tmp_path / "copy.compasscene"

    def choose_save(dialog):
        assert dialog.defaultSuffix() == "compasscene"
        return QFileDialog.DialogCode.Accepted

    monkeypatch.setattr(QFileDialog, "exec", choose_save)
    monkeypatch.setattr(QFileDialog, "selectedFiles", lambda dialog: [str(saved)])
    viewer.run_action("viewer.save_as")
    assert len(SceneFileStore().load(saved).scene.objects) == 12
    viewer.window.close()


def _pixels(image):
    assert not image.isNull()
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    return np.frombuffer(rgba.constBits(), dtype=np.uint8).reshape(-1, 4).copy()


def _shows_clay(pixels):
    return np.count_nonzero(pixels[:, 0].astype(int) - pixels[:, 2].astype(int) > 20) > 500


@pytest.mark.parametrize("suffix", ["ply", "spz"])
def test_gaussian_import_place_and_reopen(monkeypatch, tmp_path, suffix):
    splats = GaussianSplats([[0, 0, 0]], [[0.3, 0.1, 0.1]], [[1, 0, 0, 0]], [0.8], [[[1, -1, 0]]])
    scan = tmp_path / f"Scan.{suffix}"
    (splats.to_ply if suffix == "ply" else splats.to_spz)(scan)
    viewer = Viewer(SceneDocument(Scene()))
    try:

        def choose_scan(*args, **kwargs):
            assert "*.ply *.spz" in kwargs["filter"]
            return str(scan), "Gaussian Splats"

        monkeypatch.setattr(QFileDialog, "getOpenFileName", choose_scan)
        viewer.run_action("viewer.import_data")
        (imported,) = viewer.editor.document.item_store.values()
        assert isinstance(imported, GaussianSplats)
        assert imported.name == "Scan"
        assert viewer.can_place_data(imported)
        assert not viewer.scene.objects
        viewer.select_items([imported.guid])
        viewer.run_action("viewer.add_selected_data_to_scene")
        (target,) = viewer.scene.objects
        assert target.item is imported
        archive = tmp_path / "scan.compasscene"
        viewer.save_document(archive)
        viewer.open_document(archive)
        assert viewer.scene.object(target.guid).item == imported
        assert viewer._scene_renderer.draw(viewer.scene).splats[0].guid == target.guid
    finally:
        viewer.window.close()


def test_native_pygfx_viewport_paints_and_picks_the_same_geometry(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and a WebGPU adapter.")
    pytest.importorskip("pygfx")

    scene = Scene()
    color = Color.from_hex("#5C92C9")
    box = scene.add(Box(1.0), color=color)
    config = ViewerConfig(viewport=ViewportConfig(backend="pygfx", initial_render_mode=RenderMode.FLAT, initial_view=View.TOP, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = window.centralWidget()
    try:
        window.show()
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert window.findChild(QOpenGLWidget) is None

        def center_rgb():
            viewport._canvas.force_draw()
            image = viewport.grab().toImage()
            return image.pixelColor(image.width() // 2, image.height() // 2).getRgb()[:3]

        assert np.allclose(center_rgb(), color.rgb255, atol=3)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guids == (box.guid,)
        assert center_rgb() != color.rgb255

        window.close()
        assert viewport._renderer is None
        window.show()
        assert QTest.qWaitForWindowExposed(window, 4000)
        viewer.select_objects(())
        assert np.allclose(center_rgb(), color.rgb255, atol=3)
    finally:
        window.close()


def test_native_pygfx_resize_keeps_the_pending_frame_in_camera_proportion(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and a WebGPU adapter.")
    pytest.importorskip("pygfx")

    scene = Scene()
    color = Color.from_hex("#5C92C9")
    scene.add(Box(1.0), color=color, show_edges=False)
    config = ViewerConfig(viewport=ViewportConfig(backend="pygfx", initial_render_mode=RenderMode.FLAT, initial_view=View.TOP, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    canvas = window.centralWidget()._canvas

    def footprint(image):
        pixels = _pixels(image).reshape(image.height(), image.width(), 4)
        coordinates = np.argwhere(np.all(pixels[:, :, :3] == color.rgb255, axis=2))
        return np.ptp(coordinates, axis=0) + 1

    try:
        window.resize(980, 630)
        window.show()
        assert QTest.qWaitForWindowExposed(window, 4000)
        canvas.force_draw()
        before = canvas.grab().toImage()
        previous_frame = canvas._last_image
        initial_footprint = footprint(before)

        window.resize(1230, 630)
        pending = canvas.grab().toImage()
        assert canvas._last_image is previous_frame
        assert pending.width() > before.width() and pending.height() == before.height()
        scale = min(pending.width(), pending.height()) / min(before.width(), before.height())
        np.testing.assert_allclose(footprint(pending), initial_footprint * scale, atol=2)

        canvas.force_draw()
        current = canvas.grab().toImage()
        np.testing.assert_allclose(footprint(current), footprint(pending), atol=2)
    finally:
        window.close()


@pytest.mark.parametrize("samples", [0, 4])
def test_native_gaussian_splats_blend_and_pick(application, samples):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    blue = GaussianSplats([[0, 0, -0.2]], [[0.3, 0.09, 0.07]], [[1, 0, 0, 0]], [0.75], [[[-2, -2, 2]]])
    red = GaussianSplats([[0, 0, 0.2]], [[0.3, 0.09, 0.07]], [[1, 0, 0, 0]], [0.75], [[[2, -2, -2]]])
    front = scene.add(red)
    scene.add(blue)
    cover = scene.add(Box(0.2, 0.2, 0.1), transformation=Translation.from_vector([0, 0, 0.5]), color=Color.green(), show=False)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, background=(0, 0, 0), show_grid=False, samples=samples))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)

        def center_pixel():
            image = viewport.grabFramebuffer()
            return np.array(image.pixelColor(image.width() // 2, image.height() // 2).getRgb()[:3])

        def footprint():
            image = viewport.grabFramebuffer()
            rgb = _pixels(image).reshape(image.height(), image.width(), 4)[:, :, :3]
            y, x = np.nonzero(rgb[:, :, 0] > 20)
            return np.ptp(x), np.ptp(y)

        rgb = center_pixel()
        assert rgb[0] > 160 and 30 < rgb[2] < 65
        width, height = footprint()
        assert width > 2 * height > 20
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guids == (front.guid,)
        assert center_pixel()[1] > 80
        viewer.select_objects(())
        viewer.set_camera_position((0, 0, -5), (0, 0, 0))
        rgb = center_pixel()
        assert rgb[2] > 160 and 30 < rgb[0] < 65

        viewer.set_view(View.TOP)
        viewer.editor.execute(SetObjectAttribute("show", {cover.guid: True}))
        assert center_pixel()[1] > 160 and center_pixel()[0] < 10
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guids == (cover.guid,)
    finally:
        window.close()


@pytest.mark.parametrize("samples", [0, 4])
def test_native_strokes_and_round_markers_have_smooth_edges(application, samples):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    scene.add(Line([-1, -0.5, 0], [1, 0.6, 0]), linecolor=Color.red(), linewidth=2)
    scene.add(Point(-0.7, 0.6, 0), color=Color.blue(), pointsize=20)
    config = ViewerConfig(viewport=ViewportConfig(samples=samples, initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False, background=(0, 0, 0)))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        pixels = _pixels(viewer._viewport.grabFramebuffer())
        for channel in (0, 2):
            values = pixels[:, channel]
            assert np.count_nonzero(values == 255) > 20
            assert np.count_nonzero((values > 0) & (values < 255)) > 20
        assert np.all(pixels[:, 3] == 255)
    finally:
        window.close()


@pytest.mark.parametrize("samples", [0, 4])
@pytest.mark.parametrize("volumetric", [False, True])
def test_native_mesh_strokes_keep_their_width_and_respect_foreground_faces(application, samples, volumetric):
    """Measure interior grid edges in both views and occlude one with a close face."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    grid = VolMesh.from_meshgrid(dx=3.0, nx=4, dy=2.0, ny=3, dz=0.5, nz=1) if volumetric else Mesh.from_meshgrid(dx=3.0, nx=4, dy=2.0, ny=3)
    cover_mesh = Mesh.from_vertices_and_faces([[-0.15, -0.15, 0], [0.15, -0.15, 0], [0.15, 0.15, 0], [-0.15, 0.15, 0]], [[0, 1, 2, 3]])
    scene = Scene()
    edges = Color.from_hex("#243247")
    surface = scene.add(grid, color=Color.from_hex("#CBD5E1"), edgecolor=edges, edgewidth=8, show_faces=True, show_edges=True, show_vertices=False)
    cover = scene.add(cover_mesh, facecolor=Color.green(), show=False, show_edges=False, show_vertices=False)
    config = ViewerConfig(viewport=ViewportConfig(samples=samples, initial_view=View.PERSPECTIVE, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        batch = next(batch for batch in viewport._drawing.components if batch.guid == surface.guid)
        segments = batch.rows[:, :3].reshape(-1, 2, 3)
        segments = segments[np.all(segments[:, :, 2] == segments[:, :, 2].max(), axis=1)]
        points = segments.reshape(-1, 3)[:, :2]
        centers = segments.mean(axis=1)[:, :2]
        interiors = segments[np.all((points.min(axis=0) < centers) & (centers < points.max(axis=0)), axis=1)]
        expected = np.asarray(edges.rgb255)

        def project(points, image):
            matrix = viewport._camera.matrix(viewport.width(), viewport.height())
            clip = np.column_stack((points, np.ones(len(points)))) @ matrix.T
            return (clip[:, :2] / clip[:, 3:] + [1, -1]) * [image.width() / 2, -image.height() / 2]

        for view in (View.TOP, View.PERSPECTIVE):
            viewer.set_view(view)
            image = viewport.grabFramebuffer()
            width_samples = []
            ratio = viewport.devicePixelRatioF()
            offsets = np.arange(-6, 6.01, 0.125)
            for segment in interiors:
                a, b = project(segment, image)
                direction = (b - a) / np.linalg.norm(b - a)
                perpendicular = np.array([-direction[1], direction[0]])
                pixels = np.rint((a + b) / 2 + offsets[:, None] * perpendicular * ratio).astype(int)
                matches = [np.linalg.norm(np.asarray(image.pixelColor(int(x), int(y)).getRgb()[:3]) - expected) < 30 for x, y in pixels]
                width_samples.append(sum(matches) * 0.125)
            assert min(width_samples) >= 7
            assert np.median(width_samples) == pytest.approx(8, abs=0.75)

        center = interiors[len(interiors) // 2].mean(axis=0)
        eye = np.asarray(viewer.camera_settings.position)
        foreground = center + 0.002 * (eye - center)
        assert viewer.editor.execute(SetObjectAttribute("transformation", {cover.guid: Translation.from_vector(foreground)}))
        assert viewer.editor.execute(SetObjectAttribute("show", {cover.guid: True}))
        image = viewport.grabFramebuffer()
        x, y = np.rint(project(center[None, :], image)[0]).astype(int)
        assert image.pixelColor(int(x), int(y)).getRgb()[:3] == Color.green().rgb255
    finally:
        window.close()


@pytest.mark.parametrize("samples", [0, 4])
@pytest.mark.parametrize("kind", ["polygon", "surface", "isocurves", "brep"])
def test_native_geometry_linework_keeps_both_halves_of_the_stroke(application, kind, samples):
    """Keep the full width of linework on a face that slopes toward the camera."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    frame = Frame([0, 0, 0], [1, 0, 0], [0, 1, 1])
    corners = [[0, 0, 0], [1, 0, 0], [1, 1, 1], [0, 1, 1]]
    if kind == "brep":
        block = Box(1, 1, 0.1, frame=frame)
        target = scene.add(block.to_brep(), color=Color.blue(), edgecolor=Color.red(), edgewidth=10, show_edges=True)
    elif kind in {"surface", "isocurves"}:
        target = scene.add(
            PlanarSurface(frame=frame),
            color=Color.blue(),
            boundarycolor=Color.red(),
            boundarywidth=10,
            show_boundary=kind == "surface",
            isocurvecolor=Color.red(),
            isocurvewidth=10,
            show_isocurves=kind == "isocurves",
            uresolution=4,
            vresolution=4,
        )
    else:
        target = scene.add(Polygon(corners), color=Color.blue(), boundarycolor=Color.red(), boundarywidth=10, show_boundary=True)

    config = ViewerConfig(viewport=ViewportConfig(samples=samples, initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    viewport = viewer._viewport
    try:
        viewer.window.show()
        assert QTest.qWaitForWindowExposed(viewer.window, 4000)
        batch = next(batch for batch in viewport._drawing.components if batch.guid == target.guid)
        segments = batch.rows[:, :3].reshape(-1, 2, 3)
        horizontal = segments[np.isclose(segments[:, 0, 1], segments[:, 1, 1])]
        center = horizontal.mean(axis=1)[np.argmin(horizontal[:, 0, 1])]
        image = viewport.grabFramebuffer()
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ [*center, 1]
        x, y = clip[:2] / clip[3]
        px = round((1 + x) * image.width() / 2)
        py = (1 - y) * image.height() / 2
        ratio = viewport.devicePixelRatioF()
        for side in (-1, 1):
            assert image.pixelColor(px, round(py + side * 3 * ratio)).getRgb()[:3] == Color.red().rgb255

        scene.add(Box(0.1, 0.1, 0.01), transformation=Translation.from_vector(center + [0, 0, 0.02]), color=Color.green(), show_edges=False)
        viewer.refresh_scene()
        image = viewport.grabFramebuffer()
        assert image.pixelColor(px, round(py)).getRgb()[:3] == Color.green().rgb255
    finally:
        viewer.window.close()


def test_native_opaque_strokes_batch_across_owners_and_tint_only_the_selection(application):
    """Coalesce compatible strokes and retain each occurrence's appearance and picking."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    heights = [-0.6, -0.2, 0.2, 0.6]
    colors = [Color.red(), Color.blue(), Color.red(), Color.green()]
    widths = [6, 6, 6, 12]
    occurrences = [scene.add(Line([-1, y, 0], [1, y, 0]), linecolor=color, linewidth=width) for y, color, width in zip(heights, colors, widths)]
    config = ViewerConfig(appearance="light", viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False, background=(0, 0, 0)))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        viewport.grabFramebuffer()
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())
        clip = matrix @ np.array([[0, y, 0, 1] for y in heights]).T
        ndc = clip[:2] / clip[3]
        logical = (ndc.T + [1, -1]) * [viewport.width() / 2, -viewport.height() / 2]
        physical = np.rint(logical * viewport.devicePixelRatioF()).astype(int)

        with patch.object(GL, "glDrawArrays", wraps=GL.glDrawArrays) as draws, patch.object(GL, "glBufferData", wraps=GL.glBufferData) as uploads:
            image = viewport.grabFramebuffer()
            assert [call.args[1:] for call in draws.call_args_list if call.args[0] == GL.GL_LINES] == [(0, 6), (6, 2)]
            assert [image.pixelColor(int(x), int(y)).getRgb()[:3] for x, y in physical] == [color.rgb255 for color in colors]

            x, y = logical[1]
            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)))
            assert viewer.selected_object_guid == occurrences[1].guid
            draws.reset_mock()
            image = viewport.grabFramebuffer()
            assert [call.args[1:] for call in draws.call_args_list if call.args[0] == GL.GL_LINES] == [(0, 2), (2, 2), (4, 2), (6, 2)]
            uploads.assert_not_called()
            expected = [np.asarray(color.rgb255) for color in colors]
            expected[1] = 0.2 * expected[1] + 0.8 * np.asarray(LIGHT_THEME.selection) * 255
            np.testing.assert_allclose([image.pixelColor(int(x), int(y)).getRgb()[:3] for x, y in physical], expected, atol=1)
    finally:
        window.close()


def test_native_group_placement_updates_only_moved_mesh_buffers(application):
    """Move, pick, undo, and redo an indexed mesh using only buffer subrange transfers."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    old, new, fixed = -1.0, 0.0, 1.0
    group = scene.add_group("Moving assembly", transformation=Translation.from_vector([old, 0, 0]))
    mesh = Mesh.from_vertices_and_faces([[-0.3, -0.3, 0], [0.3, -0.3, 0], [0.3, 0.3, 0], [-0.3, 0.3, 0]], [[0, 1, 2, 3]])
    moving = scene.add(mesh, parent=group, facecolor=Color.red(), show_vertices=True, vertexcolor=Color.blue())
    other = scene.add(mesh, transformation=Translation.from_vector([fixed, 0, 0]), facecolor=Color.green(), show_vertices=True)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False, background=(0, 0, 0)))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        viewport.grabFramebuffer()
        before = viewer._presenter.drawing
        part = before.ranges[moving.guid]
        neighbor = before.ranges[other.guid]

        def screen(x, y=0):
            matrix = viewport._camera.matrix(viewport.width(), viewport.height())
            clip = matrix @ np.array([x, y, 0, 1])
            sx, sy = clip[:2] / clip[3]
            return QPoint(round((sx + 1) * viewport.width() / 2), round((1 - sy) * viewport.height() / 2))

        def color(image, point):
            ratio = viewport.devicePixelRatioF()
            return image.pixelColor(round(point.x() * ratio), round(point.y() * ratio)).getRgb()[:3]

        with patch.object(GL, "glBufferData", wraps=GL.glBufferData) as full, patch.object(GL, "glBufferSubData", wraps=GL.glBufferSubData) as partial:
            move = Translation.from_vector([new, 0, 0])
            assert viewer.editor.execute(SetObjectAttribute("transformation", {group.guid: move}))
            moved = viewer._presenter.drawing
            image = viewport.grabFramebuffer()
            assert color(image, screen(new)) == Color.red().rgb255
            assert color(image, screen(new - 0.3, -0.3)) == Color.blue().rgb255
            assert color(image, screen(old)) == (0, 0, 0)
            assert color(image, screen(fixed)) == Color.green().rgb255
            np.testing.assert_allclose(moved.vertices[part.start : part.stop, 0], before.vertices[part.start : part.stop, 0] + 1, atol=1e-7)
            np.testing.assert_array_equal(moved.vertices[neighbor.start : neighbor.stop], before.vertices[neighbor.start : neighbor.stop])
            assert viewer._presenter.placement_updates == {moving.guid}
            assert sum(call.args[2] for call in partial.call_args_list) == (6 + 8 + 4) * 6 * 4 + 4 * 8 * 4 + 4 * 4 * 4
            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=screen(new))
            assert viewer.selected_object_guid == moving.guid

            viewer.select_objects(())
            assert viewer.editor.undo()
            image = viewport.grabFramebuffer()
            assert color(image, screen(old)) == Color.red().rgb255
            assert color(image, screen(new)) == (0, 0, 0)
            assert viewer.editor.redo()
            assert color(viewport.grabFramebuffer(), screen(new)) == Color.red().rgb255
            full.assert_not_called()
    finally:
        window.close()


@pytest.mark.parametrize("profile", ["bare", "standard", "custom"])
def test_native_viewport_draws_and_changes_view(profile, application, masonry_document, selection_ui):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    document = masonry_document
    document.scene.objects[0].color = Color.from_hex("#DD6622")
    extensions = {"bare": (), "standard": None, "custom": (selection_ui,)}[profile]
    background = (0.12, 0.18, 0.32)
    config = ViewerConfig(viewport=ViewportConfig(background=background))
    viewer = Viewer(document, config=config, extensions=extensions)
    window = viewer._window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        for _ in range(10):
            QTest.qWait(100)
            image = window.screen().grabWindow(window.winId()).toImage()
            if not image.isNull() and _shows_clay(_pixels(image)):
                break
        else:
            pytest.fail("The composed window does not show the rendered wall.")
        before = _pixels(viewport.grabFramebuffer())
        assert _shows_clay(before)
        assert np.any(np.all(np.abs(before[:, :3] - np.array(background) * 255) <= 1, axis=1))

        if profile == "bare":
            assert window.findChild(QToolBar) is None
            assert not window.findChildren(QDockWidget)
            QTest.keyClick(viewport, Qt.Key.Key_2)
        else:
            actions = window.findChild(QToolBar).actions()
            title = "Top" if profile == "standard" else "Elevation"
            next(action for action in actions if action.text() == title).trigger()
        after = _pixels(viewport.grabFramebuffer())
        assert _shows_clay(after)
        assert np.count_nonzero(before != after) > 1000
        if profile == "custom":
            viewer.set_view(View.PERSPECTIVE)
            viewport.setFocus()
            QTest.keyClick(viewport, Qt.Key.Key_E, Qt.KeyboardModifier.ShiftModifier)
            assert viewer.view is View.FRONT
    finally:
        window.close()


def test_native_world_orientation_is_anchored_and_tracks_camera(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    config = ViewerConfig(appearance="dark", viewport=ViewportConfig(initial_view=View.TOP, show_grid=False))
    viewer = Viewer(SceneDocument(Scene()), config=config)
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    overlay = viewport.findChild(OrientationOverlay)
    x_color = QColor.fromRgbF(*DARK_THEME.x_axis).getRgb()[:3]

    def corner():
        screenshot = window.screen().grabWindow(window.winId())
        ratio = screenshot.devicePixelRatio()
        origin = overlay.mapTo(window, QPoint(0, 0))
        rect = QRect(
            round(origin.x() * ratio),
            round(origin.y() * ratio),
            round(overlay.width() * ratio),
            round(overlay.height() * ratio),
        )
        return _pixels(screenshot.toImage().copy(rect))

    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert overlay.x() == 12 and viewport.height() - overlay.y() - overlay.height() == 12
        assert overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        for _ in range(10):
            QTest.qWait(100)
            top = corner()
            if np.any(np.all(top[:, :3] == x_color, axis=1)):
                break
        else:
            pytest.fail("The composed viewport does not show the world orientation overlay.")

        QTest.keyClick(viewport, Qt.Key.Key_3)
        for _ in range(10):
            QTest.qWait(100)
            front = corner()
            if np.count_nonzero(front != top) > 100:
                break
        else:
            pytest.fail("The world orientation did not turn with the camera.")
        assert viewer.view is View.FRONT
    finally:
        window.close()


@pytest.mark.parametrize(("appearance", "theme"), [("light", LIGHT_THEME), ("dark", DARK_THEME)], ids=["light", "dark"])
def test_native_selection_grid_theme_and_multisampling(application, appearance, theme, monkeypatch):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Assembly")
    block = group.add(Box(1, 1, 1).to_tessellation().to_mesh(), color="ff0000", show_edges=False, show_vertices=False)
    viewer = Viewer(
        SceneDocument(scene),
        config=ViewerConfig(appearance=appearance, viewport=ViewportConfig(initial_view=View.TOP)),
    )
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    panel = window.findChild(QTreeWidget, "viewerSceneTree")
    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert window.palette().color(QPalette.ColorRole.Window).name() == theme.window.lower()
        image = viewport.grabFramebuffer()
        assert np.any(np.all(np.abs(_pixels(image)[:, :3] - np.array(theme.background) * 255) <= 1, axis=1))
        center_x, center_y = image.width() // 2, image.height() // 2
        red = image.pixelColor(center_x, center_y)
        assert red.red() > red.blue()

        viewport.makeCurrent()
        try:
            assert int(GL.glGetIntegerv(GL.GL_SAMPLES)) > 1
            assert GL.glIsEnabled(GL.GL_MULTISAMPLE)
        finally:
            viewport.doneCurrent()

        group_item = panel.topLevelItem(0)
        block_item = group_item.child(0)
        row_center = panel.visualItemRect(block_item).center()
        QTest.mouseClick(panel.viewport(), Qt.MouseButton.LeftButton, pos=row_center)
        assert viewer.selected_object_guid == block.guid
        yellow = viewport.grabFramebuffer().pixelColor(center_x, center_y)
        assert theme.selection == (1.0, 1.0, 0.0)
        assert yellow.red() > 180 and yellow.green() > 150 and yellow.blue() < 50
        assert block.color.rgb == (1.0, 0.0, 0.0)
        viewer.select_object(group.guid)
        assert panel.currentItem() is group_item
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == yellow
        viewer.select_object(block.guid)
        viewer.set_viewport_colors(ViewportColors(selection=(0.0, 1.0, 1.0)))
        cyan = viewport.grabFramebuffer().pixelColor(center_x, center_y)
        assert cyan.blue() > cyan.red()
        viewer.set_viewport_colors(ViewportColors())
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == yellow

        color = window.findChild(QToolButton, "object.facecolor")
        window.findChild(QScrollArea).ensureWidgetVisible(color)
        monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#00ff00"))
        QTest.mouseClick(color, Qt.MouseButton.LeftButton)
        green = viewport.grabFramebuffer().pixelColor(center_x, center_y)
        assert block.facecolor.default.hex == "#00ff00"
        assert green.green() > yellow.green()
        viewer.run_action("viewer.undo")
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == yellow
        viewer.run_action("viewer.redo")
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == green

        visible = window.findChild(QCheckBox, "object.show")
        visible.click()
        assert block.show is False
        assert viewer.selected_object_guid == block.guid
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) != green
        viewer.run_action("viewer.undo")
        assert viewport.grabFramebuffer().pixelColor(center_x, center_y) == green

        viewer.select_object(None)
        group_item.setExpanded(False)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guid == block.guid
        assert panel.currentItem() is block_item
        assert group_item.isExpanded()

        grid = _pixels(viewport.grabFramebuffer())
        viewer.run_action("viewer.grid")
        assert np.count_nonzero(grid != _pixels(viewport.grabFramebuffer())) > 500

        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().topLeft() + QPoint(2, 2))
        assert viewer.selected_object_guid is None
        assert panel.currentItem() is None
    finally:
        window.close()


def test_native_point_draws_edits_and_reopens(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    point = Point(100, 50, 5)
    marker = scene.add(point, name="Survey point", color=Color.red())
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(show_grid=False)))
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        initial = viewport.grabFramebuffer()
        assert initial.pixelColor(initial.rect().center()).red() == 255
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guid == marker.guid
        highlighted = viewport.grabFramebuffer()
        np.testing.assert_allclose(highlighted.pixelColor(highlighted.rect().center()).getRgb()[:3], (255, 204, 0), atol=1)

        size = window.findChild(QLineEdit, "object.pointsize")
        assert size.accessibleName() == "Point size"
        assert size.text() == "6.0"
        size.selectAll()
        QTest.keyClicks(size, "12")
        QTest.keyClick(size, Qt.Key.Key_Return)
        assert marker.pointsize == 12
        assert viewer.editor.undo()
        assert marker.pointsize == 6
        assert viewer.editor.redo()

        path = tmp_path / "point.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(marker.guid)
        assert isinstance(restored, PointObject)
        assert restored.point.guid == point.guid and restored.point == point
        assert restored.color == Color.red() and restored.pointsize == 12

        image = viewport.grabFramebuffer()
        red = np.array([255, 0, 0])
        before = np.count_nonzero(np.all(_pixels(initial)[:, :3] == red, axis=1))
        after = np.count_nonzero(np.all(_pixels(image)[:, :3] == red, axis=1))
        assert before > 0 and after > before
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guid == marker.guid
    finally:
        window.close()


@pytest.mark.parametrize("mode", [RenderMode.FLAT, RenderMode.GHOSTED])
def test_native_points_and_vertices_have_distinct_drawn_and_pickable_footprints(application, mode):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    point = scene.add(Point(-1, 0, 0), color=Color.red(), pointsize=24)
    cloud = scene.add(Pointcloud([[0, 0, 0]]), color=Color.green(), pointsize=24)
    mesh = Mesh.from_vertices_and_faces([[1, 0, 0], [1.4, 0.2, 0], [1, 0.35, 0]], [[0, 1, 2]])
    vertex = scene.add(mesh, show_faces=False, show_edges=False, show_vertices=True, vertexkeys=[0], vertexcolor=Color.blue(), vertexsize=24)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=mode, show_grid=False, background=(0, 0, 0)))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        image = viewport.grabFramebuffer()
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())
        ratio = viewport.devicePixelRatioF()
        intensity = 128 if mode is RenderMode.GHOSTED else 255
        for x, target, channel in ((-1, point, 0), (0, cloud, 1), (1, vertex, 2)):
            clip = matrix @ np.array([x, 0, 0, 1])
            sx, sy = clip[:2] / clip[3]
            center_x, center_y = (sx + 1) * viewport.width() / 2, (1 - sy) * viewport.height() / 2
            edge = image.pixelColor(round((center_x + 10) * ratio), round(center_y * ratio)).getRgb()[:3]
            corner = image.pixelColor(round((center_x + 10) * ratio), round((center_y - 10) * ratio)).getRgb()[:3]
            assert edge[channel] == pytest.approx(intensity, abs=2)
            expected = target.guid if target is vertex else None
            assert corner[channel] == pytest.approx(intensity if expected else 0, abs=2)
            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(center_x + 10), round(center_y - 10)))
            assert viewer.selected_object_guid == expected
            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(center_x), round(center_y)))
            assert viewer.selected_object_guid == target.guid
    finally:
        window.close()


def test_native_line_picks_near_thin_stroke_and_reopens_with_edited_width(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    line = Line([-1, 0, 0], [1, 0, 0])
    occurrence = scene.add(line, name="Survey line", color=Color.red())
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        image = viewport.grabFramebuffer()
        pixels = _pixels(image).reshape(image.height(), image.width(), 4)
        red = np.argwhere(np.all(pixels[:, :, :3] == channel_color(occurrence, "linecolor").rgb255, axis=2))
        assert len(red) > 30
        y, x = (red.mean(axis=0) + 0.5) / viewport.devicePixelRatioF()
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y) + 3))
        assert viewer.selected_object_guid == occurrence.guid

        width = window.findChild(QLineEdit, "object.linewidth")
        assert width.accessibleName() == "Line width"
        assert float(width.text()) == 1.0
        window.findChild(QScrollArea).ensureWidgetVisible(width)
        width.selectAll()
        QTest.keyClicks(width, "5")
        QTest.keyClick(width, Qt.Key.Key_Return)
        assert occurrence.linewidth == 5.0
        assert viewer.editor.undo() and occurrence.linewidth == 1.0
        assert viewer.editor.redo() and occurrence.linewidth == 5.0

        path = tmp_path / "line.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(occurrence.guid)
        assert isinstance(restored, LineObject)
        assert restored.line.guid == line.guid and restored.line == line
        assert restored.linewidth == 5.0 and restored.color == Color.red() and restored.show
    finally:
        window.close()


def test_native_arc_settings_endpoint_gap_and_archive(application, tmp_path):
    """Exercise the analytic arc through picking, settings, and archive reopen."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    arc = Arc(0.85, pi / 6, 7 * pi / 6, frame=Frame([0.4, 0.1, 0]))
    occurrence = scene.add(arc, name="Survey arc", color=Color.red())
    scene.add(Point(-1.4, -0.9, 0))
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    window.activateWindow()

    def pick(point, offset=0):
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([*point, 1])
        cx, cy = clip[:2] / clip[3]
        pixel = QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2) + offset)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        pixel_color = _pixels(viewport.grabFramebuffer())[:, :3]
        assert np.any(np.all(pixel_color == channel_color(occurrence, "linecolor").rgb255, axis=1))
        midpoint = arc.point_at(0.5)
        gap = arc.center - (midpoint - arc.center)
        pick(gap)
        assert viewer.selected_object_guid is None
        viewer.set_render_mode(RenderMode.WIREFRAME)
        pick(midpoint, offset=2)
        assert viewer.selected_object_guid == occurrence.guid
        assert window.findChild(QToolButton, "object.color") is not None
        assert window.findChild(QCheckBox, "object.show").isChecked()
        width = window.findChild(QLineEdit, "object.linewidth")
        width.selectAll()
        QTest.keyClicks(width, "5")
        QTest.keyClick(width, Qt.Key.Key_Return)
        assert occurrence.linewidth == 5
        assert viewer.editor.undo() and occurrence.linewidth == 1
        assert viewer.editor.redo() and occurrence.linewidth == 5

        show_endpoints = window.findChild(QCheckBox, "object.show_endpoints")
        assert not show_endpoints.isChecked()
        show_endpoints.click()
        assert occurrence.show_endpoints
        endpoint_size = window.findChild(QLineEdit, "object.endpointsize")
        endpoint_size.selectAll()
        QTest.keyClicks(endpoint_size, "18")
        QTest.keyClick(endpoint_size, Qt.Key.Key_Return)
        assert occurrence.endpointsize == 18
        pick(arc.point_at(1), offset=7)
        assert viewer.selected_object_guid == occurrence.guid
        show_endpoints.click()
        pick(arc.point_at(1), offset=7)
        assert viewer.selected_object_guid is None
        assert viewer.editor.undo() and occurrence.show_endpoints

        path = tmp_path / "arc.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(occurrence.guid)
        assert isinstance(restored, ArcObject)
        assert restored.arc == arc and restored.arc.guid == arc.guid
        assert restored.linewidth == 5 and restored.color == Color.red()
        assert restored.show_endpoints and restored.endpointsize == 18
        pick(restored.arc.point_at(1), offset=7)
        assert viewer.selected_object_guid == occurrence.guid
    finally:
        window.close()


def test_native_parametric_curve_settings_picking_and_reopen(application, tmp_path):
    """Edit the sampled display while keeping the analytic Bézier bound."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    curve = Bezier([[-0.8, -0.4, 0], [0, 1.2, 0], [0.8, -0.4, 0]])
    target = scene.add(curve, resolution=8, color=Color.red())
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    window.activateWindow()

    def pick(parameter):
        point = curve.point_at(parameter)
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([*point, 1])
        x, y = clip[:2] / clip[3]
        pixel = QPoint(round((x + 1) * viewport.width() / 2), round((1 - y) * viewport.height() / 2))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        pick(0.5)
        assert viewer.selected_object_guid == target.guid
        resolution = window.findChild(QLineEdit, "object.resolution")
        assert resolution.text() == "8"
        resolution.selectAll()
        QTest.keyClicks(resolution, "16")
        QTest.keyClick(resolution, Qt.Key.Key_Return)
        assert target.resolution == 16
        assert viewer._presenter.drawing.components[0].rows.shape == (32, 6)
        assert viewer.editor.undo() and target.resolution == 8
        assert viewer.editor.redo() and target.resolution == 16
        window.findChild(QCheckBox, "object.show_endpoints").click()
        window.findChild(QCheckBox, "object.show_lines").click()
        assert target.show_endpoints and not target.show_lines
        pick(0.5)
        assert viewer.selected_object_guid is None
        pick(0)
        assert viewer.selected_object_guid == target.guid

        filename = tmp_path / "parametric-curve.compasscene"
        viewer.save_document(filename)
        viewer.open_document(filename)
        restored = viewer.scene.object(target.guid)
        assert isinstance(restored, CurveObject) and isinstance(restored.curve, Bezier)
        assert restored.curve.guid == curve.guid and restored.curve.points == curve.points
        assert restored.resolution == 16 and restored.show_endpoints and not restored.show_lines
        pick(0)
        assert viewer.selected_object_guid == target.guid
    finally:
        window.close()


def test_native_parametric_surface_lighting_interpolates_analytic_normals(application):
    """Check lighting within one facet of an analytic cylinder and its polygonal conversion."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    surface = CylindricalSurface(1)
    scene = Scene()
    scene.add(
        surface,
        color=Color.red(),
        transformation=Translation.from_vector([-1.4, 0, 0]),
        uresolution=8,
        vresolution=2,
        show_boundary=False,
    )
    scene.add(
        surface.to_polygonal_surface(nu=8, nv=2),
        color=Color.red(),
        transformation=Translation.from_vector([1.4, 0, 0]),
        show_edges=False,
        show_vertices=False,
    )
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.FRONT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())

        def sample(framebuffer, center):
            values = []
            for x in (-0.58, -0.36, -0.12):
                clip = matrix @ np.array([center + x, 0, 0.35, 1])
                cx, cy = clip[:2] / clip[3]
                pixel = QPoint(round((cx + 1) * framebuffer.width() / 2), round((1 - cy) * framebuffer.height() / 2))
                values.append(framebuffer.pixelColor(pixel).red())
            return values

        lit = viewport.grabFramebuffer()
        analytic = sample(lit, -1.4)
        polygonal = sample(lit, 1.4)
        assert analytic[0] + 4 < analytic[1] < analytic[2] - 4
        assert max(polygonal) - min(polygonal) <= 1

        viewer.set_render_mode(RenderMode.FLAT)
        flat = viewport.grabFramebuffer()
        assert sample(flat, -1.4) == sample(flat, 1.4) == [255, 255, 255]
    finally:
        window.close()


def test_native_surface_settings_picking_and_reopen(application, tmp_path):
    """Edit Core surface channels and reopen the analytic patch."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    surface = PlanarSurface(1.6, 1.4, frame=Frame([-0.8, -0.7, 0]))
    target = scene.add(surface, uresolution=2, vresolution=2, color=Color.red(), isocurvecolor=Color.green())
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    window.activateWindow()

    def pick(x, y):
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([x, y, 0, 1])
        cx, cy = clip[:2] / clip[3]
        pixel = QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        viewer.set_render_mode(RenderMode.FLAT)
        framebuffer = viewport.grabFramebuffer()
        assert framebuffer.pixelColor(framebuffer.rect().center()).red() == 255
        pick(0.2, 0.3)
        assert viewer.selected_object_guid == target.guid
        resolution = window.findChild(QLineEdit, "object.uresolution")
        resolution.selectAll()
        QTest.keyClicks(resolution, "4")
        QTest.keyClick(resolution, Qt.Key.Key_Return)
        assert target.uresolution == 4 and viewer._presenter.drawing.vertices.shape == (48, 6)
        assert viewer.editor.undo() and target.uresolution == 2
        assert viewer.editor.redo() and target.uresolution == 4
        for setting in ("show_fill", "show_boundary", "show_isocurves"):
            window.findChild(QCheckBox, f"object.{setting}").click()
        assert not target.show_fill and not target.show_boundary and target.show_isocurves
        pick(0.2, 0.3)
        assert viewer.selected_object_guid is None
        pick(0, 0.3)
        assert viewer.selected_object_guid == target.guid

        filename = tmp_path / "parametric-surface.compasscene"
        viewer.save_document(filename)
        viewer.open_document(filename)
        restored = viewer.scene.object(target.guid)
        assert isinstance(restored, SurfaceObject) and restored.surface == surface
        assert restored.surface.guid == surface.guid
        assert restored.uresolution == 4 and restored.isocurvecolor == Color.green()
        assert not restored.show_fill and not restored.show_boundary and restored.show_isocurves
        pick(0, 0.3)
        assert viewer.selected_object_guid == target.guid
    finally:
        window.close()


def test_native_periodic_surface_seam_follows_boundary_visibility_and_picking(application):
    """Exercise the boundary control and pick the seam in an exposed viewport."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    target = scene.add(CylindricalSurface(1), color=Color.red(), boundarycolor=Color.green(), boundarywidth=4)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.RIGHT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        framebuffer = viewport.grabFramebuffer()
        assert framebuffer.pixelColor(framebuffer.rect().center()).green() == 255

        viewer.select_object(target.guid)
        window.findChild(QCheckBox, "object.show_fill").click()
        viewer.select_object(None)
        viewer.set_render_mode(RenderMode.WIREFRAME)
        center = viewport.rect().center()
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=center)
        assert viewer.selected_object_guid == target.guid

        window.findChild(QCheckBox, "object.show_boundary").click()
        viewer.select_object(None)
        framebuffer = viewport.grabFramebuffer()
        assert framebuffer.pixelColor(framebuffer.rect().center()).green() < 255
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=center)
        assert viewer.selected_object_guid is None
    finally:
        window.close()


def test_native_shape_seam_settings_picking_and_reopen(application, tmp_path):
    """Edit a solid's settings and reopen the original analytic binding."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    cylinder = Cylinder(1, 2)
    target = scene.add(cylinder, color=Color.red(), edgecolor=Color.green(), edgewidth=4, uresolution=8)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.RIGHT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        framebuffer = viewport.grabFramebuffer()
        assert framebuffer.pixelColor(framebuffer.rect().center()).green() == 255
        center = viewport.rect().center()
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=center)
        assert viewer.selected_object_guid == target.guid

        resolution = window.findChild(QLineEdit, "object.uresolution")
        resolution.selectAll()
        QTest.keyClicks(resolution, "12")
        QTest.keyClick(resolution, Qt.Key.Key_Return)
        assert target.uresolution == 12 and len(viewer._presenter.drawing.vertices) == 144
        assert viewer.editor.undo() and target.uresolution == 8
        assert viewer.editor.redo() and target.uresolution == 12

        window.findChild(QCheckBox, "object.show_fill").click()
        viewer.set_render_mode(RenderMode.WIREFRAME)
        viewer.select_object(None)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=center)
        assert not target.show_fill and viewer.selected_object_guid == target.guid
        filename = tmp_path / "analytic-shape.compasscene"
        viewer.save_document(filename)
        viewer.open_document(filename)
        restored = viewer.scene.object(target.guid)
        assert isinstance(restored, ShapeObject) and isinstance(restored.shape, Cylinder)
        assert restored.shape.guid == cylinder.guid and restored.shape.__data__ == cylinder.__data__
        assert restored.uresolution == 12 and restored.edgecolor == Color.green() and not restored.show_fill
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=center)
        assert viewer.selected_object_guid == target.guid
    finally:
        window.close()


def test_native_box_vertex_visibility_occlusion_and_archive(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    box = Box(2, 2, 2)
    scene = Scene()
    old = scene.add_object(ShapeObject(item=box, show_edges=False, color=Color.red()))
    legacy = tmp_path / "legacy-box.compasscene"
    payload = loads(scene.to_jsonstring())
    payload["data"]["version"] = 8
    shape_state = payload["data"]["objects"][1]["data"]["extensions"]["compas.scene.ShapeObject"]
    for current, previous in (("edgecolor", "edge_color"), ("edgewidth", "edge_width"), ("uresolution", "u_resolution"), ("vresolution", "v_resolution")):
        shape_state[previous] = shape_state.pop(current)
    with ZipFile(legacy, "w") as archive:
        archive.writestr("scene.json", dumps(payload))
        archive.writestr("items.json", json_dumps([box]))
    viewer = Viewer(SceneDocument(Scene()), config=ViewerConfig(viewport=ViewportConfig(show_grid=False)))
    viewer.open_document(legacy)
    window = viewer.window
    viewport = viewer._viewport
    target = viewer.scene.object(old.guid)

    def project(point):
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())
        clip = matrix @ np.array([*point, 1])
        return clip[:3] / clip[3]

    def pixel(projected, width, height):
        x, y, _ = projected
        return QPoint(round((x + 1) * width / 2), round((1 - y) * height / 2))

    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert isinstance(target, BoxObject) and target.box.guid == box.guid
        assert target.show_fill and not target.show_edges and not target.show_vertices
        viewer.select_object(target.guid)
        toggle = window.findChild(QCheckBox, "object.show_vertices")
        assert toggle is not None and not toggle.isChecked()
        assert window.findChild(QLineEdit, "object.uresolution") is None
        toggle.click()
        assert target.show_vertices and viewer.editor.undo() and not target.show_vertices
        assert viewer.editor.redo() and target.show_vertices
        target.update_editable_attribute("vertexcolor", Color.green())
        viewer.refresh_scene()
        viewer.select_object(None)

        projected = sorted(map(project, box.points), key=lambda point: point[2])
        near, far = projected[0], projected[-1]
        image = viewport.grabFramebuffer()
        assert image.pixelColor(pixel(near, image.width(), image.height())).green() == 255
        assert image.pixelColor(pixel(far, image.width(), image.height())).green() < 255

        viewer.select_object(target.guid)
        window.findChild(QCheckBox, "object.show_fill").click()
        viewer.select_object(None)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel(near, viewport.width(), viewport.height()))
        assert viewer.selected_object_guid == target.guid
        path = tmp_path / "box-vertices.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(target.guid)
        assert isinstance(restored, BoxObject) and restored.box.guid == box.guid
        assert restored.show_vertices and restored.vertexcolor == Color.green() and not restored.show_fill
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel(project(box.points[0]), viewport.width(), viewport.height()))
        assert viewer.selected_object_guid == restored.guid
    finally:
        window.close()


def test_native_brep_shading_trim_picking_and_reopen(application, tmp_path, example_viewer_call):
    """Verify shading, topology controls, and persistence in the native viewport."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")
    document = example_viewer_call("breps").args[0]
    solid, trimmed = document.scene.objects
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False))
    viewer = Viewer(document, config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()

    def pick(x, y, z=0):
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([x, y, z, 1])
        cx, cy = clip[:2] / clip[3]
        pixel = QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)
        return viewer.selected_object_guid

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        drawing = viewer._presenter.drawing
        shaded = _pixels(viewport.grabFramebuffer()).astype(int)
        viewport.set_drawing(replace(drawing, normals=None))
        flat = _pixels(viewport.grabFramebuffer()).astype(int)
        assert np.count_nonzero(np.any(shaded != flat, axis=1)) > 500
        viewport.set_drawing(drawing)

        assert pick(-3, 0) == solid.guid
        assert pick(3, 0) is None
        assert pick(3, 1.95) is None
        assert pick(3, 1.2) == trimmed.guid
        assert not trimmed.show_edges and not trimmed.show_vertices
        window.findChild(QCheckBox, "object.show_edges").click()
        window.findChild(QCheckBox, "object.show_fill").click()
        assert pick(3, 1.2) is None
        assert pick(3, 1.75) == trimmed.guid
        assert pick(3, 0.65) == trimmed.guid

        window.findChild(QCheckBox, "object.show_edges").click()
        window.findChild(QCheckBox, "object.show_vertices").click()
        assert pick(3, 0.65) is None
        for point in trimmed.brep.points:
            assert pick(*point.transformed(trimmed.worldtransformation)) == trimmed.guid
        window.findChild(QCheckBox, "object.show_edges").click()

        path = tmp_path / "breps.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        reopened = viewer.scene.object(trimmed.guid)
        assert isinstance(reopened, BrepObject) and reopened.brep.guid == trimmed.brep.guid
        assert reopened.show_edges and reopened.show_vertices and not reopened.show_fill
        assert len(reopened.brep.faces[0].loops) == 2
        assert pick(3, 0) is None
        assert pick(3, 0.65) == trimmed.guid
    finally:
        window.close()


def test_native_graph_picking_navigation_and_reopen(application, tmp_path):
    """Pick a graph in the native viewport and reopen its original node data."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    graph = Graph(default_node_attributes={"enabled": True})
    graph.add_node("inlet", x=-0.8, label="Supply", capacity=18.5, tags=["water", "north"])
    graph.add_node("outlet", x=0.8, enabled=False)
    graph.add_edge("inlet", "outlet")
    scene = Scene()
    target = scene.add(graph, name="Distribution", nodesize=14, edgewidth=3)
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport
    window.show()

    def screen(x):
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([x, 0, 0, 1])
        cx, cy = clip[:2] / clip[3]
        return QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        QTest.mouseClick(viewport, Qt.MouseButton.RightButton, pos=screen(-0.8))
        assert window.findChild(QDialog, "graphNodeAttributes") is None
        assert viewer.selected_object_guid is None

        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=screen(-0.8))
        assert viewer.selected_object_guid == target.guid
        viewer.set_view(View.PERSPECTIVE)
        start = screen(-0.8)
        yaw = viewport._camera.yaw
        QTest.mousePress(viewport, Qt.MouseButton.RightButton, pos=start)
        QTest.mouseMove(viewport, start + QPoint(35, 15))
        QTest.mouseRelease(viewport, Qt.MouseButton.RightButton, pos=start + QPoint(35, 15))
        assert viewport._camera.yaw != yaw

        path = tmp_path / "graph.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        viewer.set_view(View.TOP)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=screen(0.8))
        assert viewer.selected_object_guid == target.guid
        restored = viewer.scene.object(target.guid).item
        assert isinstance(restored, Graph) and restored.guid == graph.guid
        assert dict(restored.node_attributes("inlet")) == dict(graph.node_attributes("inlet"))
        assert restored.node_attribute("outlet", "enabled") is False
        assert not viewer.has_unsaved_changes
    finally:
        window.close()


def test_native_volmesh_shared_face_blends_once_and_reopens(application, tmp_path):
    """Verify shared-face blending and independent vertex picking across reopen."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    grid = VolMesh.from_meshgrid(2, 1, 1, 2, 1, 1)
    shared = next(face for face in grid.faces() if grid.halfface_opposite_halfface(face) is not None)
    opposite = grid.halfface_opposite_halfface(shared)
    vertex = grid.halfface_vertices(shared)[0]
    scene = Scene()
    target = scene.add(
        grid,
        name="Shared interface",
        show_cells=False,
        show_faces=True,
        facekeys=[shared, opposite],
        show_edges=False,
        facecolor=Color.red(),
        vertexkeys=[vertex],
        vertexcolor=Color.green(),
        vertexsize=14,
    )
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.RIGHT, initial_render_mode=RenderMode.GHOSTED, show_grid=False, background=(0, 0, 0)))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()

    def sample(position, expected):
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())
        clip = matrix @ np.array([*position, 1])
        x, y = clip[:2] / clip[3]
        framebuffer = viewport.grabFramebuffer()
        pixel = QPoint(round((x + 1) * framebuffer.width() / 2), round((1 - y) * framebuffer.height() / 2))
        color = framebuffer.pixelColor(pixel)
        np.testing.assert_allclose(color.getRgb()[:3], expected, atol=1)
        return QPoint(round((x + 1) * viewport.width() / 2), round((1 - y) * viewport.height() / 2))

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=sample((1, 0.28, 0.64), (128, 0, 0)))
        assert viewer.selected_object_guid == target.guid
        show_vertices = window.findChild(QCheckBox, "object.show_vertices")
        assert not show_vertices.isChecked()
        assert window.findChild(QCheckBox, "object.show_edges") is not None
        assert window.findChild(QCheckBox, "object.show_cells") is not None
        show_vertices.click()
        assert target.show_vertices and viewer.editor.undo() and not target.show_vertices
        assert viewer.editor.redo() and target.show_vertices

        path = tmp_path / "shared-interface.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(target.guid)
        assert isinstance(restored, VolMeshObject) and restored.volmesh.guid == grid.guid
        assert restored.show_faces and restored.facekeys == [shared, opposite] and not restored.show_cells
        assert restored.show_vertices and restored.vertexkeys == [vertex]
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=sample((1, 0.28, 0.64), (128, 0, 0)))
        assert viewer.selected_object_guid == target.guid
        window.findChild(QCheckBox, "object.show_faces").click()
        viewer.select_object(None)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=sample(grid.vertex_coordinates(vertex), (0, 128, 0)))
        assert not restored.show_faces
        assert viewer.selected_object_guid == target.guid
    finally:
        window.close()


def test_native_polygon_and_polyline_settings_picking_and_reopen(application, tmp_path):
    """Exercise the typed occurrences through the stock Viewer UI and archive."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    polygon = Polygon([[-1.1, -0.7, 0], [-0.1, -0.7, 0], [-0.1, 0.05, 0], [-0.5, 0.05, 0], [-0.5, 0.7, 0], [-1.1, 0.7, 0]])
    path = Polyline([[0.4, -0.6, 0], [1.0, 0, 0], [1.7, 0.55, 0]])
    region = scene.add(polygon, name="Region", color=Color.red(), boundarycolor=Color.blue(), boundarywidth=2)
    route = scene.add(path, name="Route", color=Color.green(), linewidth=3)
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    window.activateWindow()

    def pick(x, y):
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([x, y, 0, 1])
        cx, cy = clip[:2] / clip[3]
        pixel = QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        pick(-0.9, 0.35)
        assert viewer.selected_object_guid == region.guid
        fill = window.findChild(QCheckBox, "object.show_fill")
        assert fill.isChecked()
        assert window.findChild(QToolButton, "object.boundarycolor") is not None
        assert window.findChild(QLineEdit, "object.boundarywidth").text() == "2.0"
        fill.click()
        assert not region.show_fill and region.show_boundary
        pick(-0.9, 0.35)
        assert viewer.selected_object_guid is None
        assert viewer.editor.undo()
        pick(-0.9, 0.35)
        assert viewer.selected_object_guid == region.guid
        window.findChild(QCheckBox, "object.show_boundary").click()
        assert region.show_fill and not region.show_boundary

        viewer.set_render_mode(RenderMode.WIREFRAME)
        pick(-0.9, 0.35)
        assert viewer.selected_object_guid is None
        pick(-1.1, 0.35)
        assert viewer.selected_object_guid == region.guid
        pick(0.7, -0.3)
        assert viewer.selected_object_guid == route.guid
        assert window.findChild(QCheckBox, "object.show_fill") is None
        width = window.findChild(QLineEdit, "object.linewidth")
        width.selectAll()
        QTest.keyClicks(width, "5")
        QTest.keyClick(width, Qt.Key.Key_Return)
        assert route.linewidth == 5 and route.polyline is path

        filename = tmp_path / "polygon-and-polyline.compasscene"
        viewer.save_document(filename)
        viewer.open_document(filename)
        loaded_region = viewer.scene.object(region.guid)
        loaded_route = viewer.scene.object(route.guid)
        assert isinstance(loaded_region, PolygonObject) and isinstance(loaded_route, PolylineObject)
        assert loaded_region.polygon.guid == polygon.guid and loaded_region.polygon == polygon
        assert loaded_route.polyline.guid == path.guid and loaded_route.polyline == path
        assert loaded_region.show_fill and not loaded_region.show_boundary and loaded_region.boundarycolor == Color.blue()
        assert loaded_route.linewidth == 5
        pick(0.7, -0.3)
        assert viewer.selected_object_guid == route.guid
    finally:
        window.close()


def test_native_polygonal_surface_settings_picking_and_reopen(application, tmp_path):
    """Exercise generated component controls and retain source polygons in a document."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    surface = PolygonalSurface(
        [[-1, -1, 0], [0, -1, 0], [1, -1, 0], [-1, 1, 0], [0, 1, 0], [1, 1, 0]],
        [[0, 1, 4, 3], [1, 2, 5, 4]],
    )
    target = scene.add(surface, facekeys=[0], facecolor=Color.red(), edgecolor=Color.blue())
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    viewport = viewer._viewport
    window = viewer.window
    window.show()
    window.activateWindow()

    def pick(x, y):
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([x, y, 0, 1])
        cx, cy = clip[:2] / clip[3]
        pixel = QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        viewer.set_render_mode(RenderMode.FLAT)
        image = viewport.grabFramebuffer()
        assert np.count_nonzero(np.all(_pixels(image)[:, :3] == [255, 0, 0], axis=1)) > 30
        pick(-0.5, 0)
        assert viewer.selected_object_guid == target.guid
        for channel in ("vertices", "edges", "faces"):
            assert window.findChild(QCheckBox, f"object.show_{channel}") is not None
        for component in ("vertex", "edge", "face"):
            assert window.findChild(QLineEdit, f"object.{component}keys") is not None
            assert window.findChild(QToolButton, f"object.{component}color") is not None

        window.findChild(QCheckBox, "object.show_faces").click()
        assert not target.show_faces and target.facekeys == [0]
        assert viewer.editor.undo() and target.show_faces
        assert viewer.editor.redo() and not target.show_faces
        assert viewer.editor.undo() and target.show_faces
        vertex_keys = window.findChild(QLineEdit, "object.vertexkeys")
        assert vertex_keys.text() == "All"
        vertex_keys.selectAll()
        QTest.keyClicks(vertex_keys, "[0, 3]")
        QTest.keyClick(vertex_keys, Qt.Key.Key_Return)
        window.findChild(QCheckBox, "object.show_vertices").click()
        assert target.show_vertices and target.vertexkeys == [0, 3]

        viewer.set_render_mode(RenderMode.WIREFRAME)
        pick(-0.5, 0)
        assert viewer.selected_object_guid is None
        pick(0, 0)
        assert viewer.selected_object_guid == target.guid

        filename = tmp_path / "polygonal-surface.compasscene"
        viewer.save_document(filename)
        viewer.open_document(filename)
        loaded = viewer.scene.object(target.guid)
        assert isinstance(loaded, PolygonalSurfaceObject)
        assert loaded.surface.guid == surface.guid
        assert loaded.surface.vertices == surface.vertices and loaded.surface.faces == surface.faces
        assert loaded.show_faces and loaded.show_vertices and not loaded.show_edges and loaded.facekeys == [0]
        assert loaded.vertexkeys == [0, 3]
        pick(0, 0)
        assert viewer.selected_object_guid == target.guid
    finally:
        window.close()


def test_native_shift_click_and_directional_selection_windows(application):
    """Exercise the gesture, dashed overlay, and shared selection in a native window."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene(context="ViewerPrototype")
    first = scene.add(Point(0, 0, 0), name="First")
    second = scene.add(Point(0.5, 0.3, 0), name="Second")
    outside = scene.add(Point(-1.7, 0.6, 0), name="Outside")
    crossing = scene.add(Line([-2, -0.25, 0], [2, -0.25, 0]), name="Crossing")
    scene.add(Point(-0.5, 0.3, 0), name="Hidden", show=False)
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(appearance="light", viewport=ViewportConfig(initial_view=View.TOP)))
    window = viewer.window
    viewport = viewer._viewport
    overlay = viewport.findChild(QWidget, "viewport.selectionWindow")
    window.show()
    window.activateWindow()

    def screen(x, y):
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([x, y, 0, 1])
        cx, cy = clip[:2] / clip[3]
        return QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=screen(0, 0))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=screen(0.5, 0.3))
        assert viewer.selected_object_guids == (first.guid, second.guid)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=screen(0.5, 0.3))
        assert viewer.selected_object_guids == (first.guid,)

        a, b = screen(-0.85, 0.8), screen(0.85, -0.8)
        top_left = QPoint(min(a.x(), b.x()), min(a.y(), b.y()))
        bottom_right = QPoint(max(a.x(), b.x()), max(a.y(), b.y()))
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=top_left)
        QTest.mouseMove(viewport, bottom_right)
        assert overlay.isVisible()
        assert viewer.selected_object_guids == (first.guid,)
        outline = overlay.grab(QRect(top_left.x() + 8, top_left.y() - 2, bottom_right.x() - top_left.x() - 16, 5)).toImage()
        pixels = _pixels(outline).reshape(outline.height(), outline.width(), 4)
        dashes = np.all(pixels == QColor(LIGHT_THEME.accent).getRgb(), axis=2).any(axis=0)
        assert dashes.any() and not dashes.all()
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=bottom_right)
        assert set(viewer.selected_object_guids) == {first.guid, second.guid}
        assert overlay.isHidden()

        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=screen(-1.7, 0.6))
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=bottom_right)
        QTest.mouseMove(viewport, top_left)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=top_left)
        assert viewer.selected_object_guids[0] == outside.guid
        assert set(viewer.selected_object_guids) == {first.guid, second.guid, outside.guid, crossing.guid}
        tree = window.findChild(QTreeWidget, "viewerSceneTree")
        assert {item.text(0) for item in tree.selectedItems()} == {"First", "Second", "Outside", "Crossing"}

        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=top_left)
        QTest.mouseMove(viewport, bottom_right)
        QTest.keyClick(viewport, Qt.Key.Key_Escape)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=bottom_right)
        assert overlay.isHidden()
        assert len(viewer.selected_object_guids) == 4
        assert not viewer.editor.is_modified
    finally:
        window.close()


@pytest.mark.parametrize(("conic", "object_type"), [(Circle(1.0), CircleObject), (Ellipse(1.0, 0.55), EllipseObject)])
def test_native_closed_conic_channels_edit_pick_and_reopen_in_mixed_scene(application, tmp_path, monkeypatch, conic, object_type):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    mesh = scene.add(Box(1).to_tessellation().to_mesh(), transformation=Translation.from_vector([-2.5, 0, 0]))
    point = scene.add(Point(2.5, 0, 0), color=Color.blue())
    target = scene.add(conic, color=Color.red(), centersize=12)
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)

    def color_pixels(rgb):
        image = viewport.grabFramebuffer()
        pixels = _pixels(image).reshape(image.height(), image.width(), 4)
        return np.argwhere(np.all(pixels[:, :, :3] == rgb, axis=2))

    def pick_color(rgb, *, outline=False):
        pixels = color_pixels(rgb)
        assert len(pixels) > 30
        if outline:
            y, x = pixels.mean(axis=0)
            right = pixels[pixels[:, 1] > x]
            pixels = right[[np.abs(right[:, 0] - y).argmin()]]
        y, x = (pixels.mean(axis=0) + 0.5) / viewport.devicePixelRatioF()
        offset = 3 if outline else 0
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(x) + offset, round(y)))
        assert viewer.selected_object_guid == target.guid

    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        pick_color(channel_color(target, "linecolor").rgb255, outline=True)
        assert not len(color_pixels([0, 255, 0]))

        center_color = window.findChild(QToolButton, "object.centercolor")
        window.findChild(QScrollArea).ensureWidgetVisible(center_color)
        monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#00ff00"))
        QTest.mouseClick(center_color, Qt.MouseButton.LeftButton)
        center = window.findChild(QCheckBox, "object.show_center")
        stroke = window.findChild(QCheckBox, "object.show_lines")
        for control in (center, stroke):
            window.findChild(QScrollArea).ensureWidgetVisible(control)
            option = QStyleOptionButton()
            option.initFrom(control)
            indicator = control.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, control)
            QTest.mouseClick(control, Qt.MouseButton.LeftButton, pos=indicator.center())
        assert target.show_center and not target.show_lines
        assert viewer.editor.undo() and target.show_lines and target.show_center
        assert viewer.editor.redo() and not target.show_lines and target.show_center
        viewer.select_object(None)
        assert not len(color_pixels(channel_color(target, "linecolor").rgb255))
        pick_color([0, 255, 0])

        path = tmp_path / "conic.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(target.guid)
        assert isinstance(restored, object_type) and restored.item == conic
        assert restored.item.guid == conic.guid and restored.linewidth == 1
        assert restored.show_center and not restored.show_lines and restored.centersize == 12
        assert restored.centercolor == Color.green() and restored.color == Color.red()
        assert viewer._presenter.drawing.object_guids == {mesh.guid, point.guid, target.guid}
        pick_color([0, 255, 0])
    finally:
        window.close()


@pytest.mark.parametrize(("conic", "object_type"), [(Parabola(0.5), ParabolaObject), (Hyperbola(0.5, 0.35, branch=-1), HyperbolaObject)])
def test_native_unbounded_conic_span_controls_picking_and_archive(application, tmp_path, conic, object_type):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    target = scene.add(conic, color=Color.red(), linewidth=3)
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport
    window.show()

    def pick(parameter):
        point = conic.point_at(parameter)
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([*point, 1])
        cx, cy = clip[:2] / clip[3]
        pixel = QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)
        assert viewer.selected_object_guid == target.guid

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert np.any(np.all(_pixels(viewport.grabFramebuffer())[:, :3] == channel_color(target, "linecolor").rgb255, axis=1))
        pick(0)
        start = window.findChild(QLineEdit, "object.startparameter")
        end = window.findChild(QLineEdit, "object.endparameter")
        assert float(start.text()) == -1 and float(end.text()) == 1
        start.selectAll()
        QTest.keyClicks(start, "-1.5")
        QTest.keyClick(start, Qt.Key.Key_Return)
        assert target.display_domain == (-1.5, 1.0)
        assert viewer.editor.undo() and target.display_domain == (-1.0, 1.0)
        assert viewer.editor.redo() and target.display_domain == (-1.5, 1.0)

        window.findChild(QCheckBox, "object.show_endpoints").click()
        assert target.show_endpoints
        viewer.fit_scene()
        pick(-1.5)

        path = tmp_path / "unbounded-conic.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(target.guid)
        assert isinstance(restored, object_type) and restored.item == conic
        assert restored.item.guid == conic.guid and restored.display_domain == (-1.5, 1.0)
        assert restored.show_endpoints and restored.linewidth == 3
        pick(-1.5)
    finally:
        window.close()


def test_native_reference_geometry_picking_editing_and_archive(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    frame = scene.add(Frame([-2.5, 0, 0]), axislength=0.8, axiswidth=3)
    plane = scene.add(Plane.worldXY(), basesize=1.2, color=Color.blue())
    vector = scene.add(Vector(1, 0, 0), anchor=Point(1.5, 0, 0), color=Color.red(), linewidth=3)
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport
    window.show()

    def pick(position, target):
        clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([*position, 1])
        cx, cy = clip[:2] / clip[3]
        pixel = QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)
        assert viewer.selected_object_guid == target.guid

    def edit(name, value):
        control = window.findChild(QLineEdit, f"object.{name}")
        assert control is not None
        control.selectAll()
        QTest.keyClicks(control, value)
        QTest.keyClick(control, Qt.Key.Key_Return)

    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        pick([-2.1, 0, 0], frame)
        assert window.findChild(QCheckBox, "object.show_surfaces") is None
        assert window.findChild(QCheckBox, "object.show_lines") is None
        window.findChild(QCheckBox, "object.show_origin").click()
        assert frame.show_origin
        edit("axislength", "1.0")
        assert frame.axislength == 1.0
        pick([0, 0, 0], plane)
        for name in ("show_lines", "show_surfaces", "show_points"):
            assert window.findChild(QCheckBox, f"object.{name}") is None
        assert len([batch for batch in viewer._presenter.drawing.components if batch.guid == plane.guid]) == 2
        assert window.findChild(QCheckBox, "object.show_base").isChecked()
        assert not window.findChild(QCheckBox, "object.show_normal").isChecked()
        edit("basesize", "1.4")
        assert plane.basesize == 1.4
        window.findChild(QCheckBox, "object.show_normal").click()
        window.findChild(QCheckBox, "object.show_base").click()
        assert not plane.show_base and plane.show_normal
        (normal,) = [batch for batch in viewer._presenter.drawing.components if batch.guid == plane.guid]
        assert normal.arrowhead and plane.guid not in viewer._presenter.drawing.ranges
        pick([2, 0, 0], vector)
        assert window.findChild(QCheckBox, "object.show_surfaces") is None
        assert window.findChild(QCheckBox, "object.show_lines") is None
        window.findChild(QCheckBox, "object.show_anchor").click()
        assert vector.show_anchor
        edit("anchor", "[1.5, 0.3]")
        assert vector.anchor == Point(1.5, 0, 0)
        edit("anchor", "[1.5, 0.3, 0]")
        assert vector.anchor == Point(1.5, 0.3, 0)
        assert viewer.editor.undo() and vector.anchor == Point(1.5, 0, 0)
        assert viewer.editor.redo() and vector.anchor == Point(1.5, 0.3, 0)
        pick([2, 0.3, 0], vector)

        path = tmp_path / "references.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored_frame = viewer.scene.object(frame.guid)
        restored_plane = viewer.scene.object(plane.guid)
        restored_vector = viewer.scene.object(vector.guid)
        assert isinstance(restored_frame, FrameObject) and restored_frame.axislength == 1.0 and restored_frame.show_origin
        assert isinstance(restored_plane, PlaneObject) and restored_plane.basesize == 1.4 and not restored_plane.show_base and restored_plane.show_normal
        assert isinstance(restored_vector, VectorObject) and restored_vector.anchor == Point(1.5, 0.3, 0) and restored_vector.show_anchor
        for original, restored in ((frame, restored_frame), (plane, restored_plane), (vector, restored_vector)):
            assert original.item_guid == restored.item_guid and original.item == restored.item
        pick([2, 0.3, 0], restored_vector)
    finally:
        window.close()


def test_native_arrowhead_overlay_is_drawn_and_pickable_over_foreground_geometry(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    vector = scene.add(Vector(1, 0, 0), anchor=Point(-0.8, 0, 0), linewidth=3, color=Color.red())
    scene.add(Plane([0.2, 0, 0.4], [0, 0, 1]), basesize=0.5, color=Color.blue())
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        image = viewport.grabFramebuffer()
        size = viewport.width(), viewport.height()
        (head,) = viewport._drawing.arrowheads(viewport._camera.matrix(*size), size)
        x, y = head.polygon.mean(axis=0)
        ratio = viewport.devicePixelRatioF()
        assert image.pixelColor(round(x * ratio), round(y * ratio)).getRgb()[:3] == (255, 0, 0)
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)))
        assert viewer.selected_object_guid == vector.guid
        viewer.select_object(None)

        viewer.set_view(View.RIGHT)
        image = viewport.grabFramebuffer()
        (head,) = viewport._drawing.arrowheads(viewport._camera.matrix(*size), size)
        assert len(head.polygon) == 4
        x, y = head.polygon.mean(axis=0)
        assert image.pixelColor(round(x * ratio), round(y * ratio)).getRgb()[:3] == (255, 0, 0)
    finally:
        window.close()


@pytest.mark.parametrize(("mode", "marker_rgb"), [(RenderMode.FLAT, (255, 0, 0)), (RenderMode.GHOSTED, (128, 0, 64))])
def test_native_vertex_marker_covers_its_own_sloping_face(application, mode, marker_rgb):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    vertex = [-0.5, -0.5, -0.25]
    mesh = Mesh.from_vertices_and_faces([vertex, [0.5, -0.5, 0.25], [0.5, 0.5, 0.25], [-0.5, 0.5, -0.25]], [[0, 1, 2, 3]])
    scene = Scene()
    scene.add(mesh, show_vertices=True, vertexkeys=[0], vertexsize=22, vertexcolor=Color.red(), facecolor=Color.blue())
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=mode, background=(0, 0, 0), show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    viewport = viewer._viewport
    viewer.window.show()
    try:
        assert QTest.qWaitForWindowExposed(viewer.window, 4000)

        def marker_pixel():
            image = viewport.grabFramebuffer()
            matrix = viewport._camera.matrix(viewport.width(), viewport.height())
            clip = matrix @ np.array([*vertex, 1])
            x, y = clip[:2] / clip[3]
            ratio = viewport.devicePixelRatioF()
            px = round((x + 1) * image.width() / 2 + 5 * ratio)
            py = round((1 - y) * image.height() / 2 - 5 * ratio)
            return image.pixelColor(px, py).getRgb()[:3]

        np.testing.assert_allclose(marker_pixel(), marker_rgb, atol=2)
        scene.add(Plane([-0.5, -0.5, 0.5], [0, 0, 1]), basesize=0.4, color=Color.green())
        viewer.refresh_scene()
        assert marker_pixel()[0] == 0 and marker_pixel()[1] > 0
    finally:
        viewer.window.close()


@pytest.mark.parametrize(
    ("mode", "explicit_edges"),
    [(RenderMode.FLAT, False), (RenderMode.GHOSTED, False), (RenderMode.WIREFRAME, False), (RenderMode.WIREFRAME, True)],
)
def test_native_mesh_vertex_respects_foreground_primitives_in_same_mesh(application, mode, explicit_edges):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    vertex = [-0.5, -0.5, -0.25]
    mesh = Mesh.from_vertices_and_faces(
        [vertex, [0.5, -0.5, 0.25], [0.5, 0.5, 0.25], [-0.5, 0.5, -0.25], [-0.8, -0.5, 0.5], [0.8, -0.5, 0.5], [0.8, -0.8, 0.5], [-0.8, -0.8, 0.5]],
        [[0, 1, 2, 3], [4, 5, 6, 7]],
    )
    scene = Scene()
    target = scene.add(
        mesh,
        show_faces=not explicit_edges,
        facekeys=[0],
        facecolor=Color.blue(),
        show_edges=explicit_edges,
        edgekeys=[(0, 1)],
        edgecolor=Color.blue(),
        edgewidth=10,
        show_vertices=True,
        vertexkeys=[0],
        vertexsize=22,
        vertexcolor=Color.red(),
    )
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=mode, background=(0, 0, 0), show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    viewport = viewer._viewport
    viewer.window.show()
    try:
        assert QTest.qWaitForWindowExposed(viewer.window, 4000)

        def marker_pixel():
            image = viewport.grabFramebuffer()
            clip = viewport._camera.matrix(viewport.width(), viewport.height()) @ np.array([*vertex, 1])
            x, y = clip[:2] / clip[3]
            ratio = viewport.devicePixelRatioF()
            px = round((x + 1) * image.width() / 2 + 5 * ratio)
            py = round((1 - y) * image.height() / 2 + ratio)
            return image.pixelColor(px, py).getRgb()[:3]

        assert marker_pixel()[0] >= 127
        if explicit_edges:
            target.edgekeys = [(0, 1), (4, 5)]
        else:
            target.facekeys = [0, 1]
        viewer.refresh_scene()
        red, green, blue = marker_pixel()
        assert red == green == 0 and blue >= 127
    finally:
        viewer.window.close()


def test_native_planar_region_polyhedron_and_pointcloud_pick_and_reopen(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    region = PlanarRegion(
        [[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]],
        holes=[[[-0.35, -0.35, 0], [-0.35, 0.35, 0], [0.35, 0.35, 0], [0.35, -0.35, 0]]],
    )
    region_object = scene.add(region, transformation=Translation.from_vector([-4, 0, 0]), boundarywidth=3)
    solid = Polyhedron.from_platonicsolid(6)
    solid_object = scene.add(solid, show_edges=True, show_vertices=True, vertexsize=7)
    cloud = Pointcloud([[0, 0, 0], [0.3, 0.45, 0], [0.4, -0.3, 0]])
    cloud_object = scene.add(cloud, transformation=Translation.from_vector([3, 0, 0]), pointsize=12)
    copy_object = scene.add(cloud, transformation=Translation.from_vector([4.8, 0, 0]))
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport

    def pick(x, y):
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())
        clip = matrix @ np.array([x, y, 0, 1])
        cx, cy = clip[:2] / clip[3]
        pixel = QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel)
        return viewer.selected_object_guid

    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        tree = window.findChild(QTreeWidget, "viewerSceneTree")
        assert all(not tree.topLevelItem(row).icon(0).isNull() for row in range(4))
        assert pick(-4, 0) is None
        assert pick(-4.35, 0) == region_object.guid
        assert pick(-4.7, 0) == region_object.guid
        assert pick(0, 0) == solid_object.guid
        assert pick(4.8, 0) == copy_object.guid
        assert pick(3, 0) == cloud_object.guid

        show_points = window.findChild(QCheckBox, "object.show_points")
        assert show_points.isChecked()
        show_points.click()
        assert not cloud_object.show_points
        assert pick(3, 0) is None
        assert viewer.editor.undo()
        assert pick(3, 0) == cloud_object.guid

        path = tmp_path / "three-types.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored_region = viewer.scene.object(region_object.guid)
        restored_solid = viewer.scene.object(solid_object.guid)
        restored_cloud = viewer.scene.object(cloud_object.guid)
        restored_copy = viewer.scene.object(copy_object.guid)
        assert isinstance(restored_region, PlanarRegionObject) and restored_region.region == region and restored_region.boundarywidth == 3
        assert isinstance(restored_solid, PolyhedronObject) and restored_solid.show_vertices
        assert restored_solid.polyhedron.guid == solid.guid
        assert restored_solid.polyhedron.to_vertices_and_faces() == solid.to_vertices_and_faces()
        assert isinstance(restored_cloud, PointcloudObject) and restored_cloud.pointsize == 12 and restored_cloud.pointcloud == cloud
        assert restored_copy.item is restored_cloud.pointcloud
        assert pick(-4, 0) is None
        assert pick(3, 0) == restored_cloud.guid
    finally:
        window.close()


def test_native_mesh_subset_draws_and_picks_edges_and_vertices(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    mesh = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [[0, 1, 2, 3]])
    scene = Scene(context="ViewerPrototype")
    target = scene.add(
        mesh,
        show_faces=False,
        show_edges=True,
        edgekeys=[(0, 1)],
        show_vertices=True,
        vertexkeys=[2],
        vertexcolor=Color.red(),
        edgecolor=Color.green(),
        vertexsize=11,
        edgewidth=8,
    )
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        image = viewport.grabFramebuffer()
        pixels = _pixels(image).reshape(image.height(), image.width(), 4)
        for color in ([255, 0, 0], [0, 255, 0]):
            matches = np.argwhere(np.all(pixels[:, :, :3] == color, axis=2))
            assert len(matches) > 40
            y, x = matches.mean(axis=0) / viewport.devicePixelRatioF()
            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)))
            assert viewer.selected_object_guid == target.guid
            viewer.select_object(None)
    finally:
        window.close()


def test_native_scene_sidebar_width_split_and_scroll(application, masonry_document):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop.")

    viewer = Viewer(masonry_document, config=ViewerConfig(window=WindowConfig(height=480)))
    window = viewer.window
    dock = window.findChild(QDockWidget, "viewer.scene")
    tree = dock.findChild(QTreeWidget, "viewerSceneTree")
    splitter = tree.parentWidget()
    assert isinstance(splitter, QSplitter)
    settings = splitter.widget(1)
    assert isinstance(settings, QScrollArea)
    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        QTest.qWait(50)
        width = dock.width()
        initial = splitter.sizes()
        assert abs(3 * initial[1] - sum(initial)) <= 3

        tree.setCurrentItem(tree.topLevelItem(0))
        QTest.qWait(50)
        assert dock.width() == width
        assert splitter.sizes() == initial
        scroll = settings.verticalScrollBar()
        assert scroll.maximum() > 0
        scroll.setValue(scroll.maximum())
        assert scroll.value() > 0

        handle = splitter.handle(1)
        center = handle.rect().center()
        end = center + QPoint(0, 50)
        QTest.mousePress(handle, Qt.MouseButton.LeftButton, pos=center)
        QTest.mouseMove(handle, end)
        QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=end)
        adjusted = splitter.sizes()
        assert adjusted[1] < initial[1] - 10

        tree.setCurrentItem(tree.topLevelItem(1))
        QTest.qWait(50)
        assert dock.width() == width
        assert splitter.sizes() == adjusted

        viewport = window.centralWidget()
        window_width = window.width()
        target = window.windowHandle()
        for delta in (-60, 60):
            divider_width = dock.geometry().left() - viewport.geometry().right() - 1
            assert divider_width >= 6
            center = QPoint(dock.geometry().left() - divider_width // 2, viewport.geometry().center().y())
            end = center + QPoint(delta, 0)
            previous_width = dock.width()
            QTest.mouseMove(target, center)
            QTest.mousePress(target, Qt.MouseButton.LeftButton, pos=center)
            QTest.mouseMove(target, end)
            QTest.mouseRelease(target, Qt.MouseButton.LeftButton, pos=end)
            assert abs(dock.width() - (previous_width - delta)) <= 2
            assert window.width() == window_width
    finally:
        window.close()


def test_automatic_mesh_color_edits_preserve_overrides_and_round_trip(tmp_path, monkeypatch):
    scene = Scene()
    mesh = Box(1).to_polygonal_surface().to_mesh()
    target = scene.add(mesh, color=Color.black())
    if not hasattr(target, "automatic_color"):
        pytest.skip("This check needs Core scene color inheritance.")
    edge = next(mesh.edges())
    target.edgecolor[edge] = Color.green()
    viewer = Viewer(SceneDocument(scene))
    try:
        viewer.select_object(target.guid)
        window = viewer.window
        edge_swatch = window.findChild(QToolButton, "object.edgecolor")
        auto = window.findChild(QToolButton, "object.edgecolor.auto")
        assert not auto.isEnabled()
        assert target.show_faces and target.show_edges and target.show_vertices
        assert float(window.findChild(QLineEdit, "object.vertexsize").text()) == 5
        assert float(window.findChild(QLineEdit, "object.edgewidth").text()) == 2

        # Choosing the currently displayed color must still make it an override.
        monkeypatch.setattr(QColorDialog, "getColor", lambda initial, *_: initial)
        edge_swatch.click()
        explicit = target.edgecolor.default_override
        assert explicit is not None and auto.isEnabled()
        assert viewer.editor.undo() and target.edgecolor.default_override is None
        assert viewer.editor.redo() and target.edgecolor.default_override == explicit

        monkeypatch.setattr(QColorDialog, "getColor", lambda *_: QColor("#0000ff"))
        window.findChild(QToolButton, "object.color").click()
        assert target.edgecolor.default == explicit
        assert target.facecolor.default == Color.blue()
        assert target.vertexcolor.default == Color(0.5, 0.5, 1)
        auto.click()
        assert target.edgecolor.default == Color(0.25, 0.25, 1)
        assert target.edgecolor[edge] == Color.green()
        assert viewer.editor.undo() and target.edgecolor.default == explicit
        assert viewer.editor.redo() and target.edgecolor.default_override is None

        path = tmp_path / "automatic-colors.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(target.guid)
        assert restored.edgecolor.default_override is None
        assert restored.edgecolor.default == Color(0.25, 0.25, 1)
        assert restored.edgecolor[edge] == Color.green()
    finally:
        viewer.window.close()


def test_annotations_panel_resolves_anchors_and_reopens_document(tmp_path):
    scene = Scene()
    point = scene.add(Point(3, 0, 0))
    fixed = scene.add_annotation(DistanceDimension(PointAnchor((0, 0, 0)), PointAnchor((3, 0, 0))), name="Fixed")
    associative = scene.add_annotation(DistanceDimension(PointAnchor((0, 0, 0)), ComponentAnchor(point.guid, "point"), unit="m"), name="Associative")
    viewer = Viewer(SceneDocument(scene))
    panel = viewer.window.findChild(QTreeWidget, "viewerAnnotationTree")
    try:
        assert panel.topLevelItemCount() == 2
        assert [panel.topLevelItem(i).text(1) for i in range(2)] == ["3.00", "3.00 m"]
        viewer.select_object(point.guid)
        panel.topLevelItem(1).setSelected(True)
        assert viewer.selected_annotation_guids == (associative.guid,)
        assert viewer.selected_object_guids == (point.guid,)
        assert viewer._viewport._annotation_overlay._selected == {associative.guid}
        assert not viewer.editor.is_modified
        viewer.select_annotations((fixed.guid, associative.guid, fixed.guid))
        assert viewer.selected_annotation_guids == (fixed.guid, associative.guid)
        assert len(panel.selectedItems()) == 2
        viewer.editor.execute(SetObjectAttribute("transformation", {point.guid: Translation.from_vector([1, 0, 0])}))
        assert [panel.topLevelItem(i).text(1) for i in range(2)] == ["3.00", "4.00 m"]
        viewer.editor.undo()
        assert [panel.topLevelItem(i).text(1) for i in range(2)] == ["3.00", "3.00 m"]

        row = panel.topLevelItem(1)
        drawing = viewer._viewport._drawing
        assert row.data(0, Qt.ItemDataRole.CheckStateRole) is None
        row.setText(0, "Span")
        viewer.select_annotations((associative.guid,))
        _menu_action(viewer, "Annotations", "Hide Selected").trigger()
        assert (associative.name, associative.show) == ("Span", False)
        assert viewer._viewport._drawing is drawing
        viewer.editor.undo()
        assert associative.show
        viewer.editor.redo()

        label = SceneAnnotation(TextAnnotation("Pier", (1, 0, 0)), name="Pier label")
        viewer.add_annotation(label)
        viewer.editor.undo()
        assert label.item_guid not in viewer.editor.document.item_store
        viewer.editor.redo()
        assert viewer.editor.document.item_store[label.item_guid] is label.item

        path = tmp_path / "annotations.compasscene"
        viewer.save_document(path)
        viewer.new_document()
        assert viewer.selected_annotation_guids == ()
        assert panel.topLevelItemCount() == 0
        assert viewer._viewport._annotation_overlay.isHidden()
        viewer.open_document(path)
        assert tuple(entry.guid for entry in viewer.scene.annotations) == (fixed.guid, associative.guid, label.guid)
        assert [panel.topLevelItem(i).text(0) for i in range(3)] == ["Fixed", "Span", "Pier label"]
        assert not viewer.scene.annotation(associative.guid).show
        assert panel.topLevelItem(2).text(1) == "Pier"
    finally:
        viewer.window.close()


def test_annotation_settings_edit_undo_and_reopen(tmp_path, monkeypatch):
    scene = Scene()
    label = scene.add_annotation(TextAnnotation("Pier", (1, 0, 0)), name="Label")
    arrow = scene.add_annotation(ArrowAnnotation((0, 0, 0), (2, 0, 0)))
    dimension = scene.add_annotation(DistanceDimension(PointAnchor((0, 0, 0)), PointAnchor((3, 0, 0))))
    viewer = Viewer(SceneDocument(scene))
    panel = viewer.window.findChild(QWidget, "viewerAnnotationSettings")
    assert not isinstance(panel, QGroupBox)

    def sections():
        return [group.title() for group in panel.findChildren(QGroupBox)]

    def edit(name, text):
        field = panel.findChild(QLineEdit, f"annotation.{name}")
        assert field is not None
        field.setText(text)
        field.setModified(True)
        field.editingFinished.emit()
        return field

    try:
        assert sections() == []
        viewer.select_annotations((label.guid,))
        assert sections() == ["Info", "Appearance", "Alignment"]
        assert panel.findChild(QLineEdit, "annotation.text").text() == "Pier"
        edit("text", "Column")
        edit("anchor", "[2, 1, 0]")
        mode = panel.findChild(QComboBox, "annotation.height_mode")
        mode.setCurrentText("world")
        mode.textActivated.emit("world")
        assert label.item.text == "Column" and label.item.anchor == Point(2, 1, 0)
        assert label.item.height_mode == "world"
        visibility = panel.findChild(QCheckBox, "annotation.show")
        visibility.click()
        assert not label.show
        viewer.editor.undo()
        assert label.show and visibility.isChecked()
        edit("height", "-1")
        assert label.item.height == 12
        assert panel.findChild(QLabel, "annotationSettingsError").text()

        viewer.select_annotations((arrow.guid,))
        assert sections() == (["Info", "Appearance", "Alignment"] if hasattr(arrow, "color") else ["Info", "Alignment"])
        if hasattr(arrow, "color"):
            assert arrow.color == Color.magenta()
            monkeypatch.setattr(QColorDialog, "getColor", lambda *_: QColor("#0000ff"))
            panel.findChild(QToolButton, "annotation.color").click()
            assert arrow.color == Color.blue()
            assert viewer.editor.undo() and arrow.color == Color.magenta()
            assert viewer.editor.redo() and arrow.color == Color.blue()
        assert panel.findChild(QLineEdit, "annotation.text") is None
        edit("end", "[0, 0, 0]")
        assert arrow.item.end == Point(2, 0, 0)
        edit("end", "[2, 1, 0]")
        assert arrow.item.end == Point(2, 1, 0)

        viewer.select_annotations((dimension.guid,))
        assert sections() == ["Info", "Precision", "Appearance", "Alignment"]
        edit("unit", "m")
        edit("precision", "3")
        edit("line_width", "5")
        edit("arrow_size", "18")
        edit("layout_offset", "0.5")
        assert dimension.item.formatted_label(scene) == "3.000 m"
        assert dimension.style.line_width == 5
        assert dimension.style.arrow_size == 18
        assert dimension.layout.offset == 0.5 and dimension.layout.plane_normal == Vector(0, 0, 1)
        viewer.editor.undo()
        assert dimension.layout.offset == 0 and dimension.layout.plane_normal is None
        viewer.editor.redo()
        assert dimension.layout.offset == 0.5

        path = tmp_path / "settings.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        assert viewer.selected_annotation_guids == ()
        viewer.select_annotations((dimension.guid,))
        assert float(panel.findChild(QLineEdit, "annotation.arrow_size").text()) == 18
        assert panel.findChild(QLineEdit, "annotation.unit").text() == "m"
        assert viewer.scene.annotation(label.guid).item.text == "Column"
        assert viewer.scene.annotation(arrow.guid).item.end == Point(2, 1, 0)
        if hasattr(arrow, "color"):
            assert viewer.scene.annotation(arrow.guid).color == Color.blue()
    finally:
        viewer.window.close()


def test_annotation_settings_labels_grow_with_wrapped_text():
    scene = Scene()
    entry = scene.add_annotation(DistanceDimension(PointAnchor((0, 0, 0)), PointAnchor((3, 0, 0))))
    viewer = Viewer(SceneDocument(scene))
    window = viewer.window
    dock = next(dock for dock in window.findChildren(QDockWidget) if window.dockWidgetArea(dock) == Qt.DockWidgetArea.RightDockWidgetArea)
    viewer.select_annotations((entry.guid,))
    settings = window.findChild(QWidget, "viewerAnnotationSettings")
    labels = [label for label in settings.findChildren(QLabel) if label.buddy() is not None]
    offset_label = next(label for label in labels if label.text() == "Line offset (scene units)")

    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        heights = []
        for width in (190, 360, 190):
            window.resizeDocks([dock], [width], Qt.Orientation.Horizontal)
            QTest.qWait(30)
            for label in labels:
                assert label.height() >= label.heightForWidth(label.width()), label.text()
            assert abs(offset_label.width() - offset_label.buddy().width()) <= 2
            heights.append(offset_label.height())
        assert heights[0] > heights[1]
        assert heights[2] == heights[0]
    finally:
        window.close()


def test_annotation_groups_undo_and_reopen(tmp_path, monkeypatch):
    if not hasattr(Scene, "annotation_groups"):
        pytest.skip("This check needs a Core checkout with annotation groups.")
    scene = Scene()
    first = scene.add_annotation(TextAnnotation("Section A–A", (-2, 0, 0)), name="Title")
    second = scene.add_annotation(TextAnnotation("Dimensions", (2, 0, 0)), name="Dimensions", show=False)
    third = scene.add_annotation(ArrowAnnotation((0, 0, 0), (0, 1, 0)), name="Arrow")
    viewer = Viewer(SceneDocument(scene))
    panel = viewer.window.findChild(QWidget, "viewerAnnotations")
    tree = panel.findChild(QTreeWidget, "viewerAnnotationTree")
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("Section A–A", True))
    try:
        tree.topLevelItem(0).setSelected(True)
        tree.topLevelItem(1).setSelected(True)
        action = _menu_action(viewer, "Annotations", "Groups", "Group Selected…")
        assert action.isEnabled()
        action.trigger()

        (group,) = scene.annotation_groups
        header = tree.topLevelItem(0)
        assert header.text(0) == "Section A–A"
        assert header.isExpanded() and header.childCount() == 2
        assert header.child(0).text(0) == "Title"
        assert header.data(0, Qt.ItemDataRole.CheckStateRole) is None
        assert not second.show
        assert tree.topLevelItem(1).text(0) == "Arrow"

        drawing = viewer._viewport._drawing
        tree.clearSelection()
        header.setSelected(True)
        header.setExpanded(False)
        assert viewer.selected_annotation_guids == (group.guid,)
        assert viewer._viewport._annotation_overlay._selected == {first.guid, second.guid}
        assert scene.visible_annotations == (first, third)
        _menu_action(viewer, "Annotations", "Hide Selected").trigger()
        assert viewer._viewport._drawing is drawing
        assert scene.visible_annotations == (third,)
        assert not second.show
        assert not header.isExpanded()
        viewer.editor.undo()
        assert scene.annotation_groups[0].show
        assert scene.visible_annotations == (first, third)
        viewer.editor.redo()
        assert scene.visible_annotations == (third,)
        header.setText(0, "Section notes")

        tree.clearSelection()
        tree.topLevelItem(1).setSelected(True)
        panel._move_selected(group.guid)
        assert set(scene.annotation_groups[0].members) == {first.guid, second.guid, third.guid}
        assert scene.visible_annotations == ()

        path = tmp_path / "groups.compasscene"
        viewer.save_document(path)
        viewer.new_document()
        viewer.open_document(path)
        assert scene is not viewer.scene
        restored = viewer.scene.annotation_groups[0]
        assert restored.guid == group.guid and restored.name == "Section notes" and not restored.show
        assert restored.members == (first.guid, second.guid, third.guid)
        assert viewer.scene.visible_annotations == ()
        tree.topLevelItem(0).setSelected(True)
        panel._ungroup_selected()
        assert viewer.scene.annotation_groups == ()
        assert tuple(entry.guid for entry in viewer.scene.visible_annotations) == (first.guid, third.guid)
        viewer.editor.undo()
        assert viewer.scene.annotation_groups == (restored,)
        assert viewer.scene.visible_annotations == ()
    finally:
        viewer.window.close()


def test_native_annotation_picking_opens_settings(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    scene.add(Point(-3, -3, 0))
    scene.add(Point(3, 3, 0))
    arrow = scene.add_annotation(ArrowAnnotation((-2, 0, 0), (2, 0, 0)))
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window, viewport = viewer.window, viewer._viewport
    panel = window.findChild(QTreeWidget, "viewerAnnotationTree")
    tabs = window.findChild(QTabWidget, "viewerSidebarTabs")
    overlay = viewport._annotation_overlay
    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        for _ in range(20):
            QTest.qWait(50)
            if overlay._hits:
                break
        assert overlay._hits
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())
        arrow_tip = overlay._project(Point(2, 0, 0), matrix).toPoint()
        arrow_mid = overlay._project(Point(0, 0, 0), matrix).toPoint()

        assert tabs.currentIndex() == 0
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=arrow_tip + QPoint(-9, 3))
        assert viewer.selected_annotation_guids == (arrow.guid,)
        assert tabs.currentIndex() == 2 and panel.topLevelItem(0).isSelected()
        endpoint = window.findChild(QLineEdit, "annotation.end")
        assert endpoint.isVisible()

        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=arrow_mid)
        assert viewer.selected_annotation_guids == ()
        start, end = arrow_mid + QPoint(8, -9), arrow_mid + QPoint(-8, 9)
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(viewport, end)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=end)
        assert viewer.selected_annotation_guids == (arrow.guid,)

        endpoint = window.findChild(QLineEdit, "annotation.end")
        endpoint.setFocus()
        endpoint.selectAll()
        QTest.keyClicks(endpoint, "[2, 1, 0]")
        QTest.keyClick(endpoint, Qt.Key.Key_Return)
        assert arrow.item.end == Point(2, 1, 0)
        assert viewer.selected_annotation_guids == (arrow.guid,)

        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(12, 12))
        assert viewer.selected_annotation_guids == ()
        assert panel.selectedItems() == []
    finally:
        window.close()


def test_native_annotations_are_composed_over_the_viewport(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    scene.add(Point(-3, -3, 0))
    scene.add(Point(3, 3, 0))
    text = scene.add_annotation(TextAnnotation("Pier", (-2, 2, 0), height=20), label_background=Color.red())
    arrow = scene.add_annotation(ArrowAnnotation((-2, 0, 0), (2, 0, 0)))
    dimension = scene.add_annotation(
        DistanceDimension(PointAnchor((-2, -1, 0)), PointAnchor((2, -1, 0))),
        style=DimensionStyle(color=Color.green(), label_offset=12),
        layout=DistanceDimensionLayout(1, Vector(0, 0, -1)),
    )
    config = ViewerConfig(appearance="dark", viewport=ViewportConfig(initial_view=View.TOP, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    panel = window.findChild(QTreeWidget, "viewerAnnotationTree")
    window.findChild(QTabWidget, "viewerSidebarTabs").setCurrentIndex(2)
    viewer.set_viewport_colors(ViewportColors(selection=(0.0, 0.0, 1.0)))

    def pixels():
        screenshot = window.grab()
        if screenshot.isNull():
            return None
        ratio = screenshot.devicePixelRatio()
        origin = viewport.mapTo(window, QPoint())
        rect = QRect(round(origin.x() * ratio), round(origin.y() * ratio), round(viewport.width() * ratio), round(viewport.height() * ratio))
        return _pixels(screenshot.toImage().copy(rect))[:, :3]

    def composed(*, red=True, green=True, highlighted=False):
        for _ in range(20):
            QTest.qWait(50)
            snapshot = pixels()
            if snapshot is None:
                continue
            green_present = np.any(np.all(snapshot == (0, 255, 0), axis=1))
            red_present = np.any(np.all(snapshot == (255, 0, 0), axis=1))
            highlighted_present = np.count_nonzero((snapshot[:, 2] > 160) & (snapshot[:, 0] < 100) & (snapshot[:, 1] < 100)) > 20
            if green_present == green and red_present == red and highlighted_present == highlighted:
                return snapshot
        pytest.fail("The exposed window did not show the expected annotation colors.")

    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        shown = composed()
        if hasattr(arrow, "color"):
            assert np.any(np.all(shown == Color.magenta().rgb255, axis=1))
        assert tuple(entry.guid for entry in viewer.scene.annotations) == (text.guid, arrow.guid, dimension.guid)

        for index, entry in enumerate((text, arrow, dimension)):
            row = panel.topLevelItem(index)
            QTest.mouseClick(panel.viewport(), Qt.MouseButton.LeftButton, pos=panel.visualItemRect(row).center())
            assert viewer.selected_annotation_guids == (entry.guid,)
            composed(green=entry is not dimension, highlighted=True)

        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(12, 12))
        assert viewer.selected_annotation_guids == ()
        assert panel.selectedItems() == []
        composed()

        hide = _menu_action(viewer, "Annotations", "Hide Selected")
        viewer.select_annotations((arrow.guid,))
        hide.trigger()
        viewer.select_annotations(())
        assert not arrow.show
        for _ in range(10):
            without_arrow = composed()
            if np.count_nonzero(shown != without_arrow) > 100:
                break
        else:
            pytest.fail("Hiding the arrow did not change the composed viewport.")

        viewer.select_annotations((text.guid,))
        hide.trigger()
        assert not text.show
        composed(red=False)
        viewer.editor.undo()
        assert text.show
        viewer.select_annotations(())
        composed()

        if hasattr(scene, "annotation_groups"):
            scene.add_annotation_group("Notes", (text.guid, arrow.guid))
            viewer.refresh_scene()
            notes = panel.topLevelItem(0)
            assert notes.text(0) == "Notes" and notes.childCount() == 2
            QTest.mouseClick(panel.viewport(), Qt.MouseButton.LeftButton, pos=panel.visualItemRect(notes).center())
            assert viewer.selected_annotation_guids == (scene.annotation_groups[0].guid,)
            composed(highlighted=True)
            visibility = window.findChild(QCheckBox, "annotation.show")
            visibility.click()
            assert text.show
            composed(red=False)
            visibility.click()
            assert not arrow.show
            composed(highlighted=True)
            viewer.select_annotations(())
            composed()

        viewer.set_view(View.PERSPECTIVE)
        for _ in range(20):
            QTest.qWait(50)
            perspective = pixels()
            if perspective is None:
                continue
            green_pixels = (perspective[:, 1] > 160) & (perspective[:, 0] < 100) & (perspective[:, 2] < 100)
            if np.count_nonzero(perspective != without_arrow) > 100 and np.any(green_pixels):
                break
        else:
            pytest.fail("The composed annotations did not reproject when the view changed.")
    finally:
        window.close()


def test_data_tab_tracks_document_items_and_details(tmp_path):
    mesh = Box(1).to_polygonal_surface().to_mesh()
    mesh.name = "Mesh data"
    point = Point(1, 2, 3, name="Spare point")
    scene = Scene()
    first = scene.add(mesh, name="First occurrence")
    group = scene.add_group("Hidden group", show=False)
    second = scene.add(mesh, parent=group, name="Second occurrence")
    document = SceneDocument(scene, item_store={point.guid: point})
    viewer = Viewer(document)
    try:
        tabs = viewer.window.findChild(QTabWidget, "viewerSidebarTabs")
        table = tabs.findChild(QTableWidget, "viewerDataTable")
        details = tabs.findChild(QTextBrowser, "viewerDataDetails")
        assert [tabs.tabText(i) for i in range(tabs.count())] == ["Scene", "Data", "Annotations", "Cutting Planes"]
        assert tabs.currentIndex() == 0
        tabs.setCurrentIndex(2)
        assert tabs.currentWidget().objectName() == "viewerAnnotations"
        tabs.setCurrentIndex(1)
        assert table.horizontalHeader().defaultAlignment() == (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        assert table.rowCount() == 2
        assert [[table.item(row, column).text() for column in range(table.columnCount())] for row in range(2)] == [
            ["Spare point", "Point"],
            ["Mesh data", "Mesh"],
        ]
        assert table.item(1, 0).data(Qt.ItemDataRole.UserRole) == mesh.guid
        assert not table.item(0, 0).icon().isNull() and not table.item(1, 0).icon().isNull()
        assert details.isReadOnly() and details.toPlainText() == "Select a data item to see its details."

        table.setCurrentCell(1, 0)
        assert viewer.selected_object_guids == (first.guid, second.guid)
        assert viewer._viewport._selected == {first.guid}
        assert {"Mesh data", mesh.__dtype__, str(mesh.guid), "Scene occurrences", "2", "Vertices", "8", "Faces", "6"} <= set(details.toPlainText().splitlines())

        QTest.keyClick(table, Qt.Key.Key_Up)
        assert viewer.selected_object_guids == ()
        assert not viewer._viewport._selected
        assert str(point.guid) in details.toPlainText() and str(mesh.guid) not in details.toPlainText()

        table.selectAll()
        assert viewer.selected_object_guids == (first.guid, second.guid)
        assert {str(point.guid), str(mesh.guid)} <= set(details.toPlainText().splitlines())
        viewer.select_object(second.guid)
        viewer.run_action("viewer.delete_selected")
        assert "Scene occurrences\n1" in details.toPlainText()
        assert viewer.editor.undo()
        assert "Scene occurrences\n2" in details.toPlainText()

        viewer.select_object(first.guid)
        added = Point(5, 5, 5, name="New point")
        (new_occurrence,) = viewer.add_items([added])
        assert table.rowCount() == 3
        assert viewer.editor.undo()
        assert table.rowCount() == 2
        assert viewer.editor.redo()
        assert table.item(2, 0).text() == "New point"
        viewer.select_object(new_occurrence.guid)
        viewer.run_action("viewer.delete_selected")
        assert table.rowCount() == 3
        added.name = "Renamed data"
        viewer.refresh_scene()
        assert table.item(2, 0).text() == "Renamed data"
        assert {str(point.guid), str(mesh.guid)} <= set(details.toPlainText().splitlines())
        assert not viewer.selected_object_guids

        other = Point(9, 9, 9, name="Another document")
        path = tmp_path / "unplaced.compasscene"
        SceneFileStore().save(SceneDocument(Scene(), item_store={other.guid: other}), path)
        viewer.open_document(path)
        assert tabs.currentIndex() == 1
        assert table.rowCount() == 1
        assert table.item(0, 0).text() == other.name
        assert not table.selectedItems() and details.toPlainText() == "Select a data item to see its details."
    finally:
        viewer.window.close()


def test_data_tab_places_shared_items_and_undo_preserves_the_store(tmp_path, monkeypatch):
    placed = Point(0, 0, 0, name="Reference")
    unplaced = Point(4, 0, 0, name="Spare point")
    unsupported = Quaternion(1, 0, 0, 0)
    items = {item.guid: item for item in (placed, unplaced, unsupported)}
    scene = Scene()
    group = scene.add_group("Survey")
    original = scene.add(placed, parent=group, color=Color.red(), transformation=Translation.from_vector([1, 0, 0]))
    viewer = Viewer(SceneDocument(scene, item_store=items))
    path = tmp_path / "placed-data.compasscene"
    viewer.save_document(path)
    try:
        tabs = viewer.window.findChild(QTabWidget, "viewerSidebarTabs")
        tabs.setCurrentIndex(1)
        table = tabs.findChild(QTableWidget, "viewerDataTable")
        add = tabs.findChild(QPushButton, "viewerAddToScene")
        assert not add.isEnabled()

        errors = []
        monkeypatch.setattr(QMessageBox, "critical", lambda parent, title, message: errors.append((title, message)))
        table.selectAll()
        add.click()
        assert errors[0][0] == "Could not add scene objects"
        assert scene.objects == [group, original] and not viewer.has_unsaved_changes

        table.setCurrentCell(0, 0)
        QTest.keyClick(table, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        add.click()
        duplicate, new = scene.root.children[1:]
        assert duplicate.item is original.item is placed and new.item is unplaced
        assert len({original.guid, duplicate.guid, new.guid}) == 3
        assert duplicate.color != original.color and duplicate.transformation != original.transformation
        assert viewer.selected_object_guids == (duplicate.guid, new.guid)
        assert viewer.has_unsaved_changes and len(viewer.editor.history) == 1

        assert viewer.editor.undo()
        assert scene.root.children == (group,) and not viewer.has_unsaved_changes
        assert set(viewer.editor.document.item_store) == {placed.guid, unplaced.guid, unsupported.guid}
        assert viewer.editor.redo() and scene.root.children == (group, duplicate, new)
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene
        store = viewer.editor.document.item_store
        assert restored.object(original.guid).item is restored.object(duplicate.guid).item is store[placed.guid]
        assert restored.object(new.guid).item is store[unplaced.guid]
        assert table.rowCount() == 3 and not add.isEnabled()
    finally:
        viewer.window.close()


def test_native_data_tab_selects_items_retints_icons_and_resizes_details(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native desktop window.")

    point = Point(0, 0, 0, name="Survey origin")
    other = Point(0, 0, 0, name=point.name)
    scene = Scene()
    left = scene.add(point, transformation=Translation.from_vector([-2, 0, 0]), color=Color.red())
    right = scene.add(point, transformation=Translation.from_vector([2, 0, 0]), color=Color.red())
    independent = scene.add(other, color=Color.red())
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    window = viewer.window
    viewport = viewer._viewport
    tabs = window.findChild(QTabWidget, "viewerSidebarTabs")
    table = tabs.findChild(QTableWidget, "viewerDataTable")
    splitter = tabs.findChild(QSplitter, "viewerDataSplitter")
    details = tabs.findChild(QTextBrowser, "viewerDataDetails")
    window.show()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        tab_bar = tabs.tabBar()
        QTest.mouseClick(tab_bar, Qt.MouseButton.LeftButton, pos=tab_bar.tabRect(1).center())
        assert table.isVisible() and details.isVisible()
        handle = splitter.handle(1)
        initial = splitter.sizes()
        assert abs(3 * initial[1] - sum(initial)) <= 3
        for appearance, theme in (("light", LIGHT_THEME), ("dark", DARK_THEME)):
            viewer.set_appearance(appearance)
            item = table.item(0, 0)
            icon_pixels = _pixels(item.icon().pixmap(table.iconSize(), 2.0).toImage())
            assert np.any(np.all(icon_pixels == QColor(theme.text).getRgb(), axis=1))
            background = QColor(theme.panel).getRgb()[:3]
            pixels = _pixels(table.viewport().grab().toImage())[:, :3]
            assert np.count_nonzero(np.all(pixels == background, axis=1)) > len(pixels) / 2
            divider = handle.grab().toImage()
            assert divider.pixelColor(divider.rect().center()) == QColor(theme.divider)

        center = handle.rect().center()
        end = center - QPoint(0, 50)
        QTest.mousePress(handle, Qt.MouseButton.LeftButton, pos=center)
        QTest.mouseMove(handle, end)
        QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=end)
        adjusted = splitter.sizes()
        assert adjusted[1] >= initial[1] + 40

        QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=table.visualItemRect(table.item(0, 1)).center())
        assert viewer.selected_object_guids == (left.guid, right.guid)
        assert {str(point.guid), point.__dtype__} <= set(details.toPlainText().splitlines())
        assert splitter.sizes() == adjusted
        image = viewport.grabFramebuffer()
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())
        for x, expected in ((-2, (255, 204, 0)), (0, (255, 0, 0)), (2, (255, 204, 0))):
            clip = matrix @ np.array([x, 0, 0, 1])
            cx, cy = clip[:2] / clip[3]
            pixel = image.pixelColor(round((cx + 1) * image.width() / 2), round((1 - cy) * image.height() / 2))
            assert pixel.getRgb()[:3] == pytest.approx(expected, abs=1)

        viewer.select_object(None)
        QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=table.visualItemRect(table.item(0, 0)).center())
        assert viewer.selected_object_guids == (left.guid, right.guid)
        QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=table.visualItemRect(table.item(1, 0)).center())
        assert viewer.selected_object_guids == (left.guid, right.guid, independent.guid)
        assert {str(point.guid), str(other.guid)} <= set(details.toPlainText().splitlines())

        center = handle.rect().center()
        end = center + QPoint(0, 90)
        QTest.mousePress(handle, Qt.MouseButton.LeftButton, pos=center)
        QTest.mouseMove(handle, end)
        QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=end)
        smaller = splitter.sizes()
        assert smaller[1] <= adjusted[1] - 80
        assert details.verticalScrollBar().maximum() > 0
        details.verticalScrollBar().setValue(details.verticalScrollBar().maximum())
        assert details.verticalScrollBar().value() > 0
        QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=table.visualItemRect(table.item(0, 0)).center())
        QTest.mouseClick(tab_bar, Qt.MouseButton.LeftButton, pos=tab_bar.tabRect(0).center())
        assert tabs.currentIndex() == 0
        tree = window.findChild(QTreeWidget, "viewerSceneTree")
        assert {item.data(0, Qt.ItemDataRole.UserRole) for item in tree.selectedItems()} == {left.guid, right.guid}
        QTest.mouseClick(tab_bar, Qt.MouseButton.LeftButton, pos=tab_bar.tabRect(1).center())
        assert splitter.sizes() == smaller
        add = tabs.findChild(QPushButton, "viewerAddToScene")
        assert add.isVisible() and add.isEnabled()
        QTest.mouseClick(add, Qt.MouseButton.LeftButton)
        new = scene.root.children[-1]
        assert new.item is point and viewer.selected_object_guids == (new.guid,)
        assert "Scene occurrences\n3" in details.toPlainText()
    finally:
        window.close()


def test_native_empty_viewport_click_clears_placed_and_unplaced_data_selection(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    placed = Point(0, 0, 0, name="Origin")
    unplaced = Point(2, 0, 0, name="Spare point")
    scene = Scene()
    occurrence = scene.add(placed)
    document = SceneDocument(scene, item_store={item.guid: item for item in (placed, unplaced)})
    viewer = Viewer(document, config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    viewer.save_document(tmp_path / "data-selection.compasscene")
    window = viewer.window
    viewport = viewer._viewport
    tabs = window.findChild(QTabWidget, "viewerSidebarTabs")
    table = tabs.findChild(QTableWidget, "viewerDataTable")
    details = tabs.findChild(QTextBrowser, "viewerDataDetails")
    add = tabs.findChild(QPushButton, "viewerAddToScene")
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        tabs.setCurrentIndex(1)
        empty_pixel = QPoint(20, 20)
        for row, item, selected in ((0, placed, (occurrence.guid,)), (1, unplaced, ())):
            QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=table.visualItemRect(table.item(row, 0)).center())
            assert viewer.selected_object_guids == selected
            assert str(item.guid) in details.toPlainText() and add.isEnabled()

            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=empty_pixel)
            assert table.selectedItems() and viewer.selected_object_guids == selected

            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=empty_pixel)
            assert not viewer.selected_object_guids
            assert not table.selectedItems() and table.currentRow() == -1
            assert details.toPlainText() == "Select a data item to see its details."
            assert not add.isEnabled() and not viewer.has_unsaved_changes
    finally:
        window.close()


def _menu_action(viewer, *path):
    menu = viewer.window.menuBar()
    parents = []
    for name in path[:-1]:
        parents.append(next(action for action in menu.actions() if action.text() == name))
        menu = parents[-1].menu()
    return next(action for action in menu.actions() if action.text() == path[-1])


def test_viewer_timers_start_on_show_and_keep_independent_frame_counts():
    """Run separate callbacks at their own cadence and stop them with the Viewer."""
    viewer = Viewer(SceneDocument(Scene()))
    first, second = [], []

    def once(frame):
        first.append(frame)

    assert viewer.on(interval=5, frames=3)(once) is once

    @viewer.on(interval=8)
    def repeat(frame):
        second.append(frame)

    try:
        QTest.qWait(20)
        assert not first and not second
        viewer.window.show()
        for _ in range(50):
            if first == [0, 1, 2] and len(second) >= 3:
                break
            QTest.qWait(10)
        assert first == [0, 1, 2]
        assert len(second) >= 3 and second == list(range(len(second)))
        viewer.window.close()
        previous = len(second)
        QTest.qWait(30)
        assert len(second) == previous
    finally:
        viewer.window.close()


def test_python_console_toggles_below_viewport_and_keeps_sidebar_full_height(application):
    """Keep the live Python session and the dock layout through hide and reopen."""
    scene = Scene()
    scene.add(Box(1))
    viewer = Viewer(SceneDocument(scene))
    window = viewer.window
    viewport = window.centralWidget()
    sidebar = window.findChild(QDockWidget, "viewer.scene")
    console = window.findChild(QDockWidget, "viewer.console")
    line = console.findChild(QLineEdit, "pythonConsole.input")
    transcript = console.findChild(QPlainTextEdit, "pythonConsole.output")
    toggle = _menu_action(viewer, "View", "Python Console")
    was_modified = viewer.has_unsaved_changes

    try:
        window.resize(1050, 720)
        window.show()
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert console.isHidden() and not toggle.isChecked()
        sidebar_bounds = sidebar.geometry()
        viewport_bounds = viewport.geometry()
        toggle.trigger()
        application.processEvents()
        assert toggle.isChecked() and line.isVisible()
        assert window.dockWidgetArea(console) == Qt.DockWidgetArea.BottomDockWidgetArea
        controls = QDockWidget.DockWidgetFeature.DockWidgetClosable | QDockWidget.DockWidgetFeature.DockWidgetFloatable
        assert not console.features() & controls
        assert console.geometry().left() == viewport.geometry().left()
        assert console.geometry().right() == viewport.geometry().right()
        assert console.geometry().top() > viewport.geometry().bottom()
        assert console.geometry().bottom() == sidebar_bounds.bottom()
        assert sidebar.geometry() == sidebar_bounds
        panel = console.widget()
        assert transcript.pos() == panel.rect().topLeft()
        assert transcript.width() == panel.width() and transcript.frameWidth() == 0
        assert line.height() >= 36
        assert line.geometry().top() == transcript.geometry().bottom() + 1
        assert line.geometry().bottomRight() == panel.rect().bottomRight()

        for command in ("count = len(viewer.scene.objects)", "for index in range(count):", "    print(index + 41)", ""):
            line.setText(command)
            QTest.keyClick(line, Qt.Key.Key_Return)
        assert transcript.toPlainText().endswith("41")

        toggle.trigger()
        application.processEvents()
        assert not toggle.isChecked() and viewport.geometry() == viewport_bounds
        toggle.trigger()
        line.setText("count + 1")
        QTest.keyClick(line, Qt.Key.Key_Return)
        assert transcript.toPlainText().endswith("2")
        assert not viewer.editor.history and viewer.has_unsaved_changes == was_modified
    finally:
        window.close()


def test_mesh_colormap_dialog_and_callable_edit_only_the_selected_occurrence(monkeypatch, tmp_path):
    mesh = Mesh.from_vertices_and_faces([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], [[0, 1, 2, 3]])
    for key, value in [(0, -5), (1, 5), (2, 20)]:
        mesh.vertex_attribute(key, "stress", value)
    old_colors = ColorDict(Color.red())
    old_colors[0] = Color.green()
    scene = Scene()
    occurrence = scene.add(mesh, vertexcolor=old_colors)
    other = scene.add(mesh, name="Other occurrence")
    viewer = Viewer(SceneDocument(scene))
    action = _menu_action(viewer, "Scene", "Color Mesh by Vertex Data…")

    def choose(dialog):
        attribute = dialog.findChild(QComboBox, "meshColormap.attribute")
        assert attribute.currentText() == "stress"
        dialog.findChild(QComboBox, "meshColormap.palette").setCurrentText("Plasma")
        dialog.findChild(QComboBox, "meshColormap.range").setCurrentText("Fixed")
        minimum = dialog.findChild(QLineEdit, "meshColormap.minimum")
        maximum = dialog.findChild(QLineEdit, "meshColormap.maximum")
        apply = next(button for button in dialog.findChild(QDialogButtonBox).buttons() if button.text() == "Apply")
        minimum.setText("invalid")
        apply.click()
        assert not viewer.editor.history and not occurrence.use_vertexcolors
        minimum.setText("0")
        maximum.setText("10")
        dialog.findChild(QCheckBox, "meshColormap.showLegend").setChecked(True)
        apply.click()
        return dialog.result()

    monkeypatch.setattr(QDialog, "exec", choose)
    try:
        assert not action.isEnabled()
        viewer.select_object(occurrence.guid)
        assert action.isEnabled()
        sidebar_button = viewer.window.findChild(QPushButton, "object.meshColormap")
        assert not sidebar_button.isHidden()
        sidebar_button.click()
        assert occurrence.use_vertexcolors and not other.use_vertexcolors
        applied = viewer.editor.document.mesh_colormap(occurrence.guid)
        assert applied is not None and (applied.source, applied.palette, applied.bounds, applied.fixed, applied.show_legend) == ("stress", "plasma", (0, 10), True, True)
        plasma = ColorMap.from_mpl("plasma")
        assert [occurrence.vertexcolor[key] for key in range(4)] == [plasma(0.0), plasma(0.5), plasma(1.0), Color.red()]
        assert viewer.editor.undo()
        assert not occurrence.use_vertexcolors and occurrence.vertexcolor.__data__ == old_colors.__data__
        assert viewer.editor.redo()
        assert occurrence.use_vertexcolors

        def verify_active(dialog):
            assert dialog.findChild(QComboBox, "meshColormap.attribute").currentText() == "stress"
            assert dialog.findChild(QComboBox, "meshColormap.palette").currentText() == "Plasma"
            assert dialog.findChild(QComboBox, "meshColormap.range").currentText() == "Fixed"
            assert float(dialog.findChild(QLineEdit, "meshColormap.minimum").text()) == 0
            assert float(dialog.findChild(QLineEdit, "meshColormap.maximum").text()) == 10
            assert dialog.findChild(QCheckBox, "meshColormap.showLegend").isChecked()
            return dialog.result()

        monkeypatch.setattr(QDialog, "exec", verify_active)
        action.trigger()

        calls = []

        def vertex_x(key):
            calls.append(key)
            return mesh.vertex_coordinates(key)[0]

        custom = ColorMap.from_two_colors(Color.blue(), Color.red())
        assert viewer.color_mesh_vertices(occurrence.guid, vertex_x, colormap=custom)
        assert calls == list(mesh.vertices())
        assert not viewer.color_mesh_vertices(occurrence, vertex_x, colormap=custom)
        with pytest.raises(ValueError, match="No vertices"):
            viewer.color_mesh_vertices(occurrence, "missing")
        assert len(viewer.editor.history) == 2
        assert viewer.editor.undo() and occurrence.vertexcolor[1] == plasma(0.5)
        assert viewer.editor.redo() and occurrence.vertexcolor[1] == Color.red()

        path = tmp_path / "vertex-colors.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.object(occurrence.guid)
        assert isinstance(restored, MeshObject) and restored.use_vertexcolors
        assert restored.vertexcolor.__data__ == occurrence.vertexcolor.__data__
        assert restored.mesh.vertex_attribute(1, "stress") == 5
        applied = viewer.editor.document.mesh_colormap(restored.guid)
        assert applied is not None and applied.source is None and applied.palette == custom.colors and applied.bounds == (0, 1)

        def remove_computed(dialog):
            assert dialog.findChild(QComboBox, "meshColormap.attribute").currentText() == "Computed values"
            assert dialog.findChild(QComboBox, "meshColormap.palette").currentText() == "Custom"
            dialog.findChild(QPushButton, "meshColormap.remove").click()
            return dialog.result()

        viewer.select_object(restored.guid)
        monkeypatch.setattr(QDialog, "exec", remove_computed)
        action.trigger()
        assert viewer.editor.document.mesh_colormap(restored.guid) is None
        assert not restored.use_vertexcolors and restored.vertexcolor.__data__ == old_colors.__data__
        assert viewer.editor.undo()
        assert viewer.editor.document.mesh_colormap(restored.guid) == applied and restored.use_vertexcolors
        assert viewer.editor.redo() and not restored.use_vertexcolors
    finally:
        viewer.window.close()


def test_mesh_colormap_dialog_can_clear_preexisting_vertex_colors(monkeypatch):
    """Clear baked colors without inferring an attribute or palette from them."""
    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]])
    colors = ColorDict(Color.red())
    colors[0] = Color.blue()
    occurrence = scene.add(mesh, vertexcolor=colors, use_vertexcolors=True)
    viewer = Viewer(SceneDocument(scene))

    def clear(dialog):
        button = dialog.findChild(QPushButton, "meshColormap.remove")
        assert button.text() == "Clear Vertex Colors"
        button.click()
        return dialog.result()

    try:
        viewer.select_object(occurrence.guid)
        monkeypatch.setattr(QDialog, "exec", clear)
        viewer.run_action("viewer.mesh_colormap")
        assert not occurrence.use_vertexcolors and not occurrence.vertexcolor and occurrence.vertexcolor.default == Color.red()
        assert viewer.editor.undo()
        assert occurrence.use_vertexcolors and occurrence.vertexcolor.__data__ == colors.__data__
    finally:
        viewer.window.close()


@pytest.mark.parametrize("backend", ["opengl", "pygfx"])
def test_native_mesh_colormap_scale_tracks_rendered_faces_without_intercepting_input(application, backend):
    """Verify the optional scale in the composed viewport through visibility changes."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop.")
    if backend == "pygfx":
        pytest.importorskip("pygfx")

    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [[0, 1, 2, 3]])
    occurrence = scene.add(mesh, name="Stress", show_edges=False, show_vertices=False)
    config = ViewerConfig(viewport=ViewportConfig(backend=backend, initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    try:
        window.show()
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert viewer.color_mesh_vertices(occurrence, "x", colormap="plasma", value_range=(-2, 4), show_legend=True)
        legend = window.findChild(QWidget, "viewport.meshColorScale")
        assert legend.isVisible()
        assert legend.findChild(QLabel, "meshColorScale.minimum").text() == "-2"
        assert legend.findChild(QLabel, "meshColorScale.maximum").text() == "4"
        window.resize(900, 600)
        application.processEvents()
        assert viewer._viewport.rect().contains(legend.geometry())
        hit = window.childAt(legend.mapTo(window, legend.rect().center()))
        assert hit is not None and hit is not legend and not legend.isAncestorOf(hit)
        viewer.set_render_mode(RenderMode.WIREFRAME)
        assert legend.isHidden()
        viewer.set_render_mode(RenderMode.FLAT)
        assert legend.isVisible()
        viewer.editor.execute(SetObjectAttribute("show", {occurrence.guid: False}))
        assert legend.isHidden()
        assert viewer.editor.undo() and legend.isVisible()
        assert viewer.set_mesh_colormap_legend(occurrence, False) and legend.isHidden()
        assert viewer.editor.undo() and legend.isVisible()
    finally:
        window.close()


@pytest.mark.parametrize("backend", ["opengl", "pygfx"])
def test_native_save_screenshot_from_file_menu_includes_viewport_overlays(application, monkeypatch, tmp_path, backend):
    """Capture a pending mesh color change and the legend in a viewport-sized PNG."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop.")
    if backend == "pygfx":
        pytest.importorskip("pygfx")

    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [[0, 1, 2, 3]])
    occurrence = scene.add(mesh, color=Color.red(), show_edges=False, show_vertices=False)
    config = ViewerConfig(viewport=ViewportConfig(backend=backend, initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    destination = tmp_path / "viewport.png"

    def choose_destination(dialog):
        assert dialog.windowTitle() == "Save Screenshot"
        assert dialog.defaultSuffix() == "png"
        return QDialog.DialogCode.Accepted

    try:
        window.show()
        assert QTest.qWaitForWindowExposed(window, 4000)
        viewport = viewer._viewport
        blue = Color.blue()
        viewer.color_mesh_vertices(occurrence, "x", colormap=ColorMap.from_two_colors(blue, blue), show_legend=True)
        monkeypatch.setattr(QFileDialog, "exec", choose_destination)
        monkeypatch.setattr(QFileDialog, "selectedFiles", lambda _: [str(destination)])
        errors = []
        monkeypatch.setattr(QMessageBox, "critical", lambda *args: errors.append(args[-1]))
        _menu_action(viewer, "File", "Save Screenshot…").trigger()
        assert not errors

        image = QImage(str(destination))
        assert not image.isNull()
        ratio = viewport.devicePixelRatioF()
        assert (image.width(), image.height()) == (round(viewport.width() * ratio), round(viewport.height() * ratio))
        assert image.pixelColor(image.width() // 2, image.height() // 2).getRgb()[:3] == blue.rgb255
        legend = window.findChild(QWidget, "viewport.meshColorScale")
        center = legend.geometry().center()
        assert image.pixelColor(round(center.x() * ratio), round(center.y() * ratio)).getRgb()[:3] == blue.rgb255
        assert viewer.document_path is None and len(viewer.editor.history) == 1
    finally:
        window.close()


def test_native_mesh_colormap_interpolates_vertex_colors_across_faces(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    mesh = Mesh.from_meshgrid(4, 1, 2, 1)
    scene = Scene()
    occurrence = scene.add(mesh, show_edges=False, show_vertices=False)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window, viewport = viewer.window, viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert viewer.color_mesh_vertices(occurrence, "x", colormap=ColorMap.from_two_colors(Color.red(), Color.blue()))
        image = viewport.grabFramebuffer()
        world_to_clip = viewport._camera.matrix(viewport.width(), viewport.height())
        channels = []
        for x in (0.5, 2.0, 3.5):
            clip = world_to_clip @ [x, 1.0, 0.0, 1.0]
            px, py = clip[:2] / clip[3]
            color = image.pixelColor(round((1 + px) * image.width() / 2), round((1 - py) * image.height() / 2))
            channels.append((color.red(), color.blue()))
        assert channels[0] == pytest.approx((223, 32), abs=3)
        assert channels[1] == pytest.approx((128, 128), abs=3)
        assert channels[2] == pytest.approx((32, 223), abs=3)
    finally:
        window.close()


def test_native_mesh_colormap_dropdowns_use_viewer_colors(application, monkeypatch):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native desktop window.")

    scene = Scene()
    occurrence = scene.add(Mesh.from_meshgrid(1, 1))
    viewer = Viewer(SceneDocument(scene))
    window = viewer.window
    viewer.select_object(occurrence.guid)
    checked = []

    def check_popups(dialog):
        dialog.show()
        try:
            assert QTest.qWaitForWindowExposed(dialog, 4000)
            theme = viewer.viewport_base_theme
            for control in ("attribute", "palette", "range"):
                combo = dialog.findChild(QComboBox, "meshColormap." + control)
                combo.setFocus()
                combo.showPopup()
                view = combo.view()
                try:
                    assert view.isVisible()
                    pixels = _pixels(view.viewport().grab().toImage())
                    for color in (theme.panel, theme.text, theme.accent, theme.accent_text):
                        assert np.any(np.all(pixels == QColor(color).getRgb(), axis=1)), (control, color)
                    if control == "palette":
                        second = view.visualRect(view.model().index(1, 0)).center()
                        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=second)
                        assert combo.currentText() == "Plasma"
                finally:
                    combo.hidePopup()
            checked.append(theme)
        finally:
            dialog.reject()
        return dialog.result()

    monkeypatch.setattr(QDialog, "exec", check_popups)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        for appearance in ("light", "dark", "light"):
            viewer.set_appearance(appearance)
            viewer.run_action("viewer.mesh_colormap")
        assert checked == [LIGHT_THEME, DARK_THEME, LIGHT_THEME]
    finally:
        window.close()


def test_action_overview_searches_and_runs_the_viewer_registry(monkeypatch):
    class ExtraActions:
        def register(self, registry):
            registry.add_action(Action("example.toggle_grid", "Toggle example grid", lambda viewer: viewer.toggle_grid()))

    viewer = Viewer(SceneDocument(Scene()), extensions=(DefaultViewerUI(), ExtraActions()))
    initial_grid = viewer._viewport.grid_settings.visible

    def choose_action(dialog):
        assert dialog.windowTitle() == "All Actions"
        table = dialog.findChild(QTableWidget)
        search = dialog.findChild(QLineEdit)
        buttons = dialog.findChild(QDialogButtonBox)
        run = next(button for button in buttons.buttons() if button.text() == "Run")
        rows = {table.item(row, 0).data(Qt.ItemDataRole.UserRole): row for row in range(table.rowCount())}
        assert rows.keys() == viewer._actions.keys()
        assert table.item(rows["viewer.add_clip_plane"], 1).text() == "View › Cutting Planes"
        assert table.item(rows["viewer.fit"], 2).text() == "H"

        search.setText("cutting planes export")
        assert [key for key, row in rows.items() if not table.isRowHidden(row)] == ["viewer.export_cut_plane"]
        assert table.item(table.currentRow(), 3).text() == "Unavailable" and not run.isEnabled()
        search.setText("nothing matches this phrase")
        assert table.isHidden() and not run.isEnabled()
        search.setText("example.toggle_grid")
        assert table.item(table.currentRow(), 1).text() == "Action overview"
        assert run.isEnabled()
        run.click()
        assert viewer._viewport.grid_settings.visible == initial_grid
        return dialog.result()

    monkeypatch.setattr(QDialog, "exec", choose_action)
    try:
        _menu_action(viewer, "Help", "All Actions…").trigger()
        assert viewer._viewport.grid_settings.visible != initial_grid
    finally:
        viewer.window.close()


def test_native_action_overview_opens_from_viewport_shortcut_and_runs_with_enter(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native desktop window.")

    viewer = Viewer(SceneDocument(Scene()))
    window = viewer.window
    viewport = viewer._viewport
    initial_grid = viewport.grid_settings.visible
    observed = []

    def search_and_run():
        dialog = window.findChild(QDialog, "viewerActionOverview")
        if dialog is None or not dialog.isVisible():
            return
        search = dialog.findChild(QLineEdit)
        observed.append(dialog.focusWidget() is search)
        QTest.keyClicks(search, "toggle grid")
        QTest.keyClick(search, Qt.Key.Key_Return)
        if dialog.isVisible():
            dialog.reject()

    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        window.raise_()
        window.activateWindow()
        QApplication.setActiveWindow(window)
        viewport.setFocus()
        QTimer.singleShot(200, search_and_run)
        QTest.keyClick(viewport, Qt.Key.Key_P, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        QTest.qWait(250)
        assert observed == [True]
        assert viewport.grid_settings.visible != initial_grid
    finally:
        window.close()


def test_annotations_menu_creates_and_edits_annotations(monkeypatch):
    scene = Scene()
    viewer = Viewer(SceneDocument(scene))

    def accept_annotation(dialog):
        if "Text" in dialog.windowTitle():
            values = "North", "0, 1, 0"
        else:
            values = "0, 0, 0", "1, 2, 3"
        for field, value in zip(dialog._inputs, values, strict=True):
            field.setText(value)
        dialog.accept()
        return dialog.result()

    def trigger(title):
        action = _menu_action(viewer, "Annotations", title)
        assert action.isEnabled()
        action.trigger()

    monkeypatch.setattr(QDialog, "exec", accept_annotation)
    try:
        assert not _menu_action(viewer, "Annotations", "Edit Settings…").isEnabled()
        trigger("Add Text…")
        trigger("Add Arrow…")
        text, arrow = scene.annotations
        assert text.item.text == "North" and text.item.anchor == Point(0, 1, 0)
        assert arrow.item.end == Point(1, 2, 3)

        assert not _menu_action(viewer, "Annotations", "Add Associative Distance Dimension").isEnabled()

        dock = viewer.window.findChild(QDockWidget, "viewer.scene")
        dock.hide()
        trigger("Edit Settings…")
        assert not dock.isHidden()
        assert dock.findChild(QTabWidget, "viewerSidebarTabs").currentWidget().objectName() == "viewerAnnotations"
        monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("Measured span", True))
        trigger("Rename…")
        assert arrow.name == "Measured span"

        text.show = False
        trigger("Select All")
        assert viewer.selected_annotation_guids == (text.guid, arrow.guid)
        trigger("Hide Selected")
        assert all(not entry.show for entry in scene.annotations)
        viewer.editor.undo()
        assert not text.show and arrow.show
        trigger("Clear Selection")
        assert viewer.selected_annotation_guids == ()
        assert not _menu_action(viewer, "Annotations", "Hide Selected").isEnabled()

        viewer.select_annotations((arrow.guid,))
        trigger("Delete Selected Annotations")
        assert scene.annotations == (text,)
        viewer.editor.undo()
        assert scene.annotations == (text, arrow)
        viewer.editor.redo()
        assert scene.annotations == (text,)
    finally:
        viewer.window.close()


def test_native_associative_dimension_picks_anchors_previews_and_follows_edits(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    start = scene.add(Point(0, -2, 0), name="Start")
    line = scene.add(Line((0, 0, 0), (8, 0, 0)), name="Span")
    fixed = scene.add_annotation(DistanceDimension(PointAnchor((0, -2, 0)), PointAnchor((6, 0, 0))))
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP)))
    window, viewport = viewer.window, viewer._viewport
    prompt, overlay = viewport._distance_prompt, viewport._distance_overlay
    menu_action = _menu_action(viewer, "Annotations", "Add Associative Distance Dimension")

    def pixel(x, y):
        width, height = viewport.width(), viewport.height()
        clip = viewport._camera.matrix(width, height) @ [x, y, 0, 1]
        return QPoint(round((clip[0] / clip[3] + 1) * width / 2), round((1 - clip[1] / clip[3]) * height / 2))

    def click(pos):
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pos)

    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert menu_action.isEnabled()
        menu_action.trigger()
        assert "first anchor" in prompt.text() and prompt.isVisible()
        click(pixel(4, -2))  # A grid intersection has no associative reference.
        assert "No snap point nearby" in prompt.text()
        click(pixel(0, -2))
        assert "second anchor" in prompt.text()
        QTest.keyClick(viewport, Qt.Key.Key_Escape)
        assert prompt.isHidden() and overlay.isHidden() and scene.annotations == (fixed,)

        menu_action.trigger()
        click(pixel(0, -2))
        second = pixel(6, 0) + QPoint(0, 4)
        move = QMouseEvent(
            QEvent.Type.MouseMove, QPointF(second), QPointF(viewport.mapToGlobal(second)), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier
        )
        QApplication.sendEvent(viewport, move)
        assert overlay.isVisible() and overlay._snapped and overlay._label.endswith(" scene units")
        click(second)
        assert prompt.isHidden() and overlay.isHidden()
        _, dimension = scene.annotations
        assert viewer.selected_annotation_guids == (dimension.guid,)
        item = dimension.item
        assert isinstance(item, DistanceDimension)
        assert item.start == ComponentAnchor(start.guid, "point")
        assert isinstance(item.end, ComponentAnchor) and item.end.object_guid == line.guid
        assert item.end.parameter == pytest.approx(0.75, abs=0.003)
        assert viewer.editor.undo() and scene.annotations == (fixed,)
        assert viewer.editor.redo() and scene.annotations == (fixed, dimension)

        before = item.distance(scene)
        viewer.editor.execute(SetObjectAttribute("transformation", {start.guid: Translation.from_vector([1, 0, 0])}))
        moved = item.distance(scene)
        assert moved < before and fixed.item.distance(scene) == pytest.approx(40**0.5)
        assert viewer.editor.undo() and item.distance(scene) == before
        assert viewer.editor.redo() and item.distance(scene) == moved
        path = tmp_path / "associative.compasscene"
        viewer.save_document(path)
        viewer.open_document(path)
        restored = viewer.scene.annotation(dimension.guid).item
        assert isinstance(restored, DistanceDimension) and restored.start == item.start and restored.end == item.end
        assert restored.distance(viewer.scene) == moved
    finally:
        window.close()


def test_annotations_menu_manages_groups(monkeypatch):
    if not hasattr(Scene, "annotation_groups"):
        pytest.skip("This check needs a Core checkout with annotation groups.")

    scene = Scene()
    first = scene.add_annotation(TextAnnotation("First", (0, 0, 0)))
    second = scene.add_annotation(TextAnnotation("Second", (1, 0, 0)))
    third = scene.add_annotation(TextAnnotation("Third", (2, 0, 0)))
    viewer = Viewer(SceneDocument(scene))

    def trigger(title):
        action = _menu_action(viewer, "Annotations", "Groups", title)
        assert action.isEnabled()
        action.trigger()

    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("Notes", True))
    try:
        viewer.select_annotations((first.guid, second.guid))
        trigger("Group Selected…")
        (group,) = scene.annotation_groups
        assert group.members == (first.guid, second.guid)
        viewer.select_annotations((third.guid,))
        monkeypatch.setattr(QInputDialog, "getItem", lambda *args, **kwargs: ("Notes", True))
        trigger("Move to Group…")
        assert scene.annotation_groups[0].members == (first.guid, second.guid, third.guid)
        trigger("Remove from Group")
        assert scene.annotation_groups[0].members == (first.guid, second.guid)

        viewer.select_annotations((first.guid,))
        _menu_action(viewer, "Annotations", "Delete Selected Annotations").trigger()
        assert scene.annotations == (second, third)
        assert scene.annotation_groups[0].members == (second.guid,)
        viewer.editor.undo()
        assert scene.annotations == (first, second, third)
        assert scene.annotation_groups == (group,)

        viewer.select_annotations((group.guid,))
        _menu_action(viewer, "Annotations", "Hide Selected").trigger()
        assert scene.visible_annotations == (third,)
        _menu_action(viewer, "Annotations", "Show Selected").trigger()
        assert scene.visible_annotations == (first, second, third)
        trigger("Collapse All Groups")
        tree = viewer.window.findChild(QTreeWidget, "viewerAnnotationTree")
        assert not tree.topLevelItem(0).isExpanded()
        trigger("Expand All Groups")
        assert tree.topLevelItem(0).isExpanded()
        trigger("Ungroup")
        assert scene.annotation_groups == ()
        assert scene.annotations == (first, second, third)
    finally:
        viewer.window.close()


def test_native_analysis_menu_measures_scene_geometry(application, monkeypatch, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    box = scene.add(Box(2, 3, 4))
    point = scene.add(Point(3, 4, 0))
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP)))
    viewer.save_document(tmp_path / "analysis.compasscene")
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    prompt = viewport.findChild(QLabel, "distanceMeasurementPrompt")
    overlay = viewport.findChild(DistanceOverlay)
    results = []
    monkeypatch.setattr(QMessageBox, "information", lambda parent, title, result: results.append((title, result)))
    distance_action = _menu_action(viewer, "Analysis", "Measure Distance")
    area_action = _menu_action(viewer, "Analysis", "Measure Area…")
    volume_action = _menu_action(viewer, "Analysis", "Measure Volume…")

    def pixel(x, y, z):
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())
        clip = matrix @ np.array([x, y, z, 1])
        cx, cy = clip[:2] / clip[3]
        return QPoint(round((cx + 1) * viewport.width() / 2), round((1 - cy) * viewport.height() / 2))

    def click(x, y, z):
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=pixel(x, y, z))

    def hover(position):
        event = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(position),
            QPointF(viewport.mapToGlobal(position)),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.sendEvent(viewport, event)

    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert not area_action.isEnabled() and not volume_action.isEnabled()
        viewer.select_objects((box.guid, point.guid))
        assert not area_action.isEnabled() and not volume_action.isEnabled()
        viewer.select_object(box.guid)
        area_action.trigger()
        volume_action.trigger()
        assert results == [("Measure Area", "Area  52 scene units²"), ("Measure Volume", "Volume  24 scene units³")]
        viewer.select_object(point.guid)
        volume_action.trigger()
        assert results[-1] == ("Measure Volume", "Volume requires geometry that encloses a solid.")
        viewer.select_object(box.guid)

        assert distance_action.isCheckable() and not distance_action.isChecked()
        distance_action.trigger()
        assert distance_action.isChecked() and prompt.isVisible()
        grid_pixel = pixel(0, 4, 0)
        hover(grid_pixel + QPoint(4, 0))
        assert overlay.isVisible() and overlay._snapped
        assert overlay._start is None
        assert overlay._end.toTuple() == pytest.approx((grid_pixel.x(), grid_pixel.y()), abs=1)
        click(0, 4, 0)
        assert prompt.text().startswith("Picked (0, 4, 0)")
        free_pixel = pixel(0.4, 4.4, 0)
        hover(free_pixel)
        assert overlay.isVisible() and not overlay._snapped
        assert overlay._start.toTuple() == pytest.approx((grid_pixel.x(), grid_pixel.y()), abs=1)
        assert overlay._end == QPointF(free_pixel)
        QApplication.sendEvent(viewport, QEvent(QEvent.Type.Leave))
        assert overlay.isHidden()
        point_pixel = pixel(3, 4, 0)
        hover(point_pixel + QPoint(-4, 0))
        assert overlay.isVisible() and overlay._snapped
        assert overlay._start.toTuple() == pytest.approx((grid_pixel.x(), grid_pixel.y()), abs=1)
        assert overlay._end.toTuple() == pytest.approx((point_pixel.x(), point_pixel.y()), abs=1)
        QTest.keyClick(viewport, Qt.Key.Key_Escape)
        assert not distance_action.isChecked() and prompt.isHidden() and overlay.isHidden()

        distance_action.trigger()
        click(0.4, 4.4, 0)
        assert "No snap point nearby" in prompt.text()
        click(0, 4, 0)
        click(3, 4, 0)
        assert results[-1] == ("Measure Volume", "Volume requires geometry that encloses a solid.")
        assert distance_action.isChecked() and prompt.isVisible() and overlay.isVisible()
        assert overlay._label == "3 scene units"
        measurement_rgb = QColor(viewer.viewport_base_theme.measurement).getRgb()[:3]
        assert np.any(np.all(_pixels(overlay.grab().toImage())[:, :3] == measurement_rgb, axis=1))
        assert not viewport.hasMouseTracking()
        QApplication.sendEvent(viewport, QEvent(QEvent.Type.Leave))
        assert overlay.isVisible()
        viewer.set_view(View.PERSPECTIVE)
        for endpoint, world in ((overlay._start, (0, 4, 0)), (overlay._end, (3, 4, 0))):
            projected = pixel(*world)
            assert endpoint.toTuple() == pytest.approx((projected.x(), projected.y()), abs=1)
        viewer.set_render_mode(RenderMode.WIREFRAME)
        viewer.set_render_mode(RenderMode.LIT)
        viewer.set_view(View.TOP)
        assert distance_action.isChecked() and overlay.isVisible()
        assert overlay._label == "3 scene units"
        click(3, 4, 0)
        assert viewer.selected_object_guids == (point.guid,)
        tree = window.findChild(QTreeWidget, "viewerSceneTree")
        # The synthetic key event still requires an active Qt window for shortcuts.
        QApplication.setActiveWindow(window)
        tree.setFocus()
        QTest.keyClick(tree, Qt.Key.Key_Escape)
        assert not distance_action.isChecked() and prompt.isHidden() and overlay.isHidden()

        viewer.toggle_grid()
        distance_action.trigger()
        click(0, 4, 0)
        assert "No snap point nearby" in prompt.text()
        click(1, 1.5, 2)
        assert prompt.text().startswith("Picked (1, 1.5, 2)")
        click(3, 4, 0)
        assert overlay.isVisible() and overlay._label == "3.7749172 scene units"
        assert viewer.selected_object_guids == (point.guid,)
        assert not viewer.has_unsaved_changes
        distance_action.trigger()
        assert not distance_action.isChecked() and prompt.isHidden() and overlay.isHidden()

        fixed_action = _menu_action(viewer, "Annotations", "Add Fixed Distance Dimension")
        fixed_action.trigger()
        assert not distance_action.isChecked()
        click(1, 1.5, 2)
        click(3, 4, 0)
        assert prompt.isHidden() and overlay.isHidden()
        (entry,) = viewer.scene.annotations
        assert viewer.selected_annotation_guids == (entry.guid,)
        assert isinstance(entry.item, DistanceDimension)
        assert isinstance(entry.item.start, PointAnchor) and isinstance(entry.item.end, PointAnchor)
        assert entry.item.distance() == pytest.approx(3.7749172)
        assert viewer.has_unsaved_changes
        viewer.editor.undo()
        assert viewer.scene.annotations == ()
        viewer.editor.redo()
        assert viewer.scene.annotations == (entry,)

        distance_action.trigger()
        click(1, 1.5, 2)
        click(3, 4, 0)
        assert overlay.isVisible()
        viewer.new_document()
        assert not distance_action.isChecked() and prompt.isHidden() and overlay.isHidden()
    finally:
        window.close()


def test_distance_hover_replaces_a_pending_projection_after_camera_change(monkeypatch):
    scene = Scene()
    scene.add(Point(0, 0, 0))
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP)))
    viewport = viewer._viewport
    started, release = Event(), Event()
    build_query = SceneDrawing.snap_query
    projections = []

    def build(drawing, matrix, size):
        projections.append(matrix)
        started.set()
        assert release.wait(3)
        return build_query(drawing, matrix, size)

    monkeypatch.setattr("compas_desktop.desktop.viewport._BACKGROUND_SNAP_ROWS", 0)
    monkeypatch.setattr(SceneDrawing, "snap_query", build)
    try:
        viewer.measure_distance()
        assert started.wait(2)
        position = QPointF(viewport.width() / 2, viewport.height() / 2)
        viewport._preview_distance_at(position)
        assert viewport._distance_query is None
        assert viewport._distance_overlay.isHidden()
        viewer.set_view(View.FRONT)
        release.set()
        for _ in range(100):
            if not viewport._distance_overlay.isHidden():
                break
            QTest.qWait(20)
        assert len(projections) == 2
        assert not np.array_equal(*projections)
        assert np.array_equal(viewport._distance_query.matrix, projections[1])
        assert viewport._distance_overlay._snapped
        assert not viewport._distance_overlay.isHidden()
    finally:
        release.set()
        viewport.cancel_distance_measurement()
        viewer.window.close()


def test_view_menu_dividers_and_render_mode_checks_follow_viewer_state():
    config = ViewerConfig(viewport=ViewportConfig(initial_render_mode=RenderMode.FLAT))
    viewer = Viewer(SceneDocument(Scene()), config=config)
    try:
        menubar_view = next(action for action in viewer.window.menuBar().actions() if action.text() == "View")
        entries = menubar_view.menu().actions()
        assert sum(action.isSeparator() for action in entries) == 6
        assert [action.text() for action in entries if action.menu() is not None] == ["Cutting Planes"]
        shortcuts = {action.text(): action.shortcut().toString() for action in entries if not action.shortcut().isEmpty()}
        assert shortcuts == {"Perspective": "1", "Top": "2", "Front": "3", "Right": "4", "Fit Scene": "H", "Focus Selected": "F"}
        modes = {mode: _menu_action(viewer, "View", mode.value) for mode in RenderMode}
        assert modes[RenderMode.LIT].text() == "Shaded"
        assert all(action.isCheckable() for action in modes.values())
        assert [mode for mode, action in modes.items() if action.isChecked()] == [RenderMode.FLAT]
        modes[RenderMode.WIREFRAME].trigger()
        modes[RenderMode.WIREFRAME].trigger()
        assert viewer.render_mode is RenderMode.WIREFRAME and modes[RenderMode.WIREFRAME].isChecked()
        viewer.set_render_mode(RenderMode.LIT)
        assert [mode for mode, action in modes.items() if action.isChecked()] == [RenderMode.LIT]
    finally:
        viewer.window.close()


def test_native_render_modes_change_pixels_and_wireframe_pick_targets(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    mesh = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [[0, 1, 2, 3]])
    scene = Scene()
    target = scene.add(mesh, facecolor=Color.red(), edgecolor=Color.blue(), show_edges=False, show_vertices=False)
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, show_grid=False)))
    viewer.save_document(tmp_path / "modes.compasscene")
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        shaded_action = _menu_action(viewer, "View", "Shaded")
        assert shaded_action.isChecked()
        _menu_action(viewer, "View", "Flat Color").trigger()
        flat = viewport.grabFramebuffer()
        assert flat.pixelColor(flat.rect().center()).getRgb()[:3] == (255, 0, 0)

        shaded_action.trigger()
        assert shaded_action.isChecked()
        shaded = viewport.grabFramebuffer()
        red = shaded.pixelColor(shaded.rect().center()).red()
        assert 0 < red < 255

        _menu_action(viewer, "View", "Wireframe").trigger()
        wireframe = viewport.grabFramebuffer()
        assert wireframe.pixelColor(wireframe.rect().center()) == wireframe.pixelColor(0, 0)
        pixels = _pixels(wireframe).reshape(wireframe.height(), wireframe.width(), 4)
        blue = np.argwhere(np.all(pixels[:, :, :3] == [0, 0, 255], axis=2))
        assert len(blue) > 30
        y, x = blue.mean(axis=0)
        right = blue[blue[:, 1] > x]
        edge = right[np.abs(right[:, 0] - y).argmin()]
        y, x = (edge + 0.5) / viewport.devicePixelRatioF()

        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)))
        assert viewer.selected_object_guid == target.guid
        selected_pixels = _pixels(viewport.grabFramebuffer())[:, :3].astype(int)
        assert np.count_nonzero(np.all(np.abs(selected_pixels - [204, 204, 51]) <= 1, axis=1)) > 30
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guid is None
        assert target.show_faces and not target.show_edges and not viewer.has_unsaved_changes
        assert viewer.view is View.TOP
    finally:
        window.close()


def test_native_cutting_plane_menu_updates_preview_and_picking(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [[0, 1, 2, 3]])
    target = scene.add(mesh, facecolor=Color.blue(), show_edges=False, show_vertices=False)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))

    class CutMenu:
        def register(self, registry):
            registry.set_layout(WindowLayout(menus=(Menu("View", register_cut_plane_actions(registry)),)))

    viewer = Viewer(SceneDocument(scene), config=config, extensions=(CutMenu(),))
    window, viewport = viewer.window, viewer._viewport
    edit = _menu_action(viewer, "View", "Cutting Planes…")
    clear = _menu_action(viewer, "View", "Hide All Cutting Planes")

    def activate_mode(mode, *, reverse=False):
        def set_dialog():
            dialog = application.activeModalWidget()
            dialog.findChild(QComboBox).setCurrentText(mode.value)
            if reverse:
                flip = next(button for button in dialog.findChildren(QPushButton) if button.text() == "Reverse Normal")
                QTest.mouseClick(flip, Qt.MouseButton.LeftButton)
            QTest.keyClick(dialog, Qt.Key.Key_Return)

        QTimer.singleShot(0, set_dialog)
        edit.trigger()
        assert viewer.cut_mode is mode

    def pixels():
        return _pixels(viewport.grabFramebuffer())[:, :3]

    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        archive = tmp_path / "cut.compasscene"
        viewer.save_document(archive)
        assert not clear.isEnabled()
        blue = np.count_nonzero(np.all(pixels() == [0, 0, 255], axis=1))
        assert blue > 1000

        activate_mode(CutMode.SECTION)
        assert clear.isEnabled()
        section = pixels()
        assert not np.any(np.all(section == [0, 0, 255], axis=1))
        assert np.count_nonzero(np.all(np.abs(section.astype(int) - [217, 71, 20]) <= 1, axis=1)) > 50
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guid == target.guid
        viewer.select_object(None)

        activate_mode(CutMode.CLIP, reverse=True)
        assert viewer.cut_plane.normal.x == -1
        clipped = pixels()
        clipped_blue = np.count_nonzero(np.all(clipped == [0, 0, 255], axis=1))
        assert 0.45 * blue < clipped_blue < 0.55 * blue
        for sign in (-1, 1):
            position = viewport.rect().center() + QPoint(sign * viewport.width() // 8, 0)
            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=position)
            assert viewer.selected_object_guid == (target.guid if sign > 0 else None)

        clear.trigger()
        assert viewer.cut_plane is None and not clear.isEnabled()
        assert len(viewer.cutting_planes) == 1 and not viewer.cutting_planes[0].enabled
        assert not viewer.has_unsaved_changes
        viewer.set_cut_plane(Plane.worldXY())
        viewer.open_document(archive)
        assert viewer.cut_mode is None and not clear.isEnabled()
    finally:
        window.close()


def test_cutting_planes_tab_edits_selected_plane_and_resizes_focus(tmp_path):
    scene = Scene()
    scene.add(Box(2, 2, 2))
    viewer = Viewer(SceneDocument(scene))
    viewer.save_document(tmp_path / "cutting-planes.compasscene")
    window = viewer.window
    dock = window.findChild(QDockWidget, "viewer.scene")
    tabs = window.findChild(QTabWidget, "viewerSidebarTabs")
    panel = tabs.widget(3)
    tree = panel.findChild(QTreeWidget, "viewerCutPlaneTree")
    settings = panel.findChild(QScrollArea, "viewerSettingsScroll")
    splitter = panel.findChild(QSplitter, "viewerCutPlaneSplitter")
    name = panel.findChild(QLineEdit, "cuttingPlane.name")
    offset = panel.findChild(QDoubleSpinBox, "cuttingPlane.offset")
    mode = panel.findChild(QComboBox, "cuttingPlane.mode")
    group = panel.findChild(QGroupBox)
    buttons = {button.text(): button for button in panel.findChildren(QPushButton)}
    assert "Add Section" not in buttons and "Add Clip" not in buttons
    menu = _menu_action(viewer, "View", "Cutting Planes").menu()
    actions = {action.text(): action for action in menu.actions() if not action.isSeparator()}
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        actions["Show Cutting Planes"].trigger()
        assert tabs.currentWidget() is panel
        tabs.setCurrentIndex(0)
        tab_bar = tabs.tabBar()
        QTest.mouseClick(tab_bar, Qt.MouseButton.LeftButton, pos=tab_bar.tabRect(3).center())
        assert tabs.currentWidget() is panel and settings.isVisible()
        assert not name.isVisible()
        assert not buttons["Remove"].isVisible() and not buttons["Apply"].isVisible()
        assert not actions["Remove Selected Plane"].isEnabled()

        actions["Add Section"].trigger()
        dock.hide()
        actions["Add Clip"].trigger()
        assert dock.isVisible() and tabs.currentWidget() is panel
        assert [tree.topLevelItem(index).text(1) for index in range(tree.topLevelItemCount())] == ["Section", "Clip"]
        section, clip = viewer.cutting_planes
        assert name.text() == clip.name and mode.currentText() == "Clip"
        footer = buttons["Apply"].parentWidget()
        assert footer is buttons["Remove"].parentWidget()
        assert footer.parentWidget() is group.parentWidget()
        assert footer.geometry().top() > group.geometry().bottom()
        assert buttons["Remove"].geometry().top() == buttons["Apply"].geometry().top()
        assert 0 <= buttons["Apply"].geometry().left() - buttons["Remove"].geometry().right() < 20
        assert footer.width() - buttons["Apply"].geometry().right() < 20

        menu.aboutToShow.emit()
        assert actions["Edit Settings…"].isEnabled()
        actions["Edit Settings…"].trigger()
        name.clear()
        menu.aboutToShow.emit()
        assert not actions["Apply Settings"].isEnabled()
        name.setText("Upper cut")
        offset.setValue(0.5)
        actions["Reverse Normal"].trigger()
        assert viewer.cutting_planes[1].plane.normal.x == 1 and offset.value() == -0.5
        menu.aboutToShow.emit()
        actions["Apply Settings"].trigger()
        restored_section, edited_clip = viewer.cutting_planes
        assert restored_section.guid == section.guid and restored_section.plane == section.plane
        assert edited_clip.guid == clip.guid and edited_clip.name == "Upper cut"
        assert edited_clip.plane.point.x == 0.5 and edited_clip.plane.normal.x == -1

        handle = splitter.handle(1)
        initial = splitter.sizes()
        center = handle.rect().center()
        end = center - QPoint(0, 55)
        QTest.mousePress(handle, Qt.MouseButton.LeftButton, pos=center)
        QTest.mouseMove(handle, end)
        QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=end)
        assert splitter.sizes()[1] >= initial[1] + 40

        row = tree.topLevelItem(0)
        QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=tree.visualItemRect(row).center())
        assert name.text() == section.name
        mode.setCurrentText("Clip")
        QTest.mouseClick(buttons["Apply"], Qt.MouseButton.LeftButton)
        assert tree.topLevelItem(0).text(1) == "Clip"
        row.setCheckState(0, Qt.CheckState.Unchecked)
        assert [entry.enabled for entry in viewer.cutting_planes] == [False, True]
        menu.aboutToShow.emit()
        assert actions["Show Selected Plane"].isEnabled() and not actions["Hide Selected Plane"].isEnabled()
        actions["Show Selected Plane"].trigger()
        assert all(entry.enabled for entry in viewer.cutting_planes)
        actions["Hide Selected Plane"].trigger()
        assert [entry.enabled for entry in viewer.cutting_planes] == [False, True]
        actions["Remove Selected Plane"].trigger()
        assert [entry.guid for entry in viewer.cutting_planes] == [clip.guid]
        actions["Add Section"].trigger()
        assert len(viewer.cutting_planes) == 2 and viewer.cutting_planes[-1].mode is CutMode.SECTION
        QTest.mouseClick(buttons["Remove"], Qt.MouseButton.LeftButton)
        assert [entry.guid for entry in viewer.cutting_planes] == [clip.guid]
        assert not viewer.has_unsaved_changes
        viewer.new_document()
        assert tree.topLevelItemCount() == 0 and not name.isVisible()
    finally:
        window.close()


def test_cutting_plane_menu_exports_the_selected_section_as_plane_aligned_svg(tmp_path, monkeypatch):
    scene = Scene()
    frame = Frame([12, 34, 56], [-1, 1, 0], [0, 0, 1])
    box = scene.add(Box(4, 2, 6, frame=frame))
    scene.add(Box(12, 12, 12, frame=frame))
    viewer = Viewer(SceneDocument(scene))
    destination = tmp_path / "oblique-section"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(destination), ""))
    menu = _menu_action(viewer, "View", "Cutting Planes").menu()
    export = _menu_action(viewer, "View", "Cutting Planes", "Export Selected Plane…")
    try:
        assert not export.isEnabled()
        viewer.select_object(box.guid)
        viewer.isolate_selected()
        cut = CuttingPlane(Plane(frame.point, frame.normal), CutMode.SECTION, "Oblique & isolated", enabled=False)
        other = CuttingPlane(Plane([0, 0, 0], [0, 0, 1]), CutMode.CLIP, "Other plane")
        viewer.set_cutting_planes([cut, other])
        camera = viewer.camera_settings
        menu.aboutToShow.emit()
        assert export.isEnabled()
        export.trigger()

        svg = parse(destination.with_suffix(".svg")).getroot()
        ns = {"svg": "http://www.w3.org/2000/svg"}
        assert svg.findtext("svg:title", namespaces=ns) == cut.name
        assert float(svg.attrib["width"]) == 1200
        (path,) = svg.findall("svg:g/svg:path", ns)
        points = np.array([float(token) for token in path.attrib["d"].split() if token not in {"M", "L"}]).reshape(-1, 2)
        np.testing.assert_allclose(np.ptp(points, axis=0), [4, 2], atol=1e-5)
        assert viewer.camera_settings == camera and viewer.selected_object_guids == (box.guid,)
        assert [entry.enabled for entry in viewer.cutting_planes] == [False, True]
    finally:
        viewer.window.close()


def test_section_svg_exports_line_styles_and_a_fill_with_a_hole(tmp_path):
    scene = Scene()
    scene.add(Torus(1.0, 0.35), uresolution=24, vresolution=16)
    viewer = Viewer(SceneDocument(scene))
    cut = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Ring", line_weight=6, line_color=(0, 0.5, 1), fill_color=(1, 1, 0))
    path = tmp_path / "ring.svg"
    try:
        viewer.set_cutting_planes([cut])
        viewer.export_cutting_plane(cut.guid, path)
        svg = parse(path).getroot()
        ns = {"svg": "http://www.w3.org/2000/svg"}
        fills, strokes = svg.findall("svg:g", ns)
        assert fills.attrib == {"fill": "#ffff00", "fill-rule": "evenodd"}
        (fill,) = fills.findall("svg:path", ns)
        assert fill.attrib["d"].count("M ") == 2
        assert fill.attrib["d"].count(" Z") == 2
        assert strokes.attrib["stroke"] == "#0080ff"
        scale = float(svg.attrib["width"]) / float(svg.attrib["viewBox"].split()[2])
        assert float(strokes.attrib["stroke-width"]) * scale == pytest.approx(6)
    finally:
        viewer.window.close()


def test_native_cutting_plane_style_controls_update_viewport_and_clip_export(application, tmp_path, monkeypatch):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs native Qt with OpenGL.")

    scene = Scene()
    scene.add(Box(2, 2, 1), color=Color.green(), show_edges=False)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    cut = CuttingPlane(Plane.worldXY(), CutMode.CLIP, "Clip")
    viewer.set_cutting_planes([cut])
    viewer.run_action("viewer.edit_cut_plane")
    window, viewport = viewer.window, viewer._viewport
    settings = window.findChild(QWidget, "viewerCutPlaneSettings")
    swatches = iter((QColor("#ff00ff"), QColor("#00bfff")))
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: next(swatches))
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        settings.findChild(QDoubleSpinBox, "cuttingPlane.lineWeight").setValue(6)
        settings.findChild(QPushButton, "cuttingPlane.lineColor").click()
        settings.findChild(QPushButton, "cuttingPlane.fillColor").click()
        assert viewer.cutting_planes[0] == cut
        viewer.run_action("viewer.apply_cut_plane")
        (styled,) = viewer.cutting_planes
        assert styled.line_weight == 6 and styled.line_color == (1, 0, 1)
        assert styled.fill_color == pytest.approx((0, 191 / 255, 1))
        assert styled.guid == cut.guid

        image = viewport.grabFramebuffer()
        assert image.pixelColor(image.rect().center()).getRgb()[:3] == (0, 191, 255)
        assert np.count_nonzero(np.all(_pixels(image)[:, :3] == (255, 0, 255), axis=1)) > 60
        path = tmp_path / "styled.png"
        viewer.export_cutting_plane(cut.guid, path, size=(400, 300))
        image = QImage(str(path))
        assert image.pixelColor(image.rect().center()).getRgb()[:3] == (0, 191, 255)
        assert np.count_nonzero(np.all(_pixels(image)[:, :3] == (255, 0, 255), axis=1)) > 60

        clear = next(button for button in settings.findChildren(QPushButton) if button.text() == "Clear")
        clear.click()
        viewer.run_action("viewer.apply_cut_plane")
        assert viewer.cutting_planes[0].fill_color is None
    finally:
        window.close()


def test_native_clip_export_renders_retained_geometry_in_both_projections(application, tmp_path, monkeypatch):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs native Qt with OpenGL.")

    scene = Scene()
    scene.add(Box(1.2, 1.6, 1, frame=Frame([-1, 0, 0])), color=Color.red(), show_edges=False)
    scene.add(Box(1.2, 1.6, 0.3, frame=Frame([1, 0, -4])), color=Color.blue(), show_edges=False)
    scene.add(Box(1.6, 1.6, 1, frame=Frame([0, 0, 3])), color=Color.green(), show_edges=False)
    config = ViewerConfig(viewport=ViewportConfig(initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    cut = CuttingPlane(Plane.worldXY(), CutMode.CLIP, "Floor clip")
    viewer.set_cutting_planes([cut])
    orthographic = tmp_path / "orthographic.png"
    perspective = tmp_path / "perspective.png"
    monkeypatch.setattr(QInputDialog, "getItem", lambda *args, **kwargs: ("Perspective", True))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(perspective), ""))
    monkeypatch.setattr(QMessageBox, "critical", lambda _parent, title, message: pytest.fail(f"{title}\n{message}"))
    try:
        viewer.export_cutting_plane(cut.guid, orthographic)
        viewer.window.show()
        assert QTest.qWaitForWindowExposed(viewer.window, 4000)
        camera = viewer.camera_settings
        before_export = viewer._viewport.grabFramebuffer()
        _menu_action(viewer, "View", "Cutting Planes", "Export Selected Plane…").trigger()
        assert viewer.camera_settings == camera
        assert before_export == viewer._viewport.grabFramebuffer()

        blue_counts = []
        for path in (orthographic, perspective):
            image = QImage(str(path))
            assert (image.width(), image.height()) == (1600, 1200)
            pixels = _pixels(image)[:, :3]
            assert np.count_nonzero(np.all(pixels == [255, 0, 0], axis=1)) > 1000
            assert not np.any(np.all(pixels == [0, 255, 0], axis=1))
            blue_counts.append(np.count_nonzero(np.all(pixels == [0, 0, 255], axis=1)))
        assert 1000 < blue_counts[1] < blue_counts[0] / 2
    finally:
        viewer.window.close()


def test_scene_and_data_sidebar_actions_are_available_from_menus(monkeypatch):
    scene = Scene()
    group = scene.add_group("Assembly")
    anchor = Point(1, 0, 0, name="Anchor")
    original = scene.add(anchor, transformation=Translation.from_vector([2, 0, 0]))
    reference = group.add(Point(0, 0, 0), name="Reference")
    viewer = Viewer(SceneDocument(scene))
    try:
        add = _menu_action(viewer, "Data", "Add to Scene")
        assert not add.isEnabled()
        viewer.select_items((anchor.guid,))
        assert add.isEnabled()
        add.trigger()
        assert viewer.selected_object_guid != original.guid
        assert scene.object(viewer.selected_object_guid).item is anchor
        assert viewer.editor.undo()

        viewer.select_object(original.guid)
        monkeypatch.setattr(QInputDialog, "getText", lambda *args, **kwargs: ("Survey marker", True))
        _menu_action(viewer, "Scene", "Rename Selected…").trigger()
        assert original.name == "Survey marker"
        monkeypatch.setattr(QInputDialog, "getItem", lambda *args, **kwargs: ("Before Reference in Assembly", True))
        _menu_action(viewer, "Scene", "Move Selected…").trigger()
        assert group.children == (original, reference)
        assert viewer.editor.undo() and original.parent is scene.root

        _menu_action(viewer, "Scene", "Edit Object Settings…").trigger()
        tabs = viewer.window.findChild(QTabWidget, "viewerSidebarTabs")
        assert tabs.currentIndex() == 0
        matrix = "[[1, 0, 0, 8], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]"
        monkeypatch.setattr(QInputDialog, "getMultiLineText", lambda *args, **kwargs: (matrix, True))
        _menu_action(viewer, "Scene", "Edit Transformation Matrix…").trigger()
        assert original.transformation.translation_vector.x == 8
        assert viewer.editor.undo() and original.transformation.translation_vector.x == 2
        _menu_action(viewer, "Scene", "Reset Transformation").trigger()
        assert original.transformation is None
        assert viewer.editor.undo() and original.transformation.translation_vector.x == 2

        _menu_action(viewer, "Edit", "Hide Selected").trigger()
        assert not original.show
        _menu_action(viewer, "Edit", "Show Selected").trigger()
        assert original.show
    finally:
        viewer.window.close()


def test_native_ghosted_blends_faces_strokes_and_markers_in_depth_order(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene()
    quad = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [[0, 1, 2, 3]])
    scene.add(quad, facecolor=Color.red(), transformation=Translation.from_vector([0, 0, 0.25]))
    line = scene.add(Line([-0.6, -0.4, 0], [0.6, -0.4, 0]), color=Color.green(), linewidth=12)
    scene.add(Point(0.4, 0.4, 0.5), color=Color.yellow(), pointsize=14)
    scene.add(quad, facecolor=Color.blue(), transformation=Translation.from_vector([0, 0, -0.25]))
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, background=(0, 0, 0), show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    window = viewer.window
    viewport = viewer._viewport
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        action = _menu_action(viewer, "View", "Ghosted")
        action.trigger()
        assert action.isChecked() and viewer.render_mode is RenderMode.GHOSTED
        image = viewport.grabFramebuffer()
        matrix = viewport._camera.matrix(viewport.width(), viewport.height())

        def sample(xyz):
            clip = matrix @ np.array([*xyz, 1])
            x, y = clip[:2] / clip[3]
            px = round((x + 1) * image.width() / 2)
            py = round((1 - y) * image.height() / 2)
            return image.pixelColor(px, py).getRgb()

        np.testing.assert_allclose(sample((0, 0, 0)), (128, 0, 64, 255), atol=2)
        np.testing.assert_allclose(sample((0, -0.4, 0)), (128, 64 * channel_color(line, "linecolor").g, 32, 255), atol=2)
        np.testing.assert_allclose(sample((0.4, 0.4, 0.5)), (191, 128, 32, 255), atol=2)

        viewer.set_render_mode(RenderMode.FLAT)
        assert not action.isChecked()
        flat = viewport.grabFramebuffer()
        assert flat.pixelColor(flat.rect().center()).getRgb() == (255, 0, 0, 255)
    finally:
        window.close()


def test_viewer_dialogs_follow_active_appearance(application, masonry_document):
    from PySide6.QtWidgets import QVBoxLayout

    viewer = Viewer(masonry_document, config=ViewerConfig(appearance="dark"))
    window = viewer.window
    dock = window.findChild(QDockWidget, "viewer.scene")
    dialog = QDialog(dock.widget())
    layout = QVBoxLayout(dialog)
    field = QLineEdit("Text")
    editor = QPlainTextEdit("Notes")
    button = QPushButton("Apply")
    layout.addWidget(field)
    layout.addWidget(editor)
    layout.addWidget(button)
    foreign = QDialog()
    foreign_color = foreign.palette().color(QPalette.ColorRole.Window)
    if application.platformName() in {"cocoa", "windows", "xcb"}:
        window.show()
    dialog.show()
    try:
        for appearance, theme in (("dark", DARK_THEME), ("light", LIGHT_THEME)):
            viewer.set_appearance(appearance)
            application.processEvents()
            assert dialog.grab().toImage().pixelColor(4, 4) == QColor(theme.window)
            assert field.palette().color(QPalette.ColorRole.Text) == QColor(theme.text)
            assert editor.viewport().grab().toImage().pixelColor(2, 2) == QColor(theme.panel)
            assert button.palette().color(QPalette.ColorRole.ButtonText) == QColor(theme.text)
            assert foreign.palette().color(QPalette.ColorRole.Window) == foreign_color
            assert not foreign.testAttribute(Qt.WidgetAttribute.WA_WindowPropagation)
    finally:
        dialog.close()
        foreign.close()
        window.close()


def test_native_picker_dialogs_use_viewer_appearance(application, masonry_document):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check verifies the widget dialog is used in place of the operating system picker.")

    viewer = Viewer(masonry_document, config=ViewerConfig(appearance="dark"))
    window = viewer.window
    window.show()
    try:
        pickers = (
            (lambda: QFileDialog.getOpenFileName(window, "Open"), QFileDialog.Option.DontUseNativeDialog),
            (lambda: QColorDialog.getColor(QColor("red"), window, "Color"), QColorDialog.ColorDialogOption.DontUseNativeDialog),
            (lambda: QMessageBox.warning(window, "Warning", "Review the model"), QMessageBox.Option.DontUseNativeDialog),
        )
        for open_dialog, option in pickers:
            snapshot = []

            def inspect_and_close():
                dialog = application.activeModalWidget()
                if dialog is not None:
                    try:
                        snapshot.append((dialog.testOption(option), dialog.grab().toImage().pixelColor(4, 4)))
                    finally:
                        dialog.reject()

            QTimer.singleShot(0, inspect_and_close)
            open_dialog()
            assert snapshot == [(True, QColor(DARK_THEME.window))]
    finally:
        window.close()


def test_theme_switch_updates_toolbar_and_native_menu_icons(masonry_document):
    viewer = Viewer(masonry_document, config=ViewerConfig(appearance="light"))
    toolbar = viewer.window.findChild(QToolBar)
    toolbar_action = toolbar.actions()[0]
    menu_action = _menu_action(viewer, "File", "Open Document…")
    try:
        for appearance, theme in (("light", LIGHT_THEME), ("dark", DARK_THEME), ("light", LIGHT_THEME)):
            viewer.set_appearance(appearance)
            color = QColor(theme.text).getRgb()
            for action in (toolbar_action, menu_action):
                icon = action.icon()
                assert icon.isMask()
                pixels = _pixels(icon.pixmap(QSize(20, 20), 2.0).toImage())
                assert np.any(np.all(pixels == color, axis=1))
    finally:
        viewer.window.close()


def test_native_sidebar_background_and_text_follow_theme_changes(application):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native desktop window.")

    scene = Scene()
    point = scene.add(Point(0, 0, 0), name="Survey point")
    note = scene.add_annotation(TextAnnotation("Survey", (0, 0, 0)))
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(appearance="dark"))
    window = viewer.window
    dock = window.findChild(QDockWidget, "viewer.scene")
    tree = dock.findChild(QTreeWidget, "viewerSceneTree")
    tabs = dock.findChild(QTabWidget, "viewerSidebarTabs")
    scene_panel, data_panel, annotations, cutting_planes = (tabs.widget(index) for index in range(4))
    scene_splitter = scene_panel.findChild(QSplitter, "viewerSceneSplitter")
    data_splitter = tabs.findChild(QSplitter, "viewerDataSplitter")
    annotation_splitter = annotations.findChild(QSplitter, "viewerAnnotationSplitter")
    cut_splitter = cutting_planes.findChild(QSplitter, "viewerCutPlaneSplitter")
    scene_handle = scene_splitter.handle(1)
    data_handle = data_splitter.handle(1)
    annotation_handle = annotation_splitter.handle(1)
    cut_handle = cut_splitter.handle(1)
    settings = scene_panel.findChild(QScrollArea)
    viewer.select_object(point.guid)
    viewer.select_annotations((note.guid,))
    viewer.set_cutting_planes([CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Survey section")])
    canvas = settings.widget()
    inspector = canvas.findChild(QWidget, "viewerObjectSettings")
    name_field = inspector.findChild(QLineEdit, "object.name")
    annotation_tree = annotations.findChild(QTreeWidget, "viewerAnnotationTree")
    annotation_scroll = annotations.findChild(QScrollArea)
    annotation_canvas = annotation_scroll.widget()
    annotation_inspector = annotation_canvas.findChild(QWidget, "viewerAnnotationSettings")
    annotation_info = next(group for group in annotation_inspector.findChildren(QGroupBox) if group.title() == "Info")
    data_table = data_panel.findChild(QTableWidget, "viewerDataTable")
    data_details = data_panel.findChild(QTextBrowser, "viewerDataDetails")
    cut_tree = cutting_planes.findChild(QTreeWidget, "viewerCutPlaneTree")
    cut_canvas = cutting_planes.findChild(QScrollArea).widget()
    cut_group = cutting_planes.findChild(QGroupBox)
    cut_buttons = [button for button in cutting_planes.findChildren(QPushButton) if button.text() in {"Remove", "Apply"}]
    assert len(cut_buttons) == 2
    tabs.setCurrentWidget(scene_panel)
    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert QTest.qWaitForWindowActive(window, 4000)
        assert not isinstance(inspector, QGroupBox)
        assert not isinstance(annotation_inspector, QGroupBox)
        assert annotations.findChild(QPushButton, "groupSelectedAnnotations") is None
        inset = canvas.rect().adjusted(8, 8, -8, -8)
        assert inspector.geometry() == inset
        settings.ensureWidgetVisible(name_field)
        for appearance, theme in (("dark", DARK_THEME), ("light", LIGHT_THEME), ("dark", DARK_THEME)):
            viewer.set_appearance(appearance)
            tree_color = QColor(theme.sidebar_tree or theme.panel)
            settings_color = QColor(theme.sidebar_settings or theme.panel)
            group_color = QColor(theme.sidebar_group or theme.panel)
            header_color = QColor(theme.sidebar_header or theme.window)
            button_color = QColor(theme.sidebar_button or theme.window)
            assert group_color != settings_color
            assert button_color != settings_color
            assert header_color not in (tree_color, QColor(theme.panel))
            assert all(splitter.handleWidth() == theme.sidebar_divider_width for splitter in (scene_splitter, data_splitter, annotation_splitter, cut_splitter))
            pixels = _pixels(tree.viewport().grab().toImage())[:, :3]
            assert np.count_nonzero(np.all(pixels == tree_color.getRgb()[:3], axis=1)) > len(pixels) / 2
            settings_pixels = _pixels(settings.viewport().grab().toImage())[:, :3]
            assert np.any(np.all(settings_pixels == settings_color.getRgb()[:3], axis=1))
            assert np.any(np.all(settings_pixels == group_color.getRgb()[:3], axis=1))

            assert np.any(np.all(settings_pixels == QColor(theme.text).getRgb()[:3], axis=1))
            pixels = _pixels(tree.viewport().grab().toImage())[:, :3]
            assert np.any(np.all(pixels == QColor(theme.accent).getRgb()[:3], axis=1))

            assert canvas.grab().toImage().pixelColor(2, 2) == settings_color
            tree.setFocus()
            field_image = name_field.grab().toImage()
            center_x = field_image.width() // 2
            assert field_image.pixelColor(center_x, 0) == QColor(theme.divider)
            assert field_image.pixelColor(center_x, field_image.height() - 1) == QColor(theme.divider)
            assert field_image.pixelColor(field_image.width() * 3 // 4, field_image.height() // 2) == QColor(theme.window)

            name_field.setFocus()
            assert name_field.grab().toImage().pixelColor(center_x, 0) == QColor(theme.accent)

            scene_divider = scene_handle.grab().toImage()
            tabs.setCurrentWidget(data_panel)
            assert data_table.viewport().grab().toImage().pixelColor(2, 2) == QColor(theme.panel)
            assert data_details.viewport().grab().toImage().pixelColor(2, 2) == settings_color
            header_pixels = _pixels(data_table.horizontalHeader().grab().toImage())[:, :3]
            assert np.count_nonzero(np.all(header_pixels == header_color.getRgb()[:3], axis=1)) > len(header_pixels) / 2
            data_divider = data_handle.grab().toImage()
            tabs.setCurrentWidget(annotations)
            annotation_divider = annotation_handle.grab().toImage()
            annotation_pixels = _pixels(annotation_tree.viewport().grab().toImage())[:, :3]
            assert np.count_nonzero(np.all(annotation_pixels == tree_color.getRgb()[:3], axis=1)) > len(annotation_pixels) / 2
            assert annotation_canvas.grab().toImage().pixelColor(2, 2) == settings_color
            assert annotation_inspector.grab().toImage().pixelColor(2, 2) == settings_color
            header_pixels = _pixels(annotation_tree.header().grab().toImage())[:, :3]
            assert np.count_nonzero(np.all(header_pixels == header_color.getRgb()[:3], axis=1)) > len(header_pixels) / 2
            info_image = annotation_info.grab().toImage()
            assert info_image.pixelColor(0, info_image.height() // 2) == QColor(theme.divider)
            assert info_image.pixelColor(round(4 * info_image.devicePixelRatio()), info_image.height() // 2) == group_color

            tabs.setCurrentWidget(cutting_planes)
            cut_divider = cut_handle.grab().toImage()
            for divider in (scene_divider, data_divider, annotation_divider, cut_divider):
                assert divider.height() == data_divider.height()
                assert divider.pixelColor(divider.rect().center()) == QColor(theme.divider)
            header_pixels = _pixels(cut_tree.header().grab().toImage())[:, :3]
            assert np.count_nonzero(np.all(header_pixels == header_color.getRgb()[:3], axis=1)) > len(header_pixels) / 2
            assert cut_canvas.grab().toImage().pixelColor(2, 2) == settings_color
            group_image = cut_group.grab().toImage()
            assert group_image.pixelColor(round(4 * group_image.devicePixelRatio()), group_image.height() // 2) == group_color
            for button in cut_buttons:
                pixels = _pixels(button.grab().toImage())[:, :3]
                assert np.count_nonzero(np.all(pixels == button_color.getRgb()[:3], axis=1)) > len(pixels) / 2
            for field in cutting_planes.findChildren(QDoubleSpinBox):
                editor = field.findChild(QLineEdit)
                pixels = _pixels(editor.grab().toImage())[:, :3]
                assert np.count_nonzero(np.all(pixels == QColor(theme.window).getRgb()[:3], axis=1)) > len(pixels) / 2
                assert np.any(np.all(pixels == QColor(theme.text).getRgb()[:3], axis=1))
                assert editor.contentsRect().width() >= editor.fontMetrics().horizontalAdvance("-1.000000")
            tabs.setCurrentWidget(scene_panel)

        tabs.setCurrentWidget(annotations)
        initial = annotation_splitter.sizes()
        center = annotation_handle.rect().center()
        end = center - QPoint(0, 40)
        QTest.mousePress(annotation_handle, Qt.MouseButton.LeftButton, pos=center)
        QTest.mouseMove(annotation_handle, end)
        QTest.mouseRelease(annotation_handle, Qt.MouseButton.LeftButton, pos=end)
        assert annotation_splitter.sizes()[1] >= initial[1] + 30
    finally:
        window.close()


def test_native_scene_tree_geometry_icons_and_group_disclosure(application):
    """Verify the rendered scene icons and branch mouse targets in both themes."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native desktop window.")

    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Assembly")
    group.add(Box(1, 1, 1).to_polygonal_surface().to_mesh(), name="Mesh")
    group.add(Point(0, 0, 0), name="Point")
    group.add(Line([0, 0, 0], [1, 0, 0]), name="Line")
    group.add(Circle(1.0), name="Circle")
    group.add(Arc(1, 0, pi), name="Arc")
    group.add(Ellipse(1, 0.5), name="Ellipse")
    group.add(Parabola(0.7), name="Parabola")
    group.add(Hyperbola(0.6, 0.35), name="Hyperbola")
    group.add(Frame.worldXY(), name="Frame")
    group.add(Plane.worldXY(), name="Plane")
    group.add(Vector(1, 2, 3), name="Vector")
    group.add(Polyline([[0, 0, 0], [1, 1, 0], [2, 0, 0]]), name="Polyline")
    group.add(Polygon([[0, 0, 0], [1, 0, 0], [0, 1, 0]]), name="Polygon")
    group.add(Box(1).to_polygonal_surface(), name="Polygonal surface")
    group.add(Bezier([[0, 0, 0], [1, 2, 0], [2, 0, 0]]), name="Bézier")
    group.add(PlanarSurface(), name="Planar surface")
    group.add(Box(), name="Box")
    viewer = Viewer(SceneDocument(scene))
    window = viewer.window
    tree = window.findChild(QTreeWidget, "viewerSceneTree")
    branch = tree.topLevelItem(0)
    children = [branch.child(i) for i in range(branch.childCount())]

    window.show()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert branch.icon(0).isNull()
        assert [child.text(0) for child in children] == [
            "Mesh",
            "Point",
            "Line",
            "Circle",
            "Arc",
            "Ellipse",
            "Parabola",
            "Hyperbola",
            "Frame",
            "Plane",
            "Vector",
            "Polyline",
            "Polygon",
            "Polygonal surface",
            "Bézier",
            "Planar surface",
            "Box",
        ]
        for appearance, theme in (("dark", DARK_THEME), ("light", LIGHT_THEME), ("dark", DARK_THEME)):
            viewer.set_appearance(appearance)
            masks = set()
            for child in children:
                icon = child.icon(0)
                for mode, color in ((QIcon.Mode.Normal, theme.text), (QIcon.Mode.Selected, theme.accent_text)):
                    pixels = _pixels(icon.pixmap(tree.iconSize(), 2.0, mode).toImage())
                    assert np.any(np.all(pixels == QColor(color).getRgb(), axis=1))
                masks.add((pixels[:, 3] > 0).tobytes())
            assert len(masks) == len(children)

            row = tree.visualItemRect(branch)
            indicator = row.adjusted(-tree.indentation(), 0, -row.width(), 0)
            expanded = tree.viewport().grab(indicator).toImage()
            text = QColor(theme.text).getRgb()
            assert np.any(np.all(_pixels(expanded) == text, axis=1))
            QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=indicator.center())
            assert not branch.isExpanded()
            collapsed = tree.viewport().grab(indicator).toImage()
            assert np.any(np.all(_pixels(collapsed) == text, axis=1))
            assert expanded != collapsed
            QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=indicator.center())
            assert branch.isExpanded()

            row = tree.visualItemRect(children[1])
            icon_rect = QRect(row.x(), row.y(), tree.iconSize().width() + 4, row.height())
            assert np.any(np.all(_pixels(tree.viewport().grab(icon_rect).toImage()) == text, axis=1))
            viewer.select_object(group.children[1].guid)
            selected = _pixels(tree.viewport().grab(icon_rect).toImage())
            assert np.any(np.all(selected == QColor(theme.accent_text).getRgb(), axis=1))
            viewer.select_objects(())

    finally:
        window.close()


@pytest.mark.parametrize("panel", ["scene", "annotations"])
def test_native_group_disclosure_uses_the_row_foreground_in_both_themes(application, panel):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native desktop window.")

    scene = Scene()
    if panel == "scene":
        group = scene.add_group("Assembly")
        group.add(Point(0, 0, 0))
        tree_name = "viewerSceneTree"
    else:
        if not hasattr(scene, "add_annotation_group"):
            pytest.skip("This check needs a Core checkout with annotation groups.")
        note = scene.add_annotation(TextAnnotation("Reference", (0, 0, 0)))
        group = scene.add_annotation_group("Notes", (note.guid,))
        tree_name = "viewerAnnotationTree"
    viewer = Viewer(SceneDocument(scene))
    window = viewer.window
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        if panel == "annotations":
            viewer.run_action("annotations.open")
        tree = window.findChild(QTreeWidget, tree_name)
        branch = tree.topLevelItem(0)
        select = viewer.select_objects if panel == "scene" else viewer.select_annotations
        for appearance, theme in (("light", LIGHT_THEME), ("dark", DARK_THEME), ("light", LIGHT_THEME)):
            viewer.set_appearance(appearance)
            for selection, foreground, background in (
                ((), theme.text, theme.sidebar_tree or theme.panel),
                ((group.guid,), theme.accent_text, theme.accent),
            ):
                select(selection)
                assert branch.isSelected() == bool(selection)
                row = tree.visualItemRect(branch)
                indicator = row.adjusted(-tree.indentation(), 0, -row.width(), 0)
                for expanded in (True, False):
                    assert branch.isExpanded() == expanded
                    pixels = _pixels(tree.viewport().grab(indicator).toImage())
                    assert np.count_nonzero(np.all(pixels == QColor(foreground).getRgb(), axis=1)) >= 6
                    assert np.count_nonzero(np.all(pixels == QColor(background).getRgb(), axis=1)) > len(pixels) / 2
                    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=indicator.center())
                assert branch.isExpanded()
    finally:
        window.close()


def test_native_sidebar_rail_highlights_only_the_active_icon(application, masonry_document):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native desktop window.")

    class SidebarUI:
        def register(self, registry):
            registry.add_panel(Panel("app.model", "Model", lambda _viewer: QLabel("Model"), icon=icon_resource("geometry_polyhedron")))
            registry.add_panel(Panel("app.scene", "Scene", lambda _viewer: QLabel("Scene"), icon=icon_resource("geometry_graph")))
            registry.set_layout(WindowLayout(left_sidebar_panels=("app.model", "app.scene")))

    viewer = Viewer(masonry_document, extensions=(SidebarUI(),))
    window = viewer.window
    rail = window.findChild(QToolBar, "viewerSidebarRail")
    buttons = [rail.widgetForAction(action) for action in rail.actions()]
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        for appearance, theme in (("light", LIGHT_THEME), ("dark", DARK_THEME)):
            viewer.set_appearance(appearance)
            muted = QColor(muted_sidebar_icon_color(theme)).getRgb()
            accent = QColor(theme.accent).getRgb()
            for selected in buttons:
                if not selected.isChecked():
                    QTest.mouseClick(selected, Qt.MouseButton.LeftButton)
                for button in buttons:
                    image = button.grab().toImage()
                    color = accent if button is selected else muted
                    assert np.any(np.all(_pixels(image) == color, axis=1))
                    left_edge = image.copy(0, 0, image.width() // 8, image.height())
                    assert not np.any(np.all(_pixels(left_edge) == accent, axis=1))
                assert selected.isChecked()
            QTest.mouseClick(buttons[-1], Qt.MouseButton.LeftButton)
            for button in buttons:
                assert not button.isChecked()
                assert np.any(np.all(_pixels(button.grab().toImage()) == muted, axis=1))
        viewer.toggle_panel("app.model")
        viewer.toggle_panel("app.scene")
        assert not viewer.is_panel_visible("app.model")
        assert viewer.is_panel_visible("app.scene")
        assert [button.isChecked() for button in buttons] == [False, True]
    finally:
        window.close()


def test_native_toolbar_uses_matching_background_and_icon_colors(application, masonry_document):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a composed native desktop window.")

    viewer = Viewer(masonry_document)
    window = viewer.window
    toolbar = window.findChild(QToolBar, "viewerTools")
    button = toolbar.widgetForAction(toolbar.actions()[0])
    window.show()
    window.raise_()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        assert button.isVisible()
        origin = button.mapTo(window, QPoint(0, 0))
        for appearance, theme in (("light", LIGHT_THEME), ("dark", DARK_THEME)):
            viewer.set_appearance(appearance)
            colors = [np.array(QColor(name).getRgb()[:3]) for name in (theme.window, theme.text)]
            for _ in range(10):
                QTest.qWait(100)
                screenshot = window.screen().grabWindow(window.winId())
                ratio = screenshot.devicePixelRatio()
                if screenshot.isNull():
                    continue
                crop = QRect(*(round(value * ratio) for value in (origin.x(), origin.y(), button.width(), button.height())))
                rgb = _pixels(screenshot.toImage().copy(crop))[:, :3].astype(int)
                if all(np.count_nonzero(np.all(np.abs(rgb - color) <= 2, axis=1)) > 30 for color in colors):
                    break
            else:
                pytest.fail(f"The {appearance} toolbar lacks contrast in the composed window.")
    finally:
        window.close()


def test_document_actions_save_and_confirm_replacement(tmp_path, monkeypatch, masonry_document):
    viewer = Viewer(masonry_document)
    path = tmp_path / "wall.compasscene"
    try:
        monkeypatch.setattr(QFileDialog, "exec", lambda dialog: QDialog.DialogCode.Accepted)
        monkeypatch.setattr(QFileDialog, "selectedFiles", lambda dialog: [str(path)])
        _menu_action(viewer, "File", "Save Document").trigger()
        assert viewer.document_path == path
        assert not viewer.has_unsaved_changes

        first = viewer.scene.objects[0]
        viewer.editor.execute(RenameObject(first.guid, "Revised"))
        assert viewer.has_unsaved_changes
        decision = QMessageBox.StandardButton.Cancel
        monkeypatch.setattr(QMessageBox, "question", lambda *args: decision)
        _menu_action(viewer, "File", "New Document").trigger()
        assert viewer.scene.objects[0] is first

        decision = QMessageBox.StandardButton.Save
        _menu_action(viewer, "File", "New Document").trigger()
        assert viewer.scene.objects == []
        assert viewer.document_path is None
        assert not viewer.has_unsaved_changes
        assert SceneFileStore().load(path).scene.objects[0].name == "Revised"
        assert not viewer.editor.undo()

        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(path), ""))
        _menu_action(viewer, "File", "Open Document…").trigger()
        assert viewer.scene.objects[0].name == "Revised"
        assert viewer.document_path == path
        assert not viewer.has_unsaved_changes
    finally:
        viewer.window.close()


def test_sidebar_actions_follow_the_extension_layout():
    class TwoSidebars:
        def register(self, registry):
            actions = register_sidebar_actions(registry)
            registry.add_panel(Panel("app.left", "Left", lambda viewer: QLabel("Left panel")))
            registry.add_panel(Panel("app.right", "Right", lambda viewer: QLabel("Right panel")))
            registry.set_layout(WindowLayout(menus=(Menu("View", actions),), left_panel="app.left", right_panel="app.right"))

    doc = SceneDocument(Scene(context="ViewerPrototype"))
    default = Viewer(doc)
    custom = Viewer(doc, extensions=[TwoSidebars()])
    try:
        assert not _menu_action(default, "View", "Toggle Left Sidebar").isEnabled()
        scene_dock = default.window.findChild(QDockWidget, "viewer.scene")
        scene_toggle = _menu_action(default, "View", "Toggle Right Sidebar")
        controls = QDockWidget.DockWidgetFeature.DockWidgetClosable | QDockWidget.DockWidgetFeature.DockWidgetFloatable
        assert not scene_dock.features() & controls
        assert scene_toggle.isEnabled() and not scene_dock.isHidden()
        scene_toggle.trigger()
        assert scene_dock.isHidden()
        scene_toggle.trigger()
        assert not scene_dock.isHidden()
        for side in ("left", "right"):
            dock = custom.window.findChild(QDockWidget, f"app.{side}")
            action = _menu_action(custom, "View", f"Toggle {side.title()} Sidebar")
            assert action.isEnabled() and not dock.isHidden()
            action.trigger()
            assert dock.isHidden()
            action.trigger()
            assert not dock.isHidden()
    finally:
        default.window.close()
        custom.window.close()


def test_document_history_menu_rewinds_and_fast_forwards(monkeypatch, tmp_path):
    """The Edit menu jumps through saved, hidden, and deleted document states."""
    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Assembly")
    point = group.add(Point(0, 0, 0), name="Point")
    viewer = Viewer(SceneDocument(scene))
    tree = viewer.window.findChild(QTreeWidget, "viewerSceneTree")
    viewer.select_object(point.guid)
    tree.topLevelItem(0).child(0).setText(0, "Control point")
    path = tmp_path / "history.compasscene"
    viewer.save_document(path)
    viewer.run_action("viewer.hide_selected")
    viewer.run_action("viewer.delete_selected")
    viewer.set_view(View.TOP)

    def interact(dialog):
        timeline = dialog.findChild(QListWidget)
        go = next(button for button in dialog.findChildren(QPushButton) if button.text() == "Go to State")
        assert [timeline.item(row).text() for row in range(timeline.count())] == [
            "Start of history",
            "Rename to 'Control point'  (Saved)",
            "Hide Selected",
            "Delete Selected  (Current)",
        ]
        assert not go.isEnabled()
        timeline.setCurrentRow(0)
        go.click()
        assert scene.object(point.guid) is point and point.show
        assert tree.topLevelItem(0).child(0).text(0) == "Point"
        assert viewer.has_unsaved_changes
        timeline.setCurrentRow(1)
        go.click()
        assert not viewer.has_unsaved_changes
        assert tree.topLevelItem(0).child(0).text(0) == "Control point"
        timeline.setCurrentRow(2)
        go.click()
        assert not point.show
        timeline.setCurrentRow(3)
        go.click()
        assert tree.topLevelItem(0).childCount() == 0
        assert viewer.view is View.TOP
        assert timeline.currentRow() == viewer.editor.history_position == 3
        return QDialog.DialogCode.Rejected

    try:
        monkeypatch.setattr(QDialog, "exec", interact)
        _menu_action(viewer, "Edit", "Document History…").trigger()
        assert viewer.editor.history_position == 3
        viewer.open_document(path)
        assert viewer.editor.history == ()
        assert not viewer.has_unsaved_changes
        assert tree.topLevelItem(0).child(0).text(0) == "Control point"
    finally:
        viewer.window.close()


def test_settings_actions_commit_dialog_values_and_cancel(monkeypatch, masonry_document):
    viewer = Viewer(masonry_document, config=ViewerConfig(appearance="light"))
    original_camera = viewer.camera_settings
    camera_action = _menu_action(viewer, "View", "Camera Settings…")
    camera_view = View.PERSPECTIVE

    def configure(dialog):
        match dialog.windowTitle():
            case "Camera Settings":
                for name, value in (
                    ("target_x", -2.5),
                    ("target_y", 3.25),
                    ("target_z", 4.5),
                    ("distance", 12.5),
                    ("yaw", 31.25),
                    ("pitch", -18.5),
                    ("field_of_view", 55),
                ):
                    dialog.findChild(QDoubleSpinBox, f"camera.{name}").setValue(value)
                dialog.findChild(QComboBox).setCurrentText(camera_view.value)
                for name in ("yaw", "pitch", "field_of_view"):
                    control = dialog.findChild(QDoubleSpinBox, f"camera.{name}")
                    assert control.isEnabled() == (camera_view == View.PERSPECTIVE)
            case "Grid Settings":
                dialog.findChild(QDoubleSpinBox).setValue(0.25)
                dialog.findChild(QSpinBox).setValue(20)
                dialog.findChild(QCheckBox).setChecked(False)
            case "Viewport Colors":
                next(button for button in dialog.findChildren(QPushButton) if button.accessibleName() == "Choose background color").click()
        return result

    try:
        result = QDialog.DialogCode.Rejected
        monkeypatch.setattr(QDialog, "exec", configure)
        camera_action.trigger()
        assert viewer.camera_settings == original_camera
        result = QDialog.DialogCode.Accepted
        camera_action.trigger()
        perspective = viewer.camera_settings
        assert perspective.view is View.PERSPECTIVE and perspective.field_of_view == 55
        assert perspective.target == (-2.5, 3.25, 4.5) and perspective.distance == 12.5
        assert (perspective.yaw, perspective.pitch) == pytest.approx((31.25, -18.5))

        camera_view = View.FRONT
        camera_action.trigger()
        assert viewer.camera_settings == perspective.with_view(View.FRONT)

        _menu_action(viewer, "View", "Grid Settings…").trigger()
        assert viewer.grid_settings == GridSettings(visible=False, spacing=0.25, steps=20)

        monkeypatch.setattr(QInputDialog, "getItem", lambda *args: ("Dark", True))
        _menu_action(viewer, "View", "Theme…").trigger()
        assert viewer.appearance == "dark"
        assert viewer.window.palette().color(QPalette.ColorRole.Window).name() == DARK_THEME.window.lower()

        monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("magenta"))
        _menu_action(viewer, "View", "Viewport Colors…").trigger()
        assert viewer.viewport_colors.background == (1, 0, 1)
        assert viewer.viewport_base_theme.background == DARK_THEME.background
    finally:
        viewer.window.close()


def test_camera_position_dialog_applies_distinct_position_and_target(monkeypatch):
    viewer = Viewer(SceneDocument(Scene()))
    initial = viewer.camera_settings
    action = _menu_action(viewer, "View", "Set Camera Position…")

    def configure(dialog):
        buttons = dialog.findChild(QDialogButtonBox)
        accept = buttons.button(QDialogButtonBox.StandardButton.Ok)
        for field in ("target", "position"):
            for axis, number in zip("xyz", (1, 2, 3), strict=True):
                dialog.findChild(QDoubleSpinBox, f"camera.{field}_{axis}").setValue(number)
        assert not accept.isEnabled()
        dialog.findChild(QDoubleSpinBox, "camera.position_x").setValue(7)
        assert accept.isEnabled()
        return result

    try:
        monkeypatch.setattr(QDialog, "exec", configure)
        result = QDialog.DialogCode.Rejected
        action.trigger()
        assert viewer.camera_settings == initial
        result = QDialog.DialogCode.Accepted
        action.trigger()
        settings = viewer.camera_settings
        assert settings.view is View.PERSPECTIVE
        assert settings.position == pytest.approx((7, 2, 3))
        assert settings.target == (1, 2, 3)
        assert settings.field_of_view == initial.field_of_view
        assert not viewer.has_unsaved_changes
    finally:
        viewer.window.close()


def test_camera_move_dialog_scrubs_and_restores_the_original_camera(monkeypatch):
    viewer = Viewer(SceneDocument(Scene()))
    try:
        _menu_action(viewer, "View", "Camera Move…")
        viewer.set_camera_position((5, 0, 3), (0, 0, 0))
        assert viewer.save_view("West")
        viewer.set_camera_position((0, 5, 3), (2, 0, 0))
        assert viewer.save_view("East")
        viewer.set_camera_position((-4, -4, 3), (0, 0, 0))
        original = viewer.camera_settings
        history = viewer.editor.history
        move = CameraMove(viewer.saved_views["West"], viewer.saved_views["East"], 2)

        def preview(dialog):
            position = dialog.findChild(QSlider, "cameraMove.position")
            position.setValue(500)
            assert viewer.camera_settings.target == move.sample(1).target
            assert viewer.camera_settings.yaw == pytest.approx(move.sample(1).yaw)
            dialog.findChild(QPushButton, "cameraMove.play").click()
            assert dialog.findChild(QTimer).isActive()
            return QDialog.DialogCode.Rejected

        monkeypatch.setattr(QDialog, "exec", preview)
        _menu_action(viewer, "View", "Camera Move…").trigger()
        assert viewer.camera_settings == original
        assert viewer.editor.history == history
    finally:
        viewer.window.close()


@pytest.mark.parametrize("video", (False, True), ids=("png", "mp4"))
def test_camera_move_dialog_fits_export_feedback_for_a_long_path(monkeypatch, tmp_path, video):
    viewer = Viewer(SceneDocument(Scene()))
    destination = tmp_path / ("camera-move-" * 12) / ("orbit.mp4" if video else "frames")
    try:
        assert viewer.save_view("Start")
        assert viewer.save_view("End")
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(destination), ""))
        monkeypatch.setattr(QFileDialog, "exec", lambda _: QDialog.DialogCode.Accepted)
        monkeypatch.setattr(QFileDialog, "selectedFiles", lambda _: [str(destination)])
        exported = []

        def export(move, path, *, fps):
            exported.append(path)
            return path

        monkeypatch.setattr(viewer, "export_camera_move_video" if video else "export_camera_move", export)

        def preview(dialog):
            dialog.show()
            QApplication.processEvents()
            initial_width = dialog.width()
            output = dialog.findChild(QLineEdit, "cameraMove.exportPath")
            assert output.isHidden()
            dialog.findChild(QPushButton, "cameraMove.exportVideo" if video else "cameraMove.export").click()
            QApplication.processEvents()

            message = "MP4 video saved." if video else "PNG frames saved."
            notice = next(label for label in dialog.findChildren(QLabel) if label.text() == message)
            assert notice.height() >= notice.heightForWidth(notice.width())
            assert dialog.width() == initial_width
            assert dialog.contentsRect().contains(output.geometry())
            assert output.isVisible() and output.isReadOnly()
            assert output.text() == str(destination)
            dialog.hide()
            return QDialog.DialogCode.Rejected

        monkeypatch.setattr(QDialog, "exec", preview)
        _menu_action(viewer, "View", "Camera Move…").trigger()
        assert exported == [destination]
    finally:
        viewer.window.close()


@pytest.mark.parametrize("backend", ("opengl", "pygfx"))
def test_native_camera_move_exports_images_at_the_output_aspect_ratio(application, tmp_path, backend):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs native Qt with OpenGL.")
    if backend == "pygfx":
        pytest.importorskip("pygfx")

    scene = Scene()
    scene.add(Box(1.0), color=Color.red(), show_edges=False)
    config = ViewerConfig(viewport=ViewportConfig(backend=backend, initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    try:
        original = viewer.camera_settings
        move = CameraMove(replace(original, target=(-0.25, 0, 0)), replace(original, target=(0.25, 0, 0)), 1)
        output = tmp_path / "frames"
        viewer.export_camera_move(move, output, size=(190, 250), fps=2)
        paths = sorted(output.glob("*.png"))
        assert len(paths) == 3
        centers = []
        for path in paths:
            frame = QImage(str(path))
            assert (frame.width(), frame.height()) == (190, 250)
            pixels = _pixels(frame).reshape(250, 190, 4)
            rows, columns = np.where(np.all(pixels[:, :, :3] == (255, 0, 0), axis=2))
            assert abs(np.ptp(rows) - np.ptp(columns)) <= 2
            centers.append(columns.mean())
        assert centers[0] > centers[1] > centers[2]
        assert viewer.camera_settings == original
        assert not viewer.editor.history
        with pytest.raises(FileExistsError):
            viewer.export_camera_move(move, output, size=(190, 250), fps=2)
    finally:
        viewer.window.close()


def test_camera_move_video_without_ffmpeg_preserves_destination(monkeypatch, tmp_path):
    monkeypatch.setattr("compas_desktop.desktop.drawing_video.which", lambda *args, **kwargs: None)
    viewer = Viewer(SceneDocument(Scene()))
    destination = tmp_path / "orbit.mp4"
    destination.write_bytes(b"previous video")
    try:
        camera = viewer.camera_settings
        with pytest.raises(RuntimeError, match="MP4 export needs FFmpeg"):
            viewer.export_camera_move_video(CameraMove(camera, camera, 1), destination)
        assert destination.read_bytes() == b"previous video"
        assert list(tmp_path.iterdir()) == [destination]
    finally:
        viewer.window.close()


@pytest.mark.parametrize("timed", [False, True])
@pytest.mark.parametrize("backend", ["opengl", "pygfx"])
def test_native_capture_animation_includes_scripted_updates_and_overlays(application, tmp_path, backend, timed):
    """Encode the current viewport after each callback, including its color scale."""
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop.")
    if backend == "pygfx":
        pytest.importorskip("pygfx")
    ffmpeg_folder = str(Path(sys.executable).resolve().parent)
    ffmpeg = which("ffmpeg") or which("ffmpeg", path=ffmpeg_folder)
    ffprobe = which("ffprobe") or which("ffprobe", path=ffmpeg_folder)
    if not ffmpeg or not ffprobe:
        pytest.skip("This check needs FFmpeg and ffprobe.")

    scene = Scene()
    mesh = Mesh.from_vertices_and_faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [[0, 1, 2, 3]])
    occurrence = scene.add(mesh, show_edges=False, show_vertices=False)
    config = ViewerConfig(viewport=ViewportConfig(backend=backend, initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    colors = (Color.red(), Color.green(), Color.blue())
    updates = []

    def update(index):
        updates.append(index)
        color = colors[index]
        viewer.color_mesh_vertices(occurrence, "x", colormap=ColorMap.from_two_colors(color, color), show_legend=True)

    try:
        viewer.window.resize(901, 601)
        viewer.window.show()
        assert QTest.qWaitForWindowExposed(viewer.window, 4000)
        if timed:
            destination = tmp_path / "animated.mp4"
            viewer.on(interval=20, frames=3, capture=destination.with_suffix(""), fps=12)(update)
            for _ in range(100):
                if destination.is_file():
                    break
                QTest.qWait(20)
        else:
            destination = viewer.capture_animation(tmp_path / "animated", update, frames=3, fps=12)
        assert destination == tmp_path / "animated.mp4" and updates == [0, 1, 2]
        (stream,) = loads(check_output([ffprobe, "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(destination)]))["streams"]
        width, height = stream["width"], stream["height"]
        viewport = viewer.window.centralWidget()
        ratio = viewport.devicePixelRatioF()
        w, h = round(viewport.width() * ratio), round(viewport.height() * ratio)
        assert (width, height) == (w + w % 2, h + h % 2)
        assert stream["codec_name"] == "h264" and stream["r_frame_rate"] == "12/1" and stream["nb_read_frames"] == "3"

        payload = check_output([ffmpeg, "-v", "error", "-i", str(destination), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"])
        frames = np.frombuffer(payload, dtype=np.uint8).reshape(3, height, width, 3)
        legend = viewer.window.findChild(QWidget, "viewport.meshColorScale").geometry().center()
        for pixels in (frames[:, h // 2, w // 2], frames[:, round(legend.y() * ratio), round(legend.x() * ratio)]):
            np.testing.assert_allclose(pixels, [color.rgb255 for color in colors], atol=8)

        if not timed:
            previous = destination.read_bytes()

            def fail_on_second_frame(index):
                if index == 1:
                    raise RuntimeError("update stopped")

            with pytest.raises(RuntimeError, match="update stopped"):
                viewer.capture_animation(destination, fail_on_second_frame, frames=2)
            assert destination.read_bytes() == previous and list(tmp_path.iterdir()) == [destination]
    finally:
        viewer.window.close()


def test_native_camera_move_video_encodes_at_the_output_size_and_rate(application, tmp_path):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs native Qt with OpenGL.")
    ffmpeg_folder = str(Path(sys.executable).resolve().parent)
    ffmpeg = which("ffmpeg") or which("ffmpeg", path=ffmpeg_folder)
    ffprobe = which("ffprobe") or which("ffprobe", path=ffmpeg_folder)
    if not ffmpeg or not ffprobe:
        pytest.skip("This check needs FFmpeg and ffprobe.")

    scene = Scene()
    scene.add(Box(1.0), color=Color.red(), show_edges=False)
    config = ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP, initial_render_mode=RenderMode.FLAT, show_grid=False))
    viewer = Viewer(SceneDocument(scene), config=config)
    try:
        original = viewer.camera_settings
        move = CameraMove(replace(original, target=(-0.25, 0, 0)), replace(original, target=(0.25, 0, 0)), 1)
        output = viewer.export_camera_move_video(move, tmp_path / "orbit", size=(190, 250), fps=2)
        assert output == tmp_path / "orbit.mp4"
        stream_info = check_output([ffprobe, "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(output)])
        (stream,) = loads(stream_info)["streams"]
        assert stream["codec_name"] == "h264"
        assert (stream["width"], stream["height"]) == (190, 250)
        assert stream["r_frame_rate"] == "2/1"
        assert stream["nb_read_frames"] == "3"

        raw_video = check_output([ffmpeg, "-v", "error", "-i", str(output), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"])
        frames = np.frombuffer(raw_video, dtype=np.uint8).reshape(3, 250, 190, 3)
        centers = []
        for frame in frames:
            red = (frame[:, :, 0] > 200) & (frame[:, :, 1] < 60) & (frame[:, :, 2] < 60)
            rows, columns = np.where(red)
            assert abs(np.ptp(rows) - np.ptp(columns)) <= 2
            centers.append(columns.mean())
        assert centers[0] > centers[1] > centers[2]
        assert viewer.camera_settings == original
    finally:
        viewer.window.close()


def test_saved_views_menu_restores_camera_and_edits_undo_and_reopen(tmp_path, monkeypatch):
    viewer = Viewer(SceneDocument(Scene()))
    path = tmp_path / "saved-views.compasscene"
    viewer.save_document(path)
    viewer.set_camera_position((6, -8, 4), (0, 0, 1))
    overview = viewer.camera_settings
    action = _menu_action(viewer, "View", "Saved Views…")

    def add_view(dialog):
        dialog.findChild(QLineEdit, "savedViews.name").setText("  Overview  ")
        dialog.findChild(QPushButton, "savedViews.save").click()
        views = dialog.findChild(QListWidget, "savedViews.list")
        assert views.currentItem().text() == "Overview"
        return QDialog.DialogCode.Rejected

    def restore_view(dialog):
        views = dialog.findChild(QListWidget, "savedViews.list")
        views.setCurrentRow(0)
        dialog.findChild(QPushButton, "savedViews.restore").click()
        return dialog.result()

    def remove_view(dialog):
        views = dialog.findChild(QListWidget, "savedViews.list")
        views.setCurrentRow(0)
        dialog.findChild(QPushButton, "savedViews.remove").click()
        assert [views.item(row).text() for row in range(views.count())] == ["Plan"]
        return QDialog.DialogCode.Rejected

    try:
        monkeypatch.setattr(QDialog, "exec", add_view)
        action.trigger()
        assert viewer.saved_views == {"Overview": overview} and viewer.has_unsaved_changes
        viewer.set_view(View.TOP)
        plan = viewer.camera_settings
        assert viewer.save_view("Plan")
        assert viewer.editor.seek(0) and not viewer.saved_views
        assert viewer.editor.seek(2) and viewer.saved_views == {"Overview": overview, "Plan": plan}
        viewer.save_document()
        assert not viewer.has_unsaved_changes

        monkeypatch.setattr(QDialog, "exec", restore_view)
        action.trigger()
        assert viewer.camera_settings == overview and not viewer.has_unsaved_changes
        monkeypatch.setattr(QDialog, "exec", remove_view)
        action.trigger()
        assert "Overview" not in viewer.saved_views and viewer.has_unsaved_changes
        assert viewer.editor.undo() and viewer.saved_views["Overview"] == overview
        assert viewer.editor.redo() and "Overview" not in viewer.saved_views
        viewer.open_document(path)
        assert tuple(viewer.saved_views) == ("Overview", "Plan")
        viewer.restore_view("Plan")
        assert viewer.camera_settings == plan and not viewer.has_unsaved_changes
    finally:
        viewer.window.close()


def test_selection_actions_and_undo_restore_order_bindings_and_visibility(monkeypatch):
    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    a = scene.add(mesh, name="First pier", color=Color.red())
    parent = scene.add_group("Hall")
    b = parent.add(mesh, name="Inner PIER", color=Color.blue())
    c = parent.add(mesh, name="Inner beam", color=Color.red())
    d = scene.add(mesh, name="Outside beam", color=Color.blue())
    prior_order = tuple(obj.guid for obj in scene.objects)
    viewer = Viewer(SceneDocument(scene))
    try:
        monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("  piER ", True))
        _menu_action(viewer, "Select", "Select by Name…").trigger()
        assert viewer.selected_object_guids == (a.guid, b.guid)

        def choose_blue(dialog):
            combo = dialog.findChild(QComboBox)
            combo.setCurrentText(Color.blue().hex)
            assert not combo.itemIcon(combo.currentIndex()).isNull()
            return QDialog.DialogCode.Accepted

        monkeypatch.setattr(QDialog, "exec", choose_blue)
        _menu_action(viewer, "Select", "Select by Color…").trigger()
        assert viewer.selected_object_guids == (b.guid, d.guid)

        monkeypatch.setattr(QInputDialog, "getItem", lambda *args: ("Group", True))
        _menu_action(viewer, "Select", "Select by Type…").trigger()
        assert viewer.selected_object_guids == (parent.guid,)
        _menu_action(viewer, "Select", "Invert Selection").trigger()
        assert viewer.selected_object_guids == (a.guid, b.guid, c.guid, d.guid)

        viewer.select_objects((parent.guid, b.guid))
        _menu_action(viewer, "Edit", "Hide Selected").trigger()
        assert not parent.show and not b.show
        _menu_action(viewer, "Edit", "Show All").trigger()
        assert parent.show and b.show
        viewer.editor.undo()
        assert not parent.show and not b.show
        viewer.editor.undo()
        assert parent.show and b.show

        viewer.select_objects((a.guid, parent.guid, b.guid))
        _menu_action(viewer, "Edit", "Delete Selected").trigger()
        assert viewer.selected_object_guids == ()
        assert scene.objects == [d]
        viewer.editor.undo()
        assert tuple(obj.guid for obj in scene.objects) == prior_order
        assert parent.children == (b, c)
        assert scene.item_store[mesh.guid] is mesh
        assert scene.object(b.guid) is b
        viewer.editor.redo()
        assert scene.objects == [d]
    finally:
        viewer.window.close()


def test_isolation_filters_the_view_and_preserves_saved_visibility(tmp_path):
    scene = Scene()
    mesh = Box(1).to_tessellation().to_mesh()
    ancestor = scene.add(mesh)
    child = ancestor.add(Point(10, 0, 0))
    group = scene.add_group("Selected group")
    member = group.add(Point(20, 0, 0))
    hidden = group.add(Point(100, 0, 0), show=False)
    path = tmp_path / "isolation.compasscene"
    viewer = Viewer(SceneDocument(scene))
    try:
        viewer.save_document(path)
        isolate = _menu_action(viewer, "View", "Isolate Selected")
        end = _menu_action(viewer, "View", "End Isolation")
        assert not isolate.isEnabled() and not end.isEnabled()
        viewer.select_objects((child.guid, group.guid))
        assert isolate.isEnabled()
        isolate.trigger()

        assert viewer.is_isolated and end.isEnabled()
        assert viewer._presenter.drawing.object_guids == {child.guid, member.guid}
        np.testing.assert_array_equal(viewer._viewport._camera.target, [15, 0, 0])
        assert ancestor.show and child.show and group.show and member.show and not hidden.show
        assert not viewer.has_unsaved_changes and not viewer.editor.undo()

        viewer.select_object(hidden.guid)
        isolate.trigger()
        assert viewer._presenter.drawing.object_guids == {child.guid, member.guid}
        viewer.select_object(child.guid)
        _menu_action(viewer, "Edit", "Hide Selected").trigger()
        assert viewer._presenter.drawing.object_guids == {member.guid}
        assert viewer.editor.undo() and not viewer.has_unsaved_changes
        assert viewer._presenter.drawing.object_guids == {child.guid, member.guid}

        viewer.select_object(ancestor.guid)
        isolate.trigger()
        assert viewer._presenter.drawing.object_guids == {ancestor.guid}
        end.trigger()
        assert not viewer.is_isolated and not end.isEnabled()
        assert viewer._presenter.drawing.object_guids == {ancestor.guid, child.guid, member.guid}

        viewer.select_object(child.guid)
        isolate.trigger()
        viewer.save_document()
        viewer.open_document(path)
        assert not viewer.is_isolated and not end.isEnabled()
        assert viewer._presenter.drawing.object_guids == {ancestor.guid, child.guid, member.guid}
        assert not viewer.scene.object(hidden.guid).show
    finally:
        viewer.window.close()


def test_show_all_ends_isolation_and_fits_the_point_with_the_box():
    scene = Scene()
    box = scene.add(Box(1).to_polygonal_surface().to_mesh())
    point = scene.add(Point(3, 0, 0))
    viewer = Viewer(SceneDocument(scene))
    try:
        viewer.select_object(box.guid)
        _menu_action(viewer, "View", "Isolate Selected").trigger()
        assert viewer._presenter.drawing.object_guids == {box.guid}
        _menu_action(viewer, "Edit", "Show All").trigger()
        assert not viewer.is_isolated
        assert viewer._presenter.drawing.object_guids == {box.guid, point.guid}
        np.testing.assert_allclose(viewer._viewport._camera.target, [1.25, 0, 0])
        assert not viewer.editor.undo()
    finally:
        viewer.window.close()


@pytest.mark.parametrize("action", ["Focus Selected", "Isolate Selected", "F"])
def test_native_framing_actions_center_visible_group(application, action):
    if application.platformName() not in {"cocoa", "windows", "xcb"}:
        pytest.skip("This check needs a native Qt desktop and OpenGL.")

    scene = Scene(context="ViewerPrototype")
    other = scene.add(Box(1, 1, 1).to_tessellation().to_mesh())
    group = scene.add_group("Survey")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    mesh.translate([50, 0, 0])
    target = group.add(mesh, color=Color.red())
    viewer = Viewer(SceneDocument(scene), config=ViewerConfig(viewport=ViewportConfig(initial_view=View.TOP)))
    window = viewer.window
    viewport = window.findChild(QOpenGLWidget)
    window.show()
    window.activateWindow()
    try:
        assert QTest.qWaitForWindowExposed(window, 4000)
        if action == "F":
            viewport.setFocus()
            initial_camera = viewer.camera_settings
            QTest.keyClick(viewport, Qt.Key.Key_F)
            assert viewer.camera_settings == initial_camera
        viewer.select_object(group.guid)
        if action == "F":
            name_field = window.findChild(QLineEdit, "object.name")
            assert name_field is not None
            name_field.setFocus()
            name_field.selectAll()
            QTest.keyClick(name_field, Qt.Key.Key_F)
            assert name_field.text() == "f"
            assert viewer.camera_settings == initial_camera
            name_field.setText(group.name)
            viewport.setFocus()
            QTest.keyClick(viewport, Qt.Key.Key_F)
        else:
            _menu_action(viewer, "View", action).trigger()
        assert viewer.selected_object_guids == (group.guid,)
        expected = {target.guid} if action == "Isolate Selected" else {target.guid, other.guid}
        assert viewer._presenter.drawing.object_guids == expected
        image = viewport.grabFramebuffer()
        center = image.pixelColor(image.width() // 2, image.height() // 2)
        assert center.red() > 180 and center.green() > 150 and center.blue() < 50
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=viewport.rect().center())
        assert viewer.selected_object_guid == target.guid
    finally:
        window.close()


def test_sidebar_template_example_uses_dock_theme_and_document_history(application, example_viewer_call):
    from PySide6.QtGui import QPalette

    from compas_desktop.sidebar import SidebarTabs
    from compas_desktop.sidebar import SidebarTree

    launch = example_viewer_call("customisation/sidebar_template")
    viewer = Viewer(*launch.args, **launch.kwargs)
    try:
        dock = viewer.window.findChild(QDockWidget, "inspection.sidebar")
        tabs = dock.findChild(SidebarTabs)
        tree = tabs.findChild(SidebarTree)
        table = tabs.findChild(QTableWidget)
        settings = tabs.findChild(QScrollArea)
        field = settings.findChild(QLineEdit)
        splitter = tabs.findChild(QSplitter)
        assert dock.titleBarWidget().maximumHeight() == 0
        assert [tabs.tabText(index) for index in range(tabs.count())] == ["Objects", "Inventory"]
        assert not splitter.childrenCollapsible()
        assert settings.widget().layout().contentsMargins().left() == 8
        assert table.rowCount() == 3

        assembly = tree.topLevelItem(0)
        tree.setCurrentItem(assembly.child(1))
        upright = viewer.scene.object(viewer.selected_object_guid)
        assert field.text() == upright.name == "Upright"
        field.setText("Column")
        field.returnPressed.emit()
        assert upright.name == "Column"
        assert table.item(2, 0).text() == "Column"
        assert viewer.editor.undo()
        assert field.text() == "Upright"

        for appearance, theme in (("dark", DARK_THEME), ("light", LIGHT_THEME)):
            viewer.set_appearance(appearance)
            application.processEvents()
            assert tree.palette().color(QPalette.ColorRole.Text) == QColor(theme.text)
            assert dock.palette().color(QPalette.ColorRole.Window) == QColor(theme.window)
            for widget in (tree, table, table.horizontalHeader(), field, tabs.tabBar()):
                widget.ensurePolished()
                assert widget.font().pointSizeF() == viewer.window.font().pointSizeF()
    finally:
        viewer.window.close()
