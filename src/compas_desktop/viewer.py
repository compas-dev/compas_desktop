"""Public Viewer facade and assembly point."""

from collections.abc import Iterable
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from functools import partial
from math import ceil
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from typing import cast
from uuid import UUID

from compas.colors import ColorDict
from compas.colors import ColorMap
from compas.data import json_dump
from compas.geometry import Plane
from compas.scene import DimensionStyle
from compas.scene import DistanceDimension
from compas.scene import MeshObject
from compas.scene import PointAnchor
from compas.scene import Scene
from compas.scene import SceneAnnotation
from compas.scene.context import get_sceneobject_cls
from compas.scene.exceptions import SceneObjectNotRegisteredError

from .config import CutMode
from .config import CuttingPlane
from .config import GridSettings
from .config import RenderMode
from .config import ViewerConfig
from .editor import DocumentChange
from .editor import DocumentEditor
from .editor import DocumentStore
from .editor import InsertData
from .editor import InsertObjects
from .editor import SceneDocument
from .editor.annotation_commands import AddAnnotation
from .editor.document_scenes import ActivateScene
from .editor.document_scenes import AddScene
from .editor.mesh_vertex_colors import SetMeshVertexColors
from .editor.saved_view import SetSavedView
from .extensions import ExtensionRegistry
from .extensions import Sidebar
from .extensions import ViewerExtension
from .interaction import Camera
from .interaction import View
from .interaction.plane_projection import clip_view_matrix
from .mesh_colormap import MeshColorMap
from .mesh_colormap import map_vertex_colors
from .mesh_colormap import vertex_scalars
from .persistence import SceneFileStore
from .persistence import export_scene
from .persistence.section_svg import write_section_svg
from .rendering import Primitive
from .rendering import ScenePresenter
from .rendering import SceneRenderer
from .theme import Appearance
from .theme import Theme
from .theme import ViewportColors

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Generator
    from collections.abc import Mapping

    from PySide6.QtCore import SignalInstance
    from PySide6.QtGui import QImage

    from compas.colors.colormap import ColorMapName
    from compas.data import Data
    from compas.scene import ComponentAnchor
    from compas.scene import SceneObject

    from .desktop.viewer_window import ViewerWindow
    from .interaction import CameraMove
    from .interaction import CameraSettings
    from .mesh_colormap import VertexSource


