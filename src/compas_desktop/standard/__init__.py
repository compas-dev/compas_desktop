"""The bundled Viewer extension and reusable stock contributions."""

from .analysis_actions import ANALYSIS_MENU
from .analysis_actions import register_analysis_actions
from .annotation_actions import ANNOTATIONS_MENU
from .annotation_actions import register_annotation_actions
from .camera_actions import register_camera_actions
from .cut_plane_actions import CUTTING_PLANES_MENU
from .cut_plane_actions import register_cut_plane_actions
from .data_actions import register_data_actions
from .default_viewer_ui import DefaultViewerUI
from .file_actions import register_file_actions
from .python_console import register_console
from .scene_actions import register_scene_actions
from .scene_actions import register_scene_sidebar_actions
from .scene_panel import scene_panel
from .selection_actions import register_object_actions
from .selection_actions import register_selection_actions
from .viewport_actions import register_render_mode_actions
from .viewport_actions import register_sidebar_actions
from .viewport_actions import register_view_actions
from .viewport_actions import register_viewport_settings_actions

__all__ = [
    "ANALYSIS_MENU",
    "ANNOTATIONS_MENU",
    "CUTTING_PLANES_MENU",
    "DefaultViewerUI",
    "register_analysis_actions",
    "register_annotation_actions",
    "register_camera_actions",
    "register_console",
    "register_cut_plane_actions",
    "register_data_actions",
    "register_file_actions",
    "register_object_actions",
    "register_render_mode_actions",
    "register_scene_actions",
    "register_scene_sidebar_actions",
    "register_selection_actions",
    "register_sidebar_actions",
    "register_view_actions",
    "register_viewport_settings_actions",
    "scene_panel",
]
