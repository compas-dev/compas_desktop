"""Exercise extension contracts without creating a window."""

import pytest

from compas_desktop.extensions import Action
from compas_desktop.extensions import ExtensionRegistry
from compas_desktop.extensions import Menu
from compas_desktop.extensions import WindowLayout
from compas_desktop.standard import DefaultViewerUI


def test_bare_and_standard_layouts_use_the_same_registry():
    bare = ExtensionRegistry()
    assert bare.resolve_layout() == WindowLayout()

    standard = ExtensionRegistry()
    DefaultViewerUI().register(standard)
    layout = standard.resolve_layout()
    assert layout.right_panel == "viewer.scene"
    assert layout.bottom_panel == "viewer.console" and not layout.bottom_panel_visible
    file_menu, edit_menu, data_menu, scene_menu, annotations_menu, view_menu, select_menu, analysis_menu, help_menu = layout.menus
    assert tuple(scene_menu.action_ids()) == (
        "viewer.new_scene",
        "viewer.export_scene",
        "viewer.export_selected",
        "viewer.add_group",
        "viewer.add_object",
        "viewer.rename_object",
        "viewer.move_selected_objects",
        "viewer.expand_scene_tree",
        "viewer.collapse_scene_tree",
        "viewer.object_settings",
        "viewer.mesh_colormap",
        "viewer.edit_transformation_matrix",
        "viewer.reset_transformation",
    )
    assert set(layout.toolbar) <= set(view_menu.action_ids())
    assert file_menu.actions == ("viewer.new", "viewer.open", "viewer.save", "viewer.save_as", "viewer.screenshot")
    assert edit_menu.actions[-4:] == (None, "viewer.show_selected", "viewer.hide_selected", "viewer.show_all")
    assert data_menu.actions[:5] == ("viewer.export_data", "viewer.export_selected_data", "viewer.import_data", "viewer.add_selected_data_to_scene", None)
    assert [item.title for item in data_menu.actions if isinstance(item, Menu)] == ["Add Primitive", "Add Curve", "Add Surface", "Add Shape", "Add Other Geometry"]
    assert annotations_menu.title == "Annotations"
    assert {"annotations.open", "annotations.add_fixed", "annotations.settings", "annotations.group", "annotations.delete"} <= set(annotations_menu.action_ids())
    (cutting_planes,) = [item for item in view_menu.actions if isinstance(item, Menu)]
    assert cutting_planes.title == "Cutting Planes"
    assert tuple(cutting_planes.action_ids()) == (
        "viewer.edit_cut_plane",
        "viewer.add_section_plane",
        "viewer.add_clip_plane",
        "viewer.cut_plane_settings",
        "viewer.reverse_cut_plane",
        "viewer.apply_cut_plane",
        "viewer.remove_cut_plane",
        "viewer.show_cut_plane",
        "viewer.hide_cut_plane",
        "viewer.clear_cut_plane",
        "viewer.export_cut_plane",
    )
    assert view_menu.actions.count(None) == 6
    assert "viewer.toggle_console" in view_menu.actions
    mode_start = view_menu.actions.index("viewer.render_wireframe")
    assert view_menu.actions[mode_start - 1 : mode_start + 5] == (
        None,
        "viewer.render_wireframe",
        "viewer.render_flat",
        "viewer.render_lit",
        "viewer.render_ghosted",
        None,
    )
    assert "viewer.invert_selection" in select_menu.actions
    assert analysis_menu.actions == ("viewer.measure_distance", "viewer.add_fixed_distance_dimension", "viewer.measure_area", "viewer.measure_volume")
    assert help_menu == Menu("Help", ("viewer.action_overview",))
    assert set(standard.actions) == {action for menu in layout.menus for action in menu.action_ids()}


def test_layout_may_precede_its_contributions():
    registry = ExtensionRegistry()
    layout = WindowLayout(menus=(Menu("View", (Menu("Framing", ("example.fit",)), None, "example.fit")),))
    registry.set_layout(layout)
    with pytest.raises(ValueError, match="unknown action: example.fit"):
        registry.resolve_layout()

    action = Action("example.fit", "Fit", lambda viewer: viewer.fit_scene())
    registry.add_action(action)
    assert registry.resolve_layout() == layout

    with pytest.raises(ValueError, match="already registered"):
        registry.add_action(action)
    with pytest.raises(ValueError, match="More than one extension"):
        registry.set_layout(WindowLayout())


def test_sidebar_switcher_validates_its_panels():
    registry = ExtensionRegistry()
    registry.set_layout(WindowLayout(left_sidebar_panels=("app.inspector",)))
    with pytest.raises(ValueError, match="unknown panel: app.inspector"):
        registry.resolve_layout()

    registry = ExtensionRegistry()
    registry.set_layout(WindowLayout(left_panel="app.summary", left_sidebar_panels=("app.inspector",)))
    with pytest.raises(ValueError, match="Choose either left_panel or left_sidebar_panels"):
        registry.resolve_layout()