class Viewer:
    """Display a scene document using the standard UI or a set of supplied extensions.

    Omit extensions for the standard UI. Pass an empty iterable for the bare
    viewport. An explicit list supplies the contributions for this instance.

    Call `show()` from a desktop Python session. The method examples use the
    `viewer` instance created below and the objects in its working scene.

    Parameters
    ----------
    document
        The working scene document.
    config
        Optional window and viewport startup settings.
    store
        The document storage implementation, or the default archive store when omitted.
    document_path
        The path of the file backing the working document, if any.
    extensions
        The extensions supplying actions, panels, and layout, or the stock UI when omitted.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> scene = Scene(context="ViewerPrototype")
    >>> _ = scene.add(Box(1, 1, 1).to_polygonal_surface().to_mesh())
    >>> viewer = Viewer(SceneDocument(scene))
    >>> viewer.set_view(View.TOP)
    >>> viewer.show()  # doctest: +SKIP

    """

    def __init__(
        self,
        document: SceneDocument,
        *,
        config: ViewerConfig | None = None,
        store: DocumentStore | None = None,
        document_path: Path | None = None,
        extensions: Iterable[ViewerExtension] | None = None,
    ) -> None:
        """Assemble the document editor, viewport, and configured window.

        Parameters
        ----------
        document
            The working scene document.
        config
            Optional window and viewport startup settings.
        store
            The document storage implementation, or the default archive store when omitted.
        document_path
            The path of the file backing the working document, if any.
        extensions
            The extensions supplying actions, panels, and layout, or the stock UI when omitted.

        Examples
        --------
        Construct a Viewer for an existing scene document in a desktop session.

        >>> viewer = Viewer(document, config=ViewerConfig(appearance="light"))  # doctest: +SKIP

        """
        self.config = config if config is not None else ViewerConfig()
        self.store = store if store is not None else SceneFileStore()
        if extensions is None:
            from .standard import DefaultViewerUI

            extensions = (DefaultViewerUI(),)
        registry = ExtensionRegistry()
        for extension in extensions:
            extension.register(registry)
        layout = registry.resolve_layout()
        self.editor = DocumentEditor(document)
        self._document_path = document_path
        self._selected_object_guids: tuple[UUID, ...] = ()
        self._selected_item_guids: tuple[UUID, ...] = ()
        self._selected_annotation_guids: tuple[UUID, ...] = ()
        self._scene_renderer = SceneRenderer()
        self._presenter = ScenePresenter(document, self._scene_renderer, wireframe=self.config.viewport.initial_render_mode is RenderMode.WIREFRAME)

        from PySide6.QtGui import QSurfaceFormat
        from PySide6.QtWidgets import QApplication

        from .desktop.viewer_window import ViewerWindow
        from .desktop.viewport import Viewport
        from .desktop.viewport import surface_format

        app = QApplication.instance()
        if app is None:
            QSurfaceFormat.setDefaultFormat(surface_format(self.config.viewport.samples))
            app = QApplication([])
        if not isinstance(app, QApplication):
            raise TypeError("Viewer needs a Qt GUI application.")
        self._app = app
        match self.config.viewport.backend:
            case "opengl":
                self._viewport = Viewport(self._presenter.drawing, self.config.viewport)
            case "pygfx":
                from .desktop.pygfx_viewport import PyGfxViewport

                self._viewport = PyGfxViewport(self._presenter.drawing, self.config.viewport)
            case _:
                raise ValueError(f"Unknown viewport backend {self.config.viewport.backend!r}.")
        self._viewport.set_annotations(self.scene)
        if self.scene.annotations:
            self._viewport.fit_scene()
        self._viewport.object_picked.connect(self._pick_object)
        self._viewport.objects_picked.connect(self._pick_objects)
        self._viewport.annotation_picked.connect(self._pick_annotation)
        self._viewport.focus_selected_requested.connect(self.focus_selected)
        self._actions = dict(registry.actions)
        self._window = ViewerWindow(self._viewport, layout.title, self.config.window, self.config.appearance)
        self._unsubscribe_editor = self.editor.subscribe(self._document_changed)
        self._window.build_layout(self, registry, layout)
        self._window.selection_changed.connect(self._refresh_mesh_color_scale)
        self._window.scene_refreshed.connect(self._refresh_mesh_color_scale)
        self._window.render_mode_changed.connect(self._refresh_mesh_color_scale)
        self.cutting_planes_changed.connect(self._refresh_mesh_color_scale)
        self._window.isolation_changed.connect(self._refresh_mesh_color_scale)
        self._refresh_mesh_color_scale()

    @property
    def window(self) -> "ViewerWindow":
        """The main window, suitable as the parent for extension dialogs.

        Returns
        -------
        ViewerWindow
            The main window, suitable as the parent for extension dialogs.

        Examples
        --------
        >>> viewer.window  # doctest: +SKIP

        """
        return self._window

    @property
    def scene(self) -> Scene:
        """The active Core scene in the working document.

        Returns
        -------
        Scene
            The active scene.

        Examples
        --------
        >>> viewer.scene  # doctest: +SKIP

        """
        return self.editor.document.scene

    @property
    def scenes(self) -> "Mapping[UUID, Scene]":
        """Return the document's scenes in insertion order, keyed by GUID.

        Returns
        -------
        Mapping[UUID, Scene]
            A read-only mapping of the active and inactive scenes.

        Examples
        --------
        >>> viewer.scenes[viewer.scene.guid] is viewer.scene  # doctest: +SKIP
        True

        """
        return self.editor.document.scenes

    @property
    def document_path(self) -> Path | None:
        """The file backing the current document, if it has been opened or saved.

        Returns
        -------
        Path | None
            The file backing the current document, if it has been opened or saved.

        Examples
        --------
        >>> viewer.document_path  # doctest: +SKIP

        """
        return self._document_path

    @property
    def has_unsaved_changes(self) -> bool:
        """Whether a working document has edits or content that has never been saved.

        Returns
        -------
        bool
            Whether a working document has edits or content that has never been saved.

        Examples
        --------
        >>> viewer.has_unsaved_changes  # doctest: +SKIP

        """
        document = self.editor.document
        return self.editor.is_modified or (
            self.document_path is None
            and bool(len(document.scenes) > 1 or document.item_store or self.scene.objects or self.scene.annotations or self.saved_views or self.scene.annotation_groups)
        )

    @property
    def render_mode(self) -> RenderMode:
        """Return the active viewport rendering mode.

        Returns
        -------
        RenderMode
            The current Wireframe, Flat Color, Shaded, or Ghosted setting.

        Examples
        --------
        >>> mode = viewer.render_mode  # doctest: +SKIP

        """
        return self._viewport.render_mode

    @property
    def cut_plane(self) -> Plane | None:
        """An independent copy of the first enabled viewport plane, if any.

        Examples
        --------
        >>> viewer.set_cut_plane(Plane.worldXY())  # doctest: +SKIP
        >>> viewer.cut_plane.normal.z  # doctest: +SKIP
        1.0

        """
        return next((entry.plane for entry in self.cutting_planes if entry.enabled), None)

    @property
    def cut_mode(self) -> CutMode | None:
        """The mode of the first enabled viewport plane, if any.

        Examples
        --------
        >>> viewer.set_cut_plane(Plane.worldXY(), mode=CutMode.SECTION)  # doctest: +SKIP
        >>> viewer.cut_mode is CutMode.SECTION  # doctest: +SKIP
        True

        """
        return next((entry.mode for entry in self._presenter.cutting_planes if entry.enabled), None)

    @property
    def cutting_planes(self) -> tuple[CuttingPlane, ...]:
        """The ordered viewport entries with independent copies of their planes.

        Examples
        --------
        >>> viewer.set_cut_plane(Plane.worldXY())  # doctest: +SKIP
        >>> len(viewer.cutting_planes)  # doctest: +SKIP
        1

        """
        return tuple(replace(entry, plane=Plane(entry.plane.point, entry.plane.normal)) for entry in self._presenter.cutting_planes)

    @property
    def cutting_planes_changed(self) -> "SignalInstance":
        """The signal emitted when the viewport plane list changes or resets.

        Examples
        --------
        >>> viewer.cutting_planes_changed.connect(refresh_panel)  # doctest: +SKIP

        """
        return self._window.cut_plane_changed

    @property
    def view(self) -> View:
        """The camera's current view preset.

        Returns
        -------
        View
            The camera's current view preset.

        Examples
        --------
        >>> viewer.view  # doctest: +SKIP

        """
        return self._viewport.view

    @property
    def field_of_view(self) -> float:
        """The camera's perspective field of view in degrees.

        Returns
        -------
        float
            The camera's perspective field of view in degrees.

        Examples
        --------
        >>> viewer.field_of_view  # doctest: +SKIP

        """
        return self._viewport.field_of_view

    @property
    def camera_settings(self) -> "CameraSettings":
        """The current settings for this viewer's camera.

        Returns
        -------
        CameraSettings
            The current settings for this viewer's camera.

        Examples
        --------
        >>> viewer.camera_settings  # doctest: +SKIP

        """
        return self._viewport.camera_settings

    @property
    def saved_views(self) -> "Mapping[str, CameraSettings]":
        """The saved camera settings for the active document, keyed by view name.

        Returns
        -------
        Mapping[str, CameraSettings]
            A read-only view of the active document's bookmarks.

        Examples
        --------
        >>> viewer.saved_views["Overview"]  # doctest: +SKIP

        """
        return self.editor.document.saved_views

    @property
    def grid_settings(self) -> GridSettings:
        """The current world grid settings.

        Returns
        -------
        GridSettings
            The current world grid settings.

        Examples
        --------
        >>> viewer.grid_settings  # doctest: +SKIP

        """
        return self._viewport.grid_settings

    @property
    def appearance(self) -> Appearance:
        """The appearance mode used for the window and default viewport colors.

        Returns
        -------
        Appearance
            The appearance mode used for the window and default viewport colors.

        Examples
        --------
        >>> viewer.appearance  # doctest: +SKIP

        """
        return self._window.appearance

    @property
    def viewport_colors(self) -> ViewportColors:
        """The color overrides for this viewport.

        Returns
        -------
        ViewportColors
            The color overrides for this viewport.

        Examples
        --------
        >>> viewer.viewport_colors  # doctest: +SKIP

        """
        return self._viewport.colors

    @property
    def viewport_base_theme(self) -> Theme:
        """The palette used as the default for viewport colors.

        Returns
        -------
        Theme
            The palette used as the default for viewport colors.

        Examples
        --------
        >>> viewer.viewport_base_theme  # doctest: +SKIP

        """
        return self._viewport.base_theme

    @property
    def scene_refreshed(self) -> "SignalInstance":
        """Signal emitted after Viewer has applied a document change.

        Returns
        -------
        SignalInstance
            Signal emitted after Viewer has applied a document change.

        Examples
        --------
        >>> viewer.scene_refreshed  # doctest: +SKIP

        """
        return self._window.scene_refreshed

    @property
    def selection_changed(self) -> "SignalInstance":
        """Signal emitted when the selected scene-object GUIDs change.

        Returns
        -------
        SignalInstance
            Signal emitted when the selected scene-object GUIDs change.

        Examples
        --------
        >>> viewer.selection_changed  # doctest: +SKIP

        """
        return self._window.selection_changed

    @property
    def item_selection_changed(self) -> "SignalInstance":
        """Signal emitted when the selected document items change.

        Returns
        -------
        SignalInstance
            The data selection notification.

        Examples
        --------
        >>> viewer.item_selection_changed.connect(update_items)  # doctest: +SKIP

        """
        return self._window.item_selection_changed

    @property
    def selected_item_guids(self) -> tuple[UUID, ...]:
        """Return the selected data GUIDs, including any unplaced items.

        Returns
        -------
        tuple[UUID, ...]
            The item identifiers in selection order.

        Examples
        --------
        >>> viewer.selected_item_guids  # doctest: +SKIP

        """
        return self._selected_item_guids

    @property
    def annotation_selection_changed(self) -> "SignalInstance":
        """Notify listeners when selected annotation entries or groups change.

        Returns
        -------
        SignalInstance
            The annotation selection notification.

        Examples
        --------
        >>> viewer.annotation_selection_changed.connect(refresh_annotations)  # doctest: +SKIP

        """
        return self._window.annotation_selection_changed

    @property
    def selected_annotation_guids(self) -> tuple[UUID, ...]:
        """Return the selected annotation entry and group identifiers.

        Returns
        -------
        tuple[UUID, ...]
            The entry and group GUIDs in selection order.

        Examples
        --------
        >>> viewer.selected_annotation_guids  # doctest: +SKIP

        """
        return self._selected_annotation_guids

    @property
    def viewport_selection_cleared(self) -> "SignalInstance":
        """Signal emitted when an empty viewport pick replaces the selection.

        Returns
        -------
        SignalInstance
            Signal emitted even when the scene selection was already empty.

        Examples
        --------
        >>> viewer.viewport_selection_cleared  # doctest: +SKIP

        """
        return self._window.viewport_selection_cleared

    @property
    def selected_object_guids(self) -> tuple[UUID, ...]:
        """The selected scene-object GUIDs in selection order.

        Returns
        -------
        tuple[UUID, ...]
            The selected scene-object GUIDs in selection order.

        Examples
        --------
        >>> viewer.selected_object_guids  # doctest: +SKIP

        """
        return self._selected_object_guids

    @property
    def selected_object_guid(self) -> UUID | None:
        """The first selected scene-object GUID, if any.

        Returns
        -------
        UUID | None
            The first selected scene-object GUID, if any.

        Examples
        --------
        >>> viewer.selected_object_guid  # doctest: +SKIP

        """
        return self._selected_object_guids[0] if self._selected_object_guids else None

    @property
    def is_isolated(self) -> bool:
        """Whether the viewport is showing an isolated selection.

        Returns
        -------
        bool
            Whether the viewport is showing an isolated selection.

        Examples
        --------
        >>> viewer.is_isolated  # doctest: +SKIP

        """
        return self._presenter.is_isolated

    def select_object(self, guid: UUID | None) -> None:
        """Select one object or clear the selection.

        Parameters
        ----------
        guid
            The scene occurrence identifier, or None to clear the selection.

        Examples
        --------
        Select an occurrence already present in the working scene.

        >>> viewer.select_object(occurrence.guid)  # doctest: +SKIP

        """
        self.select_objects((guid,) if guid is not None else ())

    def select_objects(self, guids: Iterable[UUID]) -> None:
        """Set the selected objects, preserving the supplied order.

        Parameters
        ----------
        guids
            The scene occurrence identifiers.

        Examples
        --------
        Select two occurrences from the working scene.

        >>> viewer.select_objects((base.guid, cover.guid))  # doctest: +SKIP

        """
        selection = tuple(dict.fromkeys(guids))
        highlights = self._presenter.highlighted_objects(selection)
        self._viewport.set_selected(highlights)
        if selection != self._selected_object_guids:
            self._selected_object_guids = selection
            self.selection_changed.emit()

    def select_annotations(self, guids: Iterable[UUID]) -> None:
        """Select annotation rows and highlight their visible entries.

        Parameters
        ----------
        guids
            Entry and group GUIDs from the working scene. A group selects its
            members for highlighting. Unknown GUIDs are ignored.

        Examples
        --------
        >>> viewer.select_annotations((dimension.guid,))  # doctest: +SKIP

        """
        scene = self.scene
        entries = {entry.guid for entry in scene.annotations}
        groups = {group.guid: group.members for group in getattr(scene, "annotation_groups", ())}
        selection = tuple(guid for guid in dict.fromkeys(guids) if guid in entries or guid in groups)
        highlights = frozenset(member for guid in selection for member in groups.get(guid, (guid,)))
        self._viewport.set_selected_annotations(highlights)
        if selection != self._selected_annotation_guids:
            self._selected_annotation_guids = selection
            self.annotation_selection_changed.emit()

    def toggle_grid(self) -> None:
        """Show or hide the viewport grid and axes.

        Examples
        --------
        >>> viewer.toggle_grid()  # doctest: +SKIP

        """
        self._viewport.toggle_grid()

    def select_items(self, guids: Iterable[UUID]) -> None:
        """Select document data and highlight the scene objects that use it.

        Parameters
        ----------
        guids
            Item identifiers from the working document. Ignore missing identifiers.

        Examples
        --------
        >>> viewer.select_items((point.guid,))  # doctest: +SKIP

        """
        self._set_item_selection(guids)
        selected = set(self._selected_item_guids)
        self.select_objects(obj.guid for obj in self.scene.objects if obj.item_guid in selected)

    def _set_item_selection(self, guids: Iterable[UUID]) -> None:
        """Update the data selection without changing the scene selection.

        Parameters
        ----------
        guids
            Item identifiers to retain if they are still in the document.

        Examples
        --------
        >>> viewer._set_item_selection(())  # doctest: +SKIP

        """
        store = self.editor.document.item_store
        selection = tuple(guid for guid in dict.fromkeys(guids) if guid in store)
        if selection != self._selected_item_guids:
            self._selected_item_guids = selection
            self.item_selection_changed.emit()

    def new_document(self) -> None:
        """Replace the working document with an empty scene and clear the edit history.

        Examples
        --------
        >>> viewer.new_document()  # doctest: +SKIP

        """
        self._replace_document(SceneDocument(Scene(context=self.scene.context)), None)

    def add_scene(self, name: str) -> Scene:
        """Create and activate an empty scene over the document's existing data.

        Parameters
        ----------
        name
            The scene name shown in the Scene sidebar.

        Returns
        -------
        Scene
            The new active Core scene.

        Examples
        --------
        >>> inspection = viewer.add_scene("Inspection")  # doctest: +SKIP
        >>> viewer.scene is inspection  # doctest: +SKIP
        True

        """
        name = name.strip()
        if not name:
            raise ValueError("Enter a name for the new scene.")
        scene = Scene(name, context=self.scene.context)
        self.editor.execute(AddScene(scene), label=f"Add scene {name!r}")
        return scene

    def activate_scene(self, guid: UUID) -> bool:
        """Switch the Scene tree and viewport to another scene in the document.

        Parameters
        ----------
        guid
            The GUID of a scene in the working document.

        Returns
        -------
        bool
            Whether the active scene changed.

        Examples
        --------
        >>> original = viewer.scene.guid  # doctest: +SKIP
        >>> inspection = viewer.add_scene("Inspection")  # doctest: +SKIP
        >>> viewer.activate_scene(original)  # doctest: +SKIP
        True

        """
        scene = self.scenes.get(guid)
        if scene is None:
            raise ValueError(f"No document scene has GUID {guid}.")
        return self.editor.execute(ActivateScene(guid), label=f"Activate scene {scene.name!r}")

    def open_document(self, path: Path) -> None:
        """Load and present a working document from the supplied path.

        Parameters
        ----------
        path
            The file containing the scene and all bound items.

        Examples
        --------
        Open an existing scene archive.

        >>> viewer.open_document(Path("survey.compasscene"))  # doctest: +SKIP

        """
        self._replace_document(self.store.load(path), path)

    def save_document(self, path: Path | None = None) -> None:
        """Save to the supplied path or the file backing the current document.

        Parameters
        ----------
        path
            The output path, or None to reuse the current document path.

        Examples
        --------
        >>> viewer.save_document(Path("survey.compasscene"))  # doctest: +SKIP

        """
        path = path if path is not None else self._document_path
        if path is None:
            raise ValueError("Choose a file path before saving a new document.")
        self.store.save(self.editor.document, path)
        self._document_path = path
        self.editor.mark_saved()

    def export_scene(self, path: Path, *, selected: bool = False) -> None:
        """Export the working scene or the currently selected branches.

        Parameters
        ----------
        path
            The destination JSON, USD, or glTF file. Without a suffix, use JSON.
        selected
            Whether to export only the selected occurrences and their descendants.

        Examples
        --------
        >>> viewer.export_scene(Path("survey.json"))  # doctest: +SKIP
        >>> viewer.export_scene(Path("detail.gltf"), selected=True)  # doctest: +SKIP

        """
        export_scene(self.scene, path if path.suffix else path.with_suffix(".json"), selection=self.selected_object_guids if selected else None, renderer=self._scene_renderer)

    def save_screenshot(self, path: Path) -> None:
        """Save the displayed viewport and its visible overlays as a PNG.

        The Viewer must be visible. The image uses the viewport's device pixel size.

        Parameters
        ----------
        path
            The destination file. Append the PNG suffix if omitted.

        Examples
        --------
        In a running Viewer, save the current view from a script or an action.

        >>> viewer.save_screenshot(Path("screenshot.png"))  # doctest: +SKIP

        """
        if path.suffix and path.suffix.lower() != ".png":
            raise ValueError("A screenshot uses a .png file.")
        destination = path if path.suffix else path.with_suffix(".png")
        image = self._capture_viewport_image()
        with TemporaryDirectory(dir=destination.parent) as directory:
            staged = Path(directory) / destination.name
            if not image.save(str(staged)):
                raise OSError(f"Could not write screenshot to {destination}.")
            staged.replace(destination)

    def capture_animation(self, path: Path, update: "Callable[[int], None]", *, frames: int, fps: int = 24) -> Path:
        """Capture a scripted animation from the open viewport as an H.264 MP4.

        Run the update on the GUI thread before each capture. The video includes
        visible overlays and uses the viewport's device pixel size. Keep the
        viewport size fixed while capturing. FFmpeg pads odd dimensions by one pixel.
        The Viewer retains the state produced by the updates.

        Parameters
        ----------
        path
            The destination file. Append the MP4 suffix if omitted.
        update
            A callback receiving a zero-based frame number. Use it to update
            the camera or scene before the frame is captured.
        frames
            The positive number of frames to capture.
        fps
            The positive playback frame rate.

        Returns
        -------
        Path
            The destination of the completed animation.

        Examples
        --------
        In an open Viewer with FFmpeg available, play a saved camera move in
        the viewport and capture it with the current overlays.

        >>> def update(frame):  # doctest: +SKIP
        ...     viewer.set_camera_settings(move.sample(frame / 24))
        >>> viewer.capture_animation(Path("animation.mp4"), update, frames=49, fps=24)  # doctest: +SKIP

        """
        if frames <= 0 or fps <= 0:
            raise ValueError("Frame count and frame rate must be positive.")
        if path.suffix and path.suffix.lower() != ".mp4":
            raise ValueError("A captured animation uses an .mp4 file.")
        if not self._viewport.isVisible():
            raise RuntimeError("Show the Viewer window before capturing an animation.")
        destination = path if path.suffix else path.with_suffix(".mp4")

        from .desktop.drawing_video import write_mp4

        with closing(self._animation_images(update, frames)) as images:
            write_mp4(destination, images, fps=fps)
        return destination

    def export_cutting_plane(self, guid: UUID, path: Path, *, perspective: bool = False, size: tuple[int, int] = (1600, 1200)) -> None:
        """Export a Section as SVG or a Clip as a plane-aligned PNG.

        The export uses the current object visibility and isolation. It evaluates
        the named plane independently and leaves the Viewer camera and selection alone.

        Parameters
        ----------
        guid
            The cutting plane to export, including a disabled plane.
        path
            The destination file. The corresponding suffix is added when omitted.
        perspective
            Use perspective for a Clip. Sections use orthographic projection.
        size
            The PNG width and height in pixels. SVG drawings are sized to the outlines.

        Examples
        --------
        >>> section = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Floor section")
        >>> clip = CuttingPlane(Plane.worldXY(), CutMode.CLIP, "Floor clip")
        >>> viewer.set_cutting_planes([section, clip])  # doctest: +SKIP
        >>> viewer.export_cutting_plane(section.guid, Path("floor.svg"))  # doctest: +SKIP
        >>> viewer.export_cutting_plane(clip.guid, Path("floor-clip.png"), perspective=True)  # doctest: +SKIP

        """
        entry = next((plane for plane in self.cutting_planes if plane.guid == guid), None)
        if entry is None:
            raise ValueError("Choose a cutting plane in this Viewer to export.")
        section = entry.mode is CutMode.SECTION
        suffix = ".svg" if section else ".png"
        if path.suffix and path.suffix.lower() != suffix:
            raise ValueError(f"A {entry.mode.value.lower()} export uses a {suffix} file.")
        destination = path if path.suffix else path.with_suffix(suffix)
        if section and perspective:
            raise ValueError("Section line drawings use orthographic projection.")
        drawing = self._presenter.drawing_for_cut(entry)
        if section:
            write_section_svg(destination, drawing, entry)
            return

        from .desktop.drawing_image import render_drawing_image
        from .desktop.viewport import Viewport
        from .desktop.viewport import surface_format

        width, height = size
        if width <= 0 or height <= 0:
            raise ValueError("Clip image width and height must be positive.")
        positions = drawing.positions()
        if not len(positions):
            raise ValueError("This plane has no retained visible geometry to export.")
        matrix = clip_view_matrix(positions, entry.plane, size, perspective=perspective, field_of_view=self.field_of_view)
        image = render_drawing_image(
            drawing,
            matrix,
            size,
            surface_format=self._viewport.format() if isinstance(self._viewport, Viewport) else surface_format(self.config.viewport.samples),
            mode=self.render_mode,
            background=self._viewport.colors.apply(self.viewport_base_theme).background,
        )
        with TemporaryDirectory(dir=destination.parent) as directory:
            staged = Path(directory) / destination.name
            if not image.save(str(staged)):
                raise OSError(f"Could not write clip image to {destination}.")
            staged.replace(destination)

    def export_camera_move(self, move: "CameraMove", path: Path, *, size: tuple[int, int] = (1280, 720), fps: int = 24) -> None:
        """Render a fixed-rate PNG sequence without changing the Viewer camera.

        Include the starting and ending cameras. Render the scene geometry
        currently displayed, with its isolation, cuts, and render mode.

        Parameters
        ----------
        move
            The camera move to sample.
        path
            A new directory that will contain the numbered PNG frames.
        size
            The output width and height in pixels.
        fps
            The positive number of frames per second.

        Examples
        --------
        >>> from compas_desktop import CameraMove
        >>> move = CameraMove(viewer.saved_views["West"], viewer.saved_views["East"], 2)  # doctest: +SKIP
        >>> viewer.export_camera_move(move, Path("orbit-frames"))  # doctest: +SKIP

        """
        if fps <= 0 or any(dimension <= 0 for dimension in size):
            raise ValueError("Frame rate, width, and height must be positive.")
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"Choose a new directory for the PNG sequence: {path}.")

        digits = max(6, len(str(ceil(move.duration * fps))))
        with TemporaryDirectory(dir=path.parent) as directory:
            staged = Path(directory) / "frames"
            staged.mkdir()
            with closing(self._camera_move_images(move, size, fps)) as images:
                for index, image in enumerate(images):
                    filename = staged / f"frame-{index:0{digits}d}.png"
                    if not image.save(str(filename)):
                        raise OSError(f"Could not write {filename.name}.")
            staged.rename(path)

    def export_camera_move_video(self, move: "CameraMove", path: Path, *, size: tuple[int, int] = (1280, 720), fps: int = 24) -> Path:
        """Export a camera move as an H.264 MP4 video using FFmpeg.

        Render both endpoints and the intervening frames with the current
        scene, cuts, isolation, and render mode.

        Parameters
        ----------
        move
            The camera move to sample.
        path
            The file to write. Append `.mp4` if the path has no suffix.
        size
            The output width and height in pixels. Both must be positive and even.
        fps
            The positive number of frames per second.

        Returns
        -------
        Path
            The destination of the completed video.

        Examples
        --------
        Export from a desktop Qt session with FFmpeg available.

        >>> from compas_desktop import CameraMove
        >>> move = CameraMove(viewer.saved_views["West"], viewer.saved_views["East"], 2)  # doctest: +SKIP
        >>> viewer.export_camera_move_video(move, Path("orbit.mp4"))  # doctest: +SKIP

        """
        if fps <= 0 or any(dimension <= 0 or dimension % 2 for dimension in size):
            raise ValueError("MP4 export needs a positive frame rate and positive, even image dimensions.")
        if path.suffix and path.suffix.lower() != ".mp4":
            raise ValueError("Camera move videos use an .mp4 file.")
        destination = path if path.suffix else path.with_suffix(".mp4")

        from .desktop.drawing_video import write_mp4

        with closing(self._camera_move_images(move, size, fps)) as images:
            write_mp4(destination, images, fps=fps)
        return destination

    def _capture_viewport_image(self) -> "QImage":
        """Capture the visible viewport and its overlays or report a failed capture.

        Returns
        -------
        QImage
            The composited viewport image at device resolution.

        Examples
        --------
        After opening the Viewer, capture the complete viewport.

        >>> image = viewer._capture_viewport_image()  # doctest: +SKIP

        """
        if not self._viewport.isVisible():
            raise RuntimeError("Show the Viewer window before capturing the viewport.")
        image = self._viewport.capture_image()
        if image.isNull():
            raise RuntimeError("The viewport did not produce an image.")
        return image

    def _animation_images(self, update: "Callable[[int], None]", frames: int) -> "Generator[QImage, None, None]":
        """Apply each script update and capture its resulting viewport frame.

        Parameters
        ----------
        update
            The callback that prepares each zero-based frame.
        frames
            The number of frames to capture.

        Yields
        ------
        QImage
            The viewport image after each update.

        Examples
        --------
        With the Viewer open, capture two frames one at a time.

        >>> for image in viewer._animation_images(update, 2):  # doctest: +SKIP
        ...     print(image.width())

        """
        for frame in range(frames):
            update(frame)
            yield self._capture_viewport_image()

    def _camera_move_images(self, move: "CameraMove", size: tuple[int, int], fps: int) -> "Generator[QImage, None, None]":
        """Render the same camera samples for both image and video export.

        Parameters
        ----------
        move
            The camera move to render.
        size
            The output width and height in pixels.
        fps
            The frame rate for the samples between the endpoints.

        Yields
        ------
        QImage
            One image at a time, starting and ending at the saved views.

        Examples
        --------
        Iterate in a desktop Qt session with OpenGL available.

        >>> with closing(viewer._camera_move_images(move, (1280, 720), 24)) as images:  # doctest: +SKIP
        ...     first = next(images)

        """
        from .desktop.drawing_image import render_drawing_frames
        from .desktop.viewport import Viewport
        from .desktop.viewport import surface_format

        drawing = self._presenter.drawing
        camera = Camera()
        positions = drawing.positions()
        camera.fit(positions)
        camera.set_clip_bounds(positions)
        format = self._viewport.format() if isinstance(self._viewport, Viewport) else surface_format(self.config.viewport.samples)
        background = self._viewport.colors.apply(self.viewport_base_theme).background
        last_frame = ceil(move.duration * fps)
        if (last_frame - 1) / fps >= move.duration:
            last_frame -= 1
        with render_drawing_frames(drawing, size, surface_format=format, mode=self.render_mode, background=background) as render:
            for index in range(last_frame + 1):
                time = move.duration if index == last_frame else index / fps
                camera.set_settings(move.sample(time))
                yield render(camera.matrix(*size))

    def add_items(self, items: Iterable["Data"], *, parent: UUID | None = None) -> tuple["SceneObject", ...]:
        """Add document data and select its scene occurrences as a single edit.

        Passing an item from the document store binds a new occurrence to that same item.

        Parameters
        ----------
        items
            COMPAS data with a Desktop drawing handler.
        parent
            The destination group GUID or None to append at scene level.

        Returns
        -------
        tuple[SceneObject, ...]
            The inserted scene occurrences in input order.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> (occurrence,) = viewer.add_items([Point(1, 2, 3)])  # doctest: +SKIP

        """
        known_items = dict(self.editor.document.item_store)
        objects = []
        for item in items:
            if item.guid in known_items and known_items[item.guid] is not item:
                item = item.copy()
            known_items[item.guid] = item
            obj = get_sceneobject_cls(item)(item=item)
            self._scene_renderer.draw_object(obj)
            objects.append(obj)
        if self.editor.execute(InsertObjects(tuple(objects), parent), label="Add items"):
            self.select_objects(obj.guid for obj in objects)
        return tuple(objects)

    def add_data(self, items: Iterable["Data"]) -> bool:
        """Insert data into the working document as a single undoable edit.

        An item already stored by identity is reused. Conflicting GUIDs are copied.

        Parameters
        ----------
        items
            COMPAS data to add to the inventory.

        Returns
        -------
        bool
            Whether the edit added any data.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> viewer.add_data([Point(1, 2, 3)])  # doctest: +SKIP
        True

        """
        return self.editor.execute(InsertData(tuple(items)))

    def import_data(self, path: Path) -> bool:
        """Load COMPAS JSON or Gaussian splats into the inventory as one edit.

        Parameters
        ----------
        path
            A COMPAS JSON file or a Gaussian splat PLY or SPZ file.

        Returns
        -------
        bool
            Whether any data was added to the inventory.

        Examples
        --------
        >>> viewer.import_data(Path("survey-points.json"))  # doctest: +SKIP
        True

        """
        file_store = self.store if isinstance(self.store, SceneFileStore) else SceneFileStore()
        return self.add_data(file_store.load_data(path))

    def export_data(self, path: Path, *, selected: bool = False) -> None:
        """Export document items as a list of COMPAS JSON objects.

        Parameters
        ----------
        path
            The destination file. Append the JSON suffix if omitted.
        selected
            Whether to export only the selected data items.

        Examples
        --------
        >>> viewer.export_data(Path("survey-points.json"), selected=True)  # doctest: +SKIP

        """
        path = path if path.suffix else path.with_suffix(".json")
        store = self.editor.document.item_store
        items = [store[guid] for guid in self.selected_item_guids] if selected else list(store.values())
        with TemporaryDirectory(dir=path.parent) as directory:
            staged = Path(directory) / path.name
            json_dump(items, staged, pretty=True)
            staged.replace(path)

    def can_place_data(self, item: "Data") -> bool:
        """Check whether the active renderer can display an occurrence of an item.

        Parameters
        ----------
        item
            The data to check.

        Returns
        -------
        bool
            Whether the item has a Core scene-object type with drawing support.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> viewer.can_place_data(Point(1, 2, 3))  # doctest: +SKIP
        True

        """
        try:
            return self._scene_renderer.supports(get_sceneobject_cls(item), item=item)
        except SceneObjectNotRegisteredError:
            return False

    def color_mesh_vertices(
        self,
        mesh: MeshObject | UUID,
        source: "VertexSource",
        *,
        colormap: "ColorMapName | ColorMap" = "viridis",
        value_range: tuple[float, float] | None = None,
        show_legend: bool | None = None,
    ) -> bool:
        """Color a mesh's vertices and faces from scalar vertex data as one undoable edit.

        Parameters
        ----------
        mesh
            A mesh occurrence in the working scene or its GUID.
        source
            A numeric vertex attribute name or a callable receiving a vertex key.
            Missing and non-finite values use the default vertex color.
        colormap
            A built-in map name or a COMPAS `ColorMap` instance.
        value_range
            Fixed minimum and maximum for the map. By default the finite data sets
            the bounds. An automatic constant range uses the midpoint color.
        show_legend
            Whether the applied scale can appear in the viewport. None carries over
            the existing map's setting or leaves the legend hidden for a new map.

        Returns
        -------
        bool
            Whether the colors, interpolation, or map settings changed.

        Examples
        --------
        With a mesh occurrence in the Viewer, map a stored attribute or compute
        a value from each vertex key.

        >>> viewer.color_mesh_vertices(occurrence, "temperature", colormap="plasma")  # doctest: +SKIP
        >>> viewer.color_mesh_vertices(occurrence, lambda key: occurrence.mesh.vertex_coordinates(key)[2])  # doctest: +SKIP

        """
        occurrence = self._mesh_occurrence(mesh)
        values = vertex_scalars(occurrence.mesh, source)
        vertex_color = cast(ColorDict, occurrence.vertexcolor)
        default = getattr(vertex_color, "default_override", vertex_color.default)
        colors = map_vertex_colors(values, colormap, value_range, default)
        previous = self.editor.document.mesh_colormap(occurrence.guid)
        applied = MeshColorMap(
            source if isinstance(source, str) else None,
            ColorMap(colormap.colors).colors if isinstance(colormap, ColorMap) else colormap,
            value_range if value_range is not None else (min(values.values()), max(values.values())),
            value_range is not None,
            bool(previous and previous.show_legend) if show_legend is None else show_legend,
            previous.previous_colors if previous is not None else deepcopy(vertex_color),
            previous.previous_interpolation if previous is not None else occurrence.use_vertexcolors,
        )
        return self.editor.execute(SetMeshVertexColors(occurrence.guid, colors, True, applied), label="Color mesh by vertex data")

    def remove_mesh_colormap(self, mesh: MeshObject | UUID) -> bool:
        """Undoably remove a mesh's map and restore its previous vertex colors.

        For colors saved without map settings, clear the per-vertex overrides
        and use ordinary face colors.

        Parameters
        ----------
        mesh
            A mesh occurrence in the working scene or its GUID.

        Returns
        -------
        bool
            Whether the map or vertex colors changed.

        Examples
        --------
        >>> viewer.remove_mesh_colormap(occurrence)  # doctest: +SKIP

        """
        occurrence = self._mesh_occurrence(mesh)
        applied = self.editor.document.mesh_colormap(occurrence.guid)
        current = cast(ColorDict, occurrence.vertexcolor)
        colors = deepcopy(applied.previous_colors) if applied is not None else ColorDict()
        colors.default = current.default_override
        interpolate = applied.previous_interpolation if applied is not None else False
        label = "Remove mesh color map" if applied is not None else "Clear mesh vertex colors"
        return self.editor.execute(SetMeshVertexColors(occurrence.guid, colors, interpolate), label=label)

    def set_mesh_colormap_legend(self, mesh: MeshObject | UUID, visible: bool) -> bool:
        """Change the visibility of an applied scale without recalculating its colors.

        Parameters
        ----------
        mesh
            A mesh occurrence in the working scene or its GUID.
        visible
            Whether to display the scale while the mapped mesh is visible.

        Returns
        -------
        bool
            Whether the setting changed for an existing map.

        Examples
        --------
        >>> viewer.set_mesh_colormap_legend(occurrence, True)  # doctest: +SKIP

        """
        occurrence = self._mesh_occurrence(mesh)
        applied = self.editor.document.mesh_colormap(occurrence.guid)
        if applied is None or applied.show_legend == visible:
            return False
        colors = cast(ColorDict, occurrence.vertexcolor)
        edit = SetMeshVertexColors(occurrence.guid, colors, occurrence.use_vertexcolors, replace(applied, show_legend=visible))
        return self.editor.execute(edit, label="Set mesh color scale visibility")

    def run_action(self, action_id: str) -> None:
        """Run a registered action, including actions without a UI control.

        Parameters
        ----------
        action_id
            The ID of a registered Viewer action.

        Examples
        --------
        >>> viewer.run_action("viewer.fit")  # doctest: +SKIP

        """
        self._actions[action_id].run(self)

    @property
    def is_measuring_distance(self) -> bool:
        """Whether Measure Distance is on or displaying its result.

        Returns
        -------
        bool
            True until the active distance measurement is cleared.

        Examples
        --------
        >>> viewer.is_measuring_distance  # doctest: +SKIP

        """
        return self._viewport.is_inspecting_distance

    def measure_distance(self) -> None:
        """Toggle the viewport's transient distance measurement.

        Examples
        --------
        Start measuring, click two grid points or geometry vertices, then clear the result.

        >>> viewer.measure_distance()  # doctest: +SKIP
        >>> viewer.measure_distance()  # doctest: +SKIP

        """
        self._viewport.measure_distance()

    def add_annotation(self, entry: SceneAnnotation) -> None:
        """Attach an annotation to the working scene as an undoable edit.

        Parameters
        ----------
        entry
            The detached Core annotation entry and its item.

        Examples
        --------
        >>> from compas.scene import SceneAnnotation, TextAnnotation
        >>> entry = SceneAnnotation(TextAnnotation("North", [0, 0, 0]), name="North")
        >>> viewer.add_annotation(entry)  # doctest: +SKIP

        """
        self.editor.execute(AddAnnotation(entry), label=f"Add {entry.name}")

    def add_fixed_distance_dimension(self) -> None:
        """Start picking two points for a saved fixed distance dimension.

        Examples
        --------
        Start the tool, then click two visible snap points in the viewport.

        >>> viewer.add_fixed_distance_dimension()  # doctest: +SKIP

        """
        self._viewport.measure_distance(lambda start, end: self._add_distance_dimension(PointAnchor(start), PointAnchor(end)))

    @property
    def can_add_associative_distance_dimension(self) -> bool:
        """Whether the displayed scene supplies any associative snap targets.

        Returns
        -------
        bool
            True when a displayed point, line, node, or vertex can anchor a dimension.

        Examples
        --------
        >>> viewer.can_add_associative_distance_dimension  # doctest: +SKIP

        """
        drawing = self._presenter.drawing
        return bool(drawing.anchors or drawing.anchor_lines)

    def add_associative_distance_dimension(self) -> None:
        """Start picking two component anchors for a saved associative dimension.

        Examples
        --------
        Start the tool, then click a point, line, node, or vertex for each endpoint.

        >>> viewer.add_associative_distance_dimension()  # doctest: +SKIP

        """
        if self.can_add_associative_distance_dimension:
            self._viewport.measure_distance(on_anchors=partial(self._add_distance_dimension, name="Associative distance dimension"))

    def _add_distance_dimension(self, start: "PointAnchor | ComponentAnchor", end: "PointAnchor | ComponentAnchor", *, name: str = "Distance dimension") -> None:
        """Create and select an undoable dimension with the supplied anchors.

        Parameters
        ----------
        start, end
            The fixed coordinates or scene component references.
        name
            The name of the new annotation.

        Examples
        --------
        >>> viewer._add_distance_dimension(PointAnchor((0, 0, 0)), PointAnchor((4, 0, 0)))  # doctest: +SKIP

        """
        item = DistanceDimension(start, end)
        entry = SceneAnnotation(item, name=name, style=DimensionStyle(label_offset=18))
        self.add_annotation(entry)
        self.select_annotations((entry.guid,))

    def fit_scene(self) -> None:
        """Frame the displayed scene geometry.

        Examples
        --------
        >>> viewer.fit_scene()  # doctest: +SKIP

        """
        self._viewport.fit_scene()

    def focus_selected(self) -> None:
        """Frame the visible selected geometry, including descendants of selected groups.

        Examples
        --------
        >>> viewer.focus_selected()  # doctest: +SKIP

        """
        drawing = self._presenter.drawing
        visible = self._presenter.highlighted_objects(self._selected_object_guids)
        if visible:
            self._viewport.fit(drawing.positions(frozenset(visible)))

    def isolate_selected(self) -> None:
        """Show and frame the visible selected geometry in the viewport.

        Examples
        --------
        >>> viewer.isolate_selected()  # doctest: +SKIP

        """
        if self._selected_object_guids:
            self._set_isolation(self._selected_object_guids)

    def end_isolation(self) -> None:
        """Restore and frame the whole visible scene.

        Examples
        --------
        >>> viewer.end_isolation()  # doctest: +SKIP

        """
        if self.is_isolated:
            self._set_isolation(())

    def set_view(self, view: View) -> None:
        """Choose a camera preset.

        Parameters
        ----------
        view
            The requested camera preset.

        Examples
        --------
        >>> viewer.set_view(View.TOP)  # doctest: +SKIP

        """
        self._viewport.set_view(view)

    def set_render_mode(self, mode: RenderMode) -> None:
        """Change the viewport rendering mode.

        Parameters
        ----------
        mode
            The mode to apply to the current viewport.

        Examples
        --------
        >>> viewer.set_render_mode(RenderMode.WIREFRAME)  # doctest: +SKIP

        """
        if mode is self.render_mode:
            return
        if self._presenter.set_wireframe(mode is RenderMode.WIREFRAME):
            self._viewport.set_drawing(self._presenter.drawing)
            self.select_objects(self._selected_object_guids)
        self._viewport.set_render_mode(mode)
        self._window.render_mode_changed.emit()

    def set_cut_plane(self, plane: Plane | None, *, mode: CutMode = CutMode.CLIP) -> None:
        """Replace the viewport list with a single world-space cutting plane.

        Section mode shows the surface intersection lines. Clip mode also
        shows the scene geometry on the plane and opposite its normal.
        The preview is transient and clears when the document is replaced.

        Parameters
        ----------
        plane
            The plane to copy, or None to clear the preview.
        mode
            Whether to show the section alone or also show the retained side.

        Examples
        --------
        >>> viewer.set_cut_plane(Plane.worldXY(), mode=CutMode.SECTION)  # doctest: +SKIP
        >>> viewer.set_cut_plane(None)  # doctest: +SKIP

        """
        if plane is None:
            self.set_cutting_planes(())
            return
        mode = CutMode(mode)
        self.set_cutting_planes((CuttingPlane(plane, mode, mode.value),))

    def set_cutting_planes(self, planes: Iterable[CuttingPlane]) -> None:
        """Replace the viewport plane list and update display, picking, and snapping.

        Enabled Clip planes combine as half-spaces. Section outlines are drawn
        within the retained volume. When only Section planes are enabled, the
        viewport displays their outlines. Replacing the document clears the list.

        Parameters
        ----------
        planes
            The ordered entries to copy, including disabled entries.

        Examples
        --------
        >>> floor = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Floor section")
        >>> east = CuttingPlane(Plane([2, 0, 0], [1, 0, 0]), CutMode.CLIP, "East clip")
        >>> viewer.set_cutting_planes([floor, east])  # doctest: +SKIP

        """
        self._presenter.set_cutting_planes(planes)
        self._viewport.set_drawing(self._presenter.drawing)
        self.select_objects(self._selected_object_guids)
        self.cutting_planes_changed.emit()

    def set_field_of_view(self, degrees: float) -> None:
        """Change the perspective field of view.

        Parameters
        ----------
        degrees
            The perspective field of view in degrees.

        Examples
        --------
        >>> viewer.set_field_of_view(55)  # doctest: +SKIP

        """
        self._viewport.set_field_of_view(degrees)

    def set_camera_settings(self, settings: "CameraSettings") -> None:
        """Apply settings to this viewer's camera.

        Parameters
        ----------
        settings
            The authored camera state to apply to this viewport.

        Examples
        --------
        >>> viewer.set_camera_settings(viewer.camera_settings.with_view(View.FRONT))  # doctest: +SKIP

        """
        self._viewport.set_camera_settings(settings)

    def set_camera_position(self, position: Iterable[float], target: Iterable[float]) -> None:
        """Set a perspective camera using a world-space eye and target.

        Parameters
        ----------
        position
            The three world-space coordinates of the camera eye.
        target
            The three world-space coordinates to look at.

        Examples
        --------
        >>> viewer.set_camera_position((6, -8, 4), (0, 0, 1))  # doctest: +SKIP

        """
        self.set_camera_settings(self.camera_settings.with_position(position, target))

    def save_view(self, name: str) -> bool:
        """Store the current camera under a name, replacing that name if it exists.

        Parameters
        ----------
        name
            The view name. Leading and trailing whitespace is removed.

        Returns
        -------
        bool
            Whether the document's saved views changed.

        Examples
        --------
        >>> viewer.save_view("Overview")  # doctest: +SKIP
        True

        """
        return self.editor.execute(SetSavedView(name, self.camera_settings), label=f"Save view {name.strip()}")

    def restore_view(self, name: str) -> None:
        """Restore a named camera view in the active document.

        Parameters
        ----------
        name
            The name of an existing saved view.

        Examples
        --------
        >>> viewer.restore_view("Overview")  # doctest: +SKIP

        """
        self.set_camera_settings(self.saved_views[name.strip()])

    def remove_saved_view(self, name: str) -> bool:
        """Remove a saved camera view in one undoable edit.

        Parameters
        ----------
        name
            The name of the view to remove.

        Returns
        -------
        bool
            Whether the named view was removed.

        Examples
        --------
        >>> viewer.remove_saved_view("Overview")  # doctest: +SKIP
        True

        """
        return self.editor.execute(SetSavedView(name, None), label=f"Remove saved view {name.strip()}")

    def set_grid_settings(self, settings: GridSettings) -> None:
        """Replace the viewport grid settings.

        Parameters
        ----------
        settings
            The visibility, spacing, and interval count for the grid.

        Examples
        --------
        >>> viewer.set_grid_settings(GridSettings(spacing=0.5, steps=12))  # doctest: +SKIP

        """
        self._viewport.set_grid_settings(settings)

    def set_appearance(self, appearance: Appearance) -> None:
        """Choose system, light, or dark mode.

        Parameters
        ----------
        appearance
            The system, light, or dark appearance mode.

        Examples
        --------
        >>> viewer.set_appearance("dark")  # doctest: +SKIP

        """
        self._window.set_appearance(appearance)

    def set_viewport_colors(self, colors: ViewportColors) -> None:
        """Apply explicit viewport colors over the active theme.

        Parameters
        ----------
        colors
            The viewport color overrides.

        Examples
        --------
        >>> viewer.set_viewport_colors(ViewportColors(background=(0.1, 0.2, 0.3)))  # doctest: +SKIP

        """
        self._viewport.set_colors(colors)

    def has_panel(self, panel_id: str) -> bool:
        """Check whether the current layout mounts a registered panel.

        Parameters
        ----------
        panel_id
            The panel's registered identifier.

        Returns
        -------
        bool
            Whether the panel is mounted in this Viewer.

        Examples
        --------
        >>> viewer.has_panel("viewer.console")  # doctest: +SKIP

        """
        return self._window.panel_dock(panel_id) is not None

    def is_panel_visible(self, panel_id: str) -> bool:
        """Check whether a mounted panel is set to be visible.

        Parameters
        ----------
        panel_id
            The panel's registered identifier.

        Returns
        -------
        bool
            Whether the panel is open in the layout.

        Examples
        --------
        >>> viewer.is_panel_visible("viewer.console")  # doctest: +SKIP

        """
        dock = self._window.panel_dock(panel_id)
        return dock is not None and not dock.isHidden()

    def toggle_panel(self, panel_id: str) -> None:
        """Show or hide a mounted panel, switching to it if it shares a sidebar.

        Parameters
        ----------
        panel_id
            The panel's registered identifier.

        Examples
        --------
        >>> viewer.toggle_panel("viewer.console")  # doctest: +SKIP

        """
        if dock := self._window.panel_dock(panel_id):
            show = dock.isHidden()
            self._window.toggle_panel(panel_id)
            if show and (widget := dock.widget()) is not None:
                widget.setFocus()

    def has_sidebar(self, side: Sidebar) -> bool:
        """Whether the extension layout places a sidebar on this side.

        Parameters
        ----------
        side
            The left or right side of the viewport.

        Returns
        -------
        bool
            True when the requested sidebar is present.

        Examples
        --------
        >>> has_scene_panel = viewer.has_sidebar("right")  # doctest: +SKIP

        """
        return self._window.has_sidebar(side)

    def toggle_sidebar(self, side: Sidebar) -> None:
        """Show or hide the sidebar placed on this side by the layout.

        Parameters
        ----------
        side
            The left or right side of the viewport.

        Examples
        --------
        >>> viewer.toggle_sidebar("right")  # doctest: +SKIP

        """
        self._window.toggle_sidebar(side)

    def refresh_scene(self) -> None:
        """Display edits made directly to the Core scene.

        Examples
        --------
        >>> occurrence.show = False  # doctest: +SKIP
        >>> viewer.refresh_scene()  # doctest: +SKIP

        """
        self.editor.refresh_scene()

    def on[R](self, interval: int, frames: int | None = None, *, capture: Path | None = None, fps: float | None = None) -> "Callable[[Callable[[int], R]], Callable[[int], R]]":
        """Decorate a callback that runs on a timer and optionally capture its frames.

        Each callback receives a zero-based frame number. The timer starts when
        the Viewer opens, or immediately if it is already visible. Recording
        captures the viewport and overlays after each callback and saves the MP4
        when the timer ends or the window closes. Keep the viewport size fixed
        during recording.

        Parameters
        ----------
        interval
            The positive timer interval in milliseconds.
        frames
            The maximum number of calls, or None to run until the Viewer closes.
        capture
            An optional MP4 destination. Append the MP4 suffix if omitted.
        fps
            The optional playback frame rate for capture. Defaults to 1000 divided
            by the timer interval.

        Returns
        -------
        Callable[[Callable[[int], R]], Callable[[int], R]]
            A decorator that registers the callback and returns it unchanged.

        Examples
        --------
        Register the callback before showing the window. Recording needs FFmpeg
        with libx264.

        >>> @viewer.on(interval=40, frames=50, capture=Path("orbit.mp4"))  # doctest: +SKIP
        ... def update(frame):
        ...     viewer.set_camera_settings(move.sample(frame / 25))
        >>> viewer.show()  # doctest: +SKIP

        """
        if interval <= 0 or (frames is not None and frames <= 0):
            raise ValueError("Timer interval and frame count must be positive.")
        if fps is not None and (capture is None or not isfinite(fps) or fps <= 0):
            raise ValueError("A playback frame rate must be positive and requires a capture destination.")
        if capture is not None and capture.suffix and capture.suffix.lower() != ".mp4":
            raise ValueError("A timed capture uses an .mp4 file.")
        destination = capture.with_suffix(".mp4") if capture is not None and not capture.suffix else capture
        rate = 1000 / interval if fps is None else fps

        from .desktop.viewer_timer import ViewerTimer

        def register(callback: "Callable[[int], R]") -> "Callable[[int], R]":
            """Set up a timer for one function and keep the original callable.

            Parameters
            ----------
            callback
                The function receiving the zero-based frame number.

            Returns
            -------
            Callable[[int], R]
                The registered function.

            Examples
            --------
            >>> decorator = viewer.on(interval=1000, frames=3)  # doctest: +SKIP
            >>> decorator(print) is print  # doctest: +SKIP

            """
            ViewerTimer(self, interval, callback, frames, destination, rate)
            return callback

        return register

    def show(self) -> None:
        """Show the window and run Qt when the caller has no active event loop.

        Examples
        --------
        Start the Qt event loop in a desktop session.

        >>> viewer.show()  # doctest: +SKIP

        """
        self._window.show()
        self._viewport.setFocus()
        if self._app.thread().loopLevel() == 0:
            self._app.exec()

    def _replace_document(self, document: SceneDocument, path: Path | None) -> None:
        """Install a prepared document and clear the previous measurement and selection.

        Parameters
        ----------
        document
            The working scene document.
        path
            The new document path, or None for an untitled document.

        Examples
        --------
        >>> viewer._replace_document(document, Path("survey.compasscene"))  # doctest: +SKIP

        """
        presenter = ScenePresenter(document, self._scene_renderer, wireframe=self.render_mode is RenderMode.WIREFRAME)
        self._unsubscribe_editor()
        self.editor = DocumentEditor(document)
        self._unsubscribe_editor = self.editor.subscribe(self._document_changed)
        self._document_path = path
        self._display_scene(presenter)

    def _mesh_occurrence(self, mesh: MeshObject | UUID) -> MeshObject:
        """Resolve a mesh occurrence in the working scene.

        Parameters
        ----------
        mesh
            A mesh occurrence or its GUID.

        Returns
        -------
        MeshObject
            The mesh occurrence in the active scene.

        Examples
        --------
        >>> viewer._mesh_occurrence(occurrence.guid) is occurrence  # doctest: +SKIP

        """
        occurrence = self.scene.object(mesh.guid if isinstance(mesh, MeshObject) else mesh)
        if not isinstance(occurrence, MeshObject):
            raise TypeError("Vertex colormaps require a mesh scene object.")
        return occurrence

    def _refresh_mesh_color_scale(self) -> None:
        """Display an enabled scale for a visible mesh, preferring the selection.

        Examples
        --------
        >>> viewer._refresh_mesh_color_scale()  # doctest: +SKIP

        """
        maps = self.editor.document.mesh_colormaps
        scene = self.scene
        candidates = dict.fromkeys((*self.selected_object_guids, *(guid for scene_guid, guid in reversed(tuple(maps)) if scene_guid == scene.guid)))
        drawing = self._presenter.drawing
        for guid in candidates:
            applied = maps.get((scene.guid, guid))
            if applied is None or not applied.show_legend:
                continue
            occurrence = scene.object_store.get(guid)
            if isinstance(occurrence, MeshObject) and (
                (occurrence.use_vertexcolors and guid in drawing.ranges) or any(batch.guid == guid and batch.primitive is Primitive.POINTS for batch in drawing.components)
            ):
                self._viewport.set_mesh_color_scale(occurrence.name, applied)
                return
        self._viewport.set_mesh_color_scale("", None)

    def _display_scene(self, presenter: ScenePresenter, *, selected_items: tuple[UUID, ...] = ()) -> None:
        """Display a fresh scene presentation and reset scene-specific controls.

        Parameters
        ----------
        presenter
            The prepared drawing for the active scene.
        selected_items
            Shared data items to keep selected when changing scenes.

        Examples
        --------
        Rebuild the scene presentation after switching the active scene.

        >>> viewer._display_scene(presenter)  # doctest: +SKIP

        """
        was_isolated = self._presenter.is_isolated
        self._presenter = presenter
        self._viewport.cancel_distance_measurement()
        self._viewport.set_drawing(presenter.drawing)
        self._viewport.set_annotations(self.scene)
        self.select_items(selected_items)
        self.select_annotations(())
        self.fit_scene()
        self.cutting_planes_changed.emit()
        if was_isolated:
            self._window.isolation_changed.emit()
        self.scene_refreshed.emit()

    def _document_changed(self, change: DocumentChange) -> None:
        """Update presentation and publish the edit to UI controls.

        Parameters
        ----------
        change
            The part of the working document that changed.

        Examples
        --------
        >>> viewer._document_changed(DocumentChange.SCENE)  # doctest: +SKIP

        """
        if change is DocumentChange.ACTIVE_SCENE:
            presenter = ScenePresenter(self.editor.document, self._scene_renderer, wireframe=self.render_mode is RenderMode.WIREFRAME)
            self._display_scene(presenter, selected_items=self._selected_item_guids)
            return
        if self._presenter.refresh(change):
            self._viewport.set_drawing(self._presenter.drawing, changed_placements=self._presenter.placement_updates)
            self.select_objects(guid for guid in self._selected_object_guids if guid in self.scene.object_store)
        self._viewport.set_annotations(self.scene)
        self.select_annotations(self._selected_annotation_guids)
        self._set_item_selection(self._selected_item_guids)
        self.scene_refreshed.emit()

    def _set_isolation(self, selection: tuple[UUID, ...]) -> None:
        """Update viewport isolation and its framing.

        Parameters
        ----------
        selection
            The selected scene occurrence identifiers.

        Examples
        --------
        >>> viewer._set_isolation((occurrence.guid,))  # doctest: +SKIP

        """
        if self._presenter.isolate(selection):
            self._viewport.set_drawing(self._presenter.drawing)
            self.select_objects(self._selected_object_guids)
            self.fit_scene()
            self._window.isolation_changed.emit()

    def _pick_object(self, guid: UUID | None, extend: bool) -> None:
        """Replace or toggle the scene selection after a viewport click.

        Parameters
        ----------
        guid
            The occurrence under the cursor, if one was picked.
        extend
            Whether to toggle the hit occurrence in the existing selection.

        Examples
        --------
        >>> viewer._pick_object(occurrence.guid, extend=True)  # doctest: +SKIP

        """
        if not extend:
            self._pick_objects((guid,) if guid is not None else (), extend=False)
        elif guid is not None:
            if guid in self._selected_object_guids:
                self.select_objects(selected for selected in self._selected_object_guids if selected != guid)
            else:
                self.select_objects((*self._selected_object_guids, guid))

    def _pick_annotation(self, guid: UUID, extend: bool) -> None:
        """Replace or toggle annotation selection after picking the overlay.

        Parameters
        ----------
        guid
            The annotation under the cursor.
        extend
            Whether to toggle the annotation while retaining other selections.

        Examples
        --------
        >>> viewer._pick_annotation(label.guid, extend=False)  # doctest: +SKIP

        """
        selected = self._selected_annotation_guids
        if not extend:
            self.select_items(())
            selected = (guid,)
        elif guid in selected:
            selected = tuple(current for current in selected if current != guid)
        else:
            selected = (*selected, guid)
        self.select_annotations(selected)

    def _pick_objects(self, guids: tuple[UUID, ...], extend: bool, annotations: tuple[UUID, ...] = ()) -> None:
        """Apply a viewport selection and notify listeners on an empty gesture.

        Parameters
        ----------
        guids
            The occurrence GUIDs matched by the viewport gesture.
        extend
            Whether to keep the current selection.
        annotations
            The annotation GUIDs matched by the selection rectangle.

        Examples
        --------
        >>> viewer._pick_objects((base.guid, cover.guid), extend=True)  # doctest: +SKIP

        """
        self.select_objects((*self._selected_object_guids, *guids) if extend else guids)
        self.select_annotations((*self._selected_annotation_guids, *annotations) if extend else annotations)
        if not extend and not guids:
            self._set_item_selection(())
            if not annotations:
                self.viewport_selection_cleared.emit()
