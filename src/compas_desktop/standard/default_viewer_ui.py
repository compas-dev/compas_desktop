"""Assemble the standard UI through the public extension API."""

from functools import partial
from typing import TYPE_CHECKING

from ..assets import icon_resource
from ..extensions import Action
from ..extensions import ExtensionRegistry
from ..extensions import Menu
from ..extensions import WindowLayout
from ..interaction.shortcuts import FOCUS_SELECTED_SHORTCUT
from .action_overview import ACTION_OVERVIEW_ID
from .action_overview import show_action_overview
from .analysis_actions import register_analysis_actions
from .annotation_actions import register_annotation_actions
from .camera_actions import register_camera_actions
from .camera_move_dialog import register_camera_move_action
from .cut_plane_actions import register_cut_plane_actions
from .data_actions import register_data_actions
from .document_history import show_document_history
from .file_actions import register_file_actions
from .python_console import register_console
from .scene_actions import register_scene_actions
from .scene_actions import register_scene_creation_action
from .scene_actions import register_scene_sidebar_actions
from .scene_panel import scene_panel
from .selection_actions import register_object_actions
from .selection_actions import register_selection_actions
from .viewport_actions import register_render_mode_actions
from .viewport_actions import register_sidebar_actions
from .viewport_actions import register_view_actions
from .viewport_actions import register_viewport_settings_actions

if TYPE_CHECKING:
    from ..viewer import Viewer


class DefaultViewerUI:
    """Contribute the standard menus, navigation toolbar, and tabbed sidebar.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> DefaultViewerUI().register(registry)
    >>> [menu.title for menu in registry.resolve_layout().menus]
    ['File', 'Edit', 'Data', 'Scene', 'Annotations', 'View', 'Select', 'Analysis', 'Help']

    """

    def register(self, registry: ExtensionRegistry) -> None:
        """Register the stock contributions and place them in the default layout.

        Parameters
        ----------
        registry
            The registry for the current Viewer.

        Examples
        --------
        >>> registry = ExtensionRegistry()
        >>> DefaultViewerUI().register(registry)
        >>> registry.resolve_layout().right_panel
        'viewer.scene'

        """
        file_actions = register_file_actions(registry)
        data_menu = register_data_actions(registry)
        new_scene = register_scene_creation_action(registry)
        export_scene, export_selected, add_group, add_object = register_scene_actions(registry)
        rename_object, move_objects, expand_tree, collapse_tree, *object_settings = register_scene_sidebar_actions(registry)
        view_actions = register_view_actions(registry)
        render_actions = register_render_mode_actions(registry)
        show_cuts, add_section, add_clip, *edit_cuts, export_cut, hide_cuts = register_cut_plane_actions(registry, include_panel_actions=True)
        settings_actions = register_viewport_settings_actions(registry)
        camera_actions = register_camera_actions(registry)
        camera_move = register_camera_move_action(registry)
        sidebar_actions = register_sidebar_actions(registry)
        console_panel, toggle_console = register_console(registry)
        selection_actions = register_selection_actions(registry)
        analysis_actions = register_analysis_actions(registry)
        annotations = register_annotation_actions(registry)
        delete_selected, *visibility_actions = register_object_actions(registry)
        *camera_presets, fit_scene, toggle_grid = view_actions
        camera_settings, grid_settings, *appearance_actions = settings_actions
        registry.add_action(Action("viewer.undo", "Undo", _undo, icon_resource("undo")))
        registry.add_action(Action("viewer.redo", "Redo", _redo, icon_resource("redo")))
        registry.add_action(Action("viewer.document_history", "Document History…", show_document_history))
        registry.add_action(Action(ACTION_OVERVIEW_ID, "All Actions…", partial(show_action_overview, registry=registry), shortcut="Ctrl+Shift+P"))
        registry.add_action(Action("viewer.focus_selected", "Focus Selected", lambda viewer: viewer.focus_selected(), icon_resource("focus"), shortcut=FOCUS_SELECTED_SHORTCUT))
        registry.add_action(
            Action(
                "viewer.isolate_selected",
                "Isolate Selected",
                lambda viewer: viewer.isolate_selected(),
                icon_resource("hide"),
                enabled=lambda viewer: bool(viewer.selected_object_guids),
            )
        )
        registry.add_action(
            Action(
                "viewer.end_isolation",
                "End Isolation",
                lambda viewer: viewer.end_isolation(),
                icon_resource("show"),
                enabled=lambda viewer: viewer.is_isolated,
            )
        )
        registry.add_panel(scene_panel(include_data=True))
        registry.set_layout(
            WindowLayout(
                menus=(
                    Menu("File", file_actions),
                    Menu(
                        "Edit",
                        ("viewer.undo", "viewer.redo", "viewer.document_history", delete_selected, None, *visibility_actions),
                    ),
                    data_menu,
                    Menu(
                        "Scene",
                        (
                            new_scene,
                            None,
                            export_scene,
                            export_selected,
                            None,
                            add_group,
                            add_object,
                            rename_object,
                            move_objects,
                            None,
                            expand_tree,
                            collapse_tree,
                            None,
                            *object_settings,
                        ),
                    ),
                    annotations,
                    Menu(
                        "View",
                        (
                            *camera_presets,
                            camera_settings,
                            *camera_actions,
                            camera_move,
                            None,
                            *render_actions,
                            None,
                            Menu("Cutting Planes", (show_cuts, None, add_section, add_clip, None, *edit_cuts, hide_cuts, None, export_cut)),
                            None,
                            fit_scene,
                            "viewer.focus_selected",
                            "viewer.isolate_selected",
                            "viewer.end_isolation",
                            None,
                            toggle_grid,
                            grid_settings,
                            None,
                            *appearance_actions,
                            None,
                            *sidebar_actions,
                            toggle_console,
                        ),
                    ),
                    Menu("Select", selection_actions),
                    Menu("Analysis", analysis_actions),
                    Menu("Help", (ACTION_OVERVIEW_ID,)),
                ),
                toolbar=view_actions,
                right_panel="viewer.scene",
                bottom_panel=console_panel,
                bottom_panel_visible=False,
            )
        )


def _undo(viewer: "Viewer") -> None:
    """Undo the Viewer document's latest edit.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.undo")  # doctest: +SKIP

    """
    viewer.editor.undo()


def _redo(viewer: "Viewer") -> None:
    """Redo the most recently undone edit.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.redo")  # doctest: +SKIP

    """
    viewer.editor.redo()
