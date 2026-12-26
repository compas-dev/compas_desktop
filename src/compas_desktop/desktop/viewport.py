"""Share Qt viewport interaction and host the OpenGL renderer."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from math import dist
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtCore import QTimer
from PySide6.QtCore import Signal
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QLabel

from ..config import GridSettings
from ..config import RenderMode
from ..interaction import Camera
from ..interaction import View
from ..interaction.shortcuts import FIT_SCENE_SHORTCUT
from ..interaction.shortcuts import FOCUS_SELECTED_SHORTCUT
from ..interaction.shortcuts import VIEW_SHORTCUTS
from ..rendering import SceneDrawing
from ..rendering.opengl_renderer import OpenGLRenderer
from ..rendering.scene_drawing import Primitive
from ..rendering.snap_query import project_snap_point
from ..rendering.viewport_helpers import grid_vertices
from ..theme import LIGHT_THEME
from ..theme import Theme
from ..theme import ViewportColors
from .annotation_overlay import AnnotationOverlay
from .distance_overlay import DistanceOverlay
from .mesh_color_scale import MeshColorScale
from .orientation_overlay import OrientationOverlay
from .selection_overlay import SelectionOverlay

if TYPE_CHECKING:
    from collections.abc import Callable
    from concurrent.futures import Future

    from numpy.typing import NDArray
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QImage
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtGui import QResizeEvent
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QWidget as _WidgetBase

    from compas.scene import ComponentAnchor
    from compas.scene import Scene

    from ..config import ViewportConfig
    from ..interaction import CameraSettings
    from ..mesh_colormap import MeshColorMap
    from ..rendering.snap_query import SnapQuery
    from ..rendering.snap_query import WorldPoint
else:
    # Each concrete viewport supplies the one Qt widget base at runtime.
    _WidgetBase = object


_KEY_VIEWS = {ord(key): view for view, key in VIEW_SHORTCUTS.items()}
_SNAP_WORKER = ThreadPoolExecutor(max_workers=1, thread_name_prefix="viewer-snap")
_BACKGROUND_SNAP_ROWS = 60_000


def surface_format(samples: int = 4) -> QSurfaceFormat:
    """Use the same core profile for the viewport and Qt's compositor.

    Parameters
    ----------
    samples
        The requested number of multisample antialiasing samples.

    Returns
    -------
    QSurfaceFormat
        The OpenGL format to install on the application and use for the viewport.

    Examples
    --------
    >>> surface_format(samples=4).samples()
    4

    """
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    fmt.setSamples(samples)
    return fmt


class _ViewportInteraction(_WidgetBase):
    """Share the camera, picking, and overlays across Qt rendering surfaces.

    Examples
    --------
    A concrete viewport supplies the widget and the frame renderer.

    >>> issubclass(Viewport, _ViewportInteraction)
    True

    """

    object_picked = Signal(object, bool)
    objects_picked = Signal(object, bool, object)
    annotation_picked = Signal(object, bool)
    focus_selected_requested = Signal()
    distance_measurement_changed = Signal()

    def __init__(self, drawing: SceneDrawing, config: "ViewportConfig") -> None:
        """Build the viewport, interaction overlays, and initial drawing.

        Parameters
        ----------
        drawing
            The prepared scene drawing.
        config
            The viewport startup settings.

        Examples
        --------
        Create the viewport after starting a Qt application.

        >>> viewport = Viewport(drawing, ViewportConfig(initial_view=View.TOP))  # doctest: +SKIP

        """
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._camera = Camera(config.initial_view, config.field_of_view)
        self._render_mode = config.initial_render_mode
        self._annotation_overlay = AnnotationOverlay(self._camera, self)
        self._orientation = OrientationOverlay(self._camera, self)
        self._selection_overlay = SelectionOverlay(self)
        self._distance_overlay = DistanceOverlay(self)
        self._mesh_color_scale = MeshColorScale(self)
        self._distance_prompt = QLabel(self)
        self._distance_prompt.setObjectName("distanceMeasurementPrompt")
        self._distance_prompt.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._distance_prompt.setAutoFillBackground(True)
        self._distance_prompt.setMargin(8)
        self._distance_prompt.move(12, 12)
        self._distance_prompt.hide()
        self._on_distance_complete: Callable[[WorldPoint, WorldPoint], None] | None = None
        self._on_anchors_complete: Callable[[ComponentAnchor, ComponentAnchor], None] | None = None
        self._distance_anchor: ComponentAnchor | None = None
        self._distance_start: WorldPoint | None = None
        self._distance_end: WorldPoint | None = None
        self._distance_position: QPointF | None = None
        self._distance_query: SnapQuery | None = None
        self._distance_future: Future[SnapQuery] | None = None
        self._distance_timer = QTimer(self)
        self._distance_timer.setSingleShot(True)
        self._distance_timer.timeout.connect(self._refresh_distance_preview)
        self._colors = ViewportColors(background=config.background)
        self._base_theme = LIGHT_THEME
        self._theme = self._colors.apply(self._base_theme)
        self._grid = GridSettings(config.show_grid, config.grid_spacing, config.grid_steps)
        self._guides = self._grid_vertices()
        self._selected: frozenset[UUID] = frozenset()
        self._upload_pending = True
        self._placement_updates: set[UUID] = set()
        self._last_position: QPointF | None = None
        self._selection_start: QPointF | None = None
        self.set_drawing(drawing)
        self.fit_scene()

    @property
    def render_mode(self) -> RenderMode:
        """Return the current viewport rendering mode.

        Returns
        -------
        RenderMode
            The mode used to display the current drawing.

        Examples
        --------
        >>> mode = viewport.render_mode  # doctest: +SKIP

        """
        return self._render_mode

    @property
    def view(self) -> View:
        """The current view preset used by the camera.

        Returns
        -------
        View
            The current view preset used by the camera.

        Examples
        --------
        >>> viewport.view  # doctest: +SKIP

        """
        return self._camera.view

    @property
    def field_of_view(self) -> float:
        """The perspective field of view in degrees.

        Returns
        -------
        float
            The perspective field of view in degrees.

        Examples
        --------
        >>> viewport.field_of_view  # doctest: +SKIP

        """
        return self._camera.field_of_view

    @property
    def camera_settings(self) -> "CameraSettings":
        """The current camera state, including mouse and keyboard navigation.

        Returns
        -------
        CameraSettings
            The current camera state, including mouse and keyboard navigation.

        Examples
        --------
        >>> viewport.camera_settings  # doctest: +SKIP

        """
        return self._camera.settings

    @property
    def grid_settings(self) -> GridSettings:
        """The current world grid settings.

        Returns
        -------
        GridSettings
            The current world grid settings.

        Examples
        --------
        >>> viewport.grid_settings  # doctest: +SKIP

        """
        return self._grid

    @property
    def colors(self) -> ViewportColors:
        """The current viewport color overrides.

        Returns
        -------
        ViewportColors
            The current viewport color overrides.

        Examples
        --------
        >>> viewport.colors  # doctest: +SKIP

        """
        return self._colors

    @property
    def base_theme(self) -> Theme:
        """The current theme before per-viewport color overrides.

        Returns
        -------
        Theme
            The current theme before per-viewport color overrides.

        Examples
        --------
        >>> viewport.base_theme  # doctest: +SKIP

        """
        return self._base_theme

    def set_drawing(self, drawing: SceneDrawing, *, changed_placements: frozenset[UUID] | None = None) -> None:
        """Queue new geometry or fixed-layout updates and keep any completed measurement.

        Parameters
        ----------
        drawing
            The prepared scene drawing.
        changed_placements
            Occurrences to update when the existing buffer layout is still valid. None requests a full upload.

        Examples
        --------
        >>> viewport.set_drawing(SceneRenderer().draw(scene))  # doctest: +SKIP

        """
        self._drawing = drawing
        if self._distance_end is None:
            self.cancel_distance_measurement()
        self._update_clip_bounds()
        if changed_placements is None:
            self._upload_pending = True
            self._placement_updates.clear()
        elif not self._upload_pending:
            self._placement_updates.update(changed_placements)
        self._camera_changed()

    def set_annotations(self, scene: "Scene") -> None:
        """Display the annotations of the working scene.

        Parameters
        ----------
        scene
            The scene supplying annotation entries and their anchor targets.

        Examples
        --------
        >>> viewport.set_annotations(scene)  # doctest: +SKIP

        """
        previous = self._annotation_overlay.positions
        self._annotation_overlay.set_scene(scene)
        if not np.array_equal(previous, self._annotation_overlay.positions):
            self._update_clip_bounds()
            self._camera_changed()

    def set_selected_annotations(self, guids: frozenset[UUID]) -> None:
        """Highlight the selected annotations in the viewport overlay.

        Parameters
        ----------
        guids
            Annotation entry GUIDs, including those in selected groups.

        Examples
        --------
        >>> viewport.set_selected_annotations(frozenset({label.guid}))  # doctest: +SKIP

        """
        self._annotation_overlay.set_selected(guids)

    @property
    def is_measuring_distance(self) -> bool:
        """Whether distance measurement is on, including when a result is displayed.

        Returns
        -------
        bool
            True from activation until the measurement is cleared.

        Examples
        --------
        >>> viewport.is_measuring_distance  # doctest: +SKIP

        """
        return not self._distance_prompt.isHidden()

    @property
    def is_inspecting_distance(self) -> bool:
        """Whether the transient measurement tool is active.

        Returns
        -------
        bool
            True while picking or displaying a temporary distance.

        Examples
        --------
        >>> viewport.measure_distance()  # doctest: +SKIP
        >>> viewport.is_inspecting_distance  # doctest: +SKIP
        True

        """
        return self.is_measuring_distance and self._on_distance_complete is None and self._on_anchors_complete is None

    @property
    def _is_picking_distance(self) -> bool:
        """Whether the viewport is currently accepting distance endpoints.

        Returns
        -------
        bool
            True while waiting for either click.

        Examples
        --------
        >>> viewport.measure_distance()  # doctest: +SKIP
        >>> viewport._is_picking_distance  # doctest: +SKIP
        True

        """
        return self.is_measuring_distance and self._distance_end is None

    def measure_distance(
        self,
        on_complete: "Callable[[WorldPoint, WorldPoint], None] | None" = None,
        *,
        on_anchors: "Callable[[ComponentAnchor, ComponentAnchor], None] | None" = None,
    ) -> None:
        """Start picking two distance points, or clear the current measurement.

        Parameters
        ----------
        on_complete
            Callback receiving the two snapped world points for a fixed dimension.
        on_anchors
            Callback receiving the two semantic anchors for an associative dimension.

        Examples
        --------
        Start measuring, click two visible snap points, and call again to clear.

        >>> viewport.measure_distance()  # doctest: +SKIP
        >>> viewport.measure_distance()  # doctest: +SKIP

        """
        was_inspecting = self.is_inspecting_distance
        if self.is_measuring_distance:
            self.cancel_distance_measurement()
            if was_inspecting and on_complete is None and on_anchors is None:
                return
        self._on_distance_complete = on_complete
        self._on_anchors_complete = on_anchors
        self._distance_prompt.setText(self._distance_instruction())
        self._distance_prompt.adjustSize()
        self._distance_prompt.raise_()
        self._distance_prompt.show()
        self.setMouseTracking(True)
        self.setFocus()
        if self._distance_index(self._camera.matrix(self.width(), self.height())) is None:
            self._distance_prompt.setText("Preparing snap points. Esc to cancel.")
            self._distance_prompt.adjustSize()
        self.distance_measurement_changed.emit()

    def _distance_instruction(self) -> str:
        """Prompt for the next endpoint using the active set of snap targets.

        Returns
        -------
        str
            The viewport instructions for the first or second click.

        Examples
        --------
        >>> viewport.measure_distance(on_anchors=save_dimension)  # doctest: +SKIP
        >>> viewport._distance_instruction()  # doctest: +SKIP
        'Pick the first anchor on a point, line, node, or vertex. Esc to cancel.'

        """
        endpoint = "first" if self._distance_start is None else "second"
        targets = "anchor on a point, line, node, or vertex" if self._on_anchors_complete is not None else "grid point, point, or vertex"
        return f"Pick the {endpoint} {targets}. Esc to cancel."

    def fit_scene(self) -> None:
        """Frame the current scene drawing.

        Examples
        --------
        >>> viewport.fit_scene()  # doctest: +SKIP

        """
        points = self._drawing.positions()
        self.fit(points if len(points) else self._annotation_overlay.positions)

    def fit(self, points: "NDArray[np.float32]") -> None:
        """Frame the supplied world-space points.

        Parameters
        ----------
        points
            An array with one XYZ row per point to frame.

        Examples
        --------
        >>> viewport.fit(drawing.positions())  # doctest: +SKIP

        """
        self._camera.fit(points)
        self._camera_changed()

    def set_view(self, view: View) -> None:
        """Change the camera orientation.

        Parameters
        ----------
        view
            The projection and orientation preset to show.

        Examples
        --------
        >>> viewport.set_view(View.FRONT)  # doctest: +SKIP

        """
        self._camera.set_view(view)
        self._orientation.update()
        self._camera_changed()

    def set_render_mode(self, mode: RenderMode) -> None:
        """Set the display mode and request a repaint.

        Parameters
        ----------
        mode
            Mode corresponding to the drawing supplied by the Viewer.

        Examples
        --------
        >>> viewport.set_render_mode(RenderMode.FLAT)  # doctest: +SKIP

        """
        self._render_mode = mode
        self._request_frame()

    def set_field_of_view(self, degrees: float) -> None:
        """Set the perspective field of view and repaint.

        Parameters
        ----------
        degrees
            The perspective field of view in degrees.

        Examples
        --------
        >>> viewport.set_field_of_view(50)  # doctest: +SKIP

        """
        self._camera.set_field_of_view(degrees)
        self._camera_changed()

    def set_camera_settings(self, settings: "CameraSettings") -> None:
        """Apply camera settings and repaint the scene and world axes.

        Parameters
        ----------
        settings
            The replacement settings.

        Examples
        --------
        >>> viewport.set_camera_settings(viewport.camera_settings.with_view(View.TOP))  # doctest: +SKIP

        """
        self._camera.set_settings(settings)
        self._orientation.update()
        self._camera_changed()

    def set_theme(self, theme: Theme) -> None:
        """Change the base theme while retaining explicit color overrides.

        Parameters
        ----------
        theme
            The resolved Viewer theme.

        Examples
        --------
        >>> viewport.set_theme(DARK_THEME)  # doctest: +SKIP

        """
        self._base_theme = theme
        self.set_colors(self._colors)

    def set_colors(self, colors: ViewportColors) -> None:
        """Apply color overrides to the viewport, guides, and overlays.

        Parameters
        ----------
        colors
            The viewport color overrides.

        Examples
        --------
        >>> viewport.set_colors(ViewportColors(background=(0.2, 0.2, 0.2)))  # doctest: +SKIP

        """
        self._colors = colors
        previous = self._theme
        self._theme = colors.apply(self._base_theme)
        self._orientation.set_theme(self._theme)
        self._annotation_overlay.set_theme(self._theme)
        self._mesh_color_scale.set_theme(self._theme)
        if (previous.grid, previous.x_axis, previous.y_axis) != (
            self._theme.grid,
            self._theme.x_axis,
            self._theme.y_axis,
        ):
            self._guides = self._grid_vertices()
            self._upload_pending = True
        self._camera_changed()

    def capture_image(self) -> "QImage":
        """Capture the viewport and its visible Qt overlays at device resolution.

        Returns
        -------
        QImage
            The composited viewport image.

        Examples
        --------
        After showing the Viewer window, capture the current viewport.

        >>> image = viewport.capture_image()  # doctest: +SKIP

        """
        return self.grab().toImage()

    def set_mesh_color_scale(self, name: str, applied: "MeshColorMap | None") -> None:
        """Show or hide a color scale above the rendered viewport.

        Parameters
        ----------
        name
            The mapped mesh occurrence name.
        applied
            The applied map or None to hide the scale.

        Examples
        --------
        >>> viewport.set_mesh_color_scale(occurrence.name, applied)  # doctest: +SKIP

        """
        self._mesh_color_scale.set_scale(name, applied)

    def set_selected(self, guids: tuple[UUID, ...]) -> None:
        """Highlight the selected scene objects.

        Parameters
        ----------
        guids
            The drawable occurrence GUIDs to highlight.

        Examples
        --------
        >>> viewport.set_selected((occurrence.guid,))  # doctest: +SKIP

        """
        selected = frozenset(guids)
        if selected != self._selected:
            self._selected = selected
            self._request_frame()

    def toggle_grid(self) -> None:
        """Show or hide the world grid and axes.

        Examples
        --------
        >>> viewport.toggle_grid()  # doctest: +SKIP

        """
        self.set_grid_settings(replace(self._grid, visible=not self._grid.visible))

    def set_grid_settings(self, settings: GridSettings) -> None:
        """Update guides and their depth bounds without moving the camera.

        Parameters
        ----------
        settings
            The replacement settings.

        Examples
        --------
        >>> viewport.set_grid_settings(GridSettings(spacing=0.25, steps=12))  # doctest: +SKIP

        """
        if settings != self._grid:
            self._grid = settings
            self._guides = self._grid_vertices()
            self._update_clip_bounds()
            self._upload_pending = True
            self._camera_changed()

    def resizeEvent(self, event: "QResizeEvent") -> None:
        """Align the viewport overlays after a resize.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Qt updates the overlay anchor.

        >>> viewport.resize(800, 600)  # doctest: +SKIP

        """
        super().resizeEvent(event)
        self._orientation.move(12, max(0, self.height() - self._orientation.height() - 12))
        self._annotation_overlay.setGeometry(self.rect())
        self._selection_overlay.setGeometry(self.rect())
        self._distance_overlay.setGeometry(self.rect())
        self._mesh_color_scale.reposition()
        self._camera_changed()

    def leaveEvent(self, event: "QEvent") -> None:
        """Hide the cursor's snap preview when it leaves the viewport.

        Parameters
        ----------
        event
            The leave event supplied by Qt.

        Examples
        --------
        Move the cursor out of the viewport while measuring.

        >>> QTest.mouseMove(viewer.window, outside_viewport)  # doctest: +SKIP

        """
        self._distance_position = None
        if self._distance_end is None:
            self._distance_overlay.hide()
        super().leaveEvent(event)

    def mousePressEvent(self, event: "QMouseEvent") -> None:
        """Start a selection or camera gesture according to the pressed button.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Press on an exposed viewport using Qt Test.

        >>> QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)  # doctest: +SKIP

        """
        if self._last_position is not None or self._selection_start is not None:
            event.accept()
        elif event.button() == Qt.MouseButton.LeftButton:
            self._selection_start = event.position()
            event.accept()
        elif event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self._last_position = event.position()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: "QMouseEvent") -> None:
        """Navigate, track a measurement, or update an active selection rectangle.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Move the pointer after pressing a mouse button on the viewport.

        >>> QTest.mouseMove(viewport, end)  # doctest: +SKIP

        """
        if self._selection_start is not None:
            position = event.position()
            if self._is_picking_distance:
                self._preview_distance_at(position)
            elif self._is_selection_drag(self._selection_start, position):
                bounds = QRectF(self._selection_start, position).normalized()
                self._selection_overlay.show_rectangle(bounds, self._theme.accent)
            event.accept()
            return
        if self._last_position is None:
            if self._is_picking_distance:
                self._preview_distance_at(event.position())
                event.accept()
                return
            super().mouseMoveEvent(event)
            return
        delta = event.position() - self._last_position
        self._last_position = event.position()
        if event.buttons() & Qt.MouseButton.MiddleButton or event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._camera.pan(delta.x(), delta.y(), self.width(), self.height())
        else:
            self._camera.orbit(delta.x(), delta.y())
            self._orientation.update()
        if self._is_picking_distance:
            self._distance_position = event.position()
        self._camera_changed()
        event.accept()

    def mouseReleaseEvent(self, event: "QMouseEvent") -> None:
        """Finish navigation or dispatch the completed left-button gesture.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Release the left button to finish a pick or selection window.

        >>> QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=end)  # doctest: +SKIP

        """
        if self._last_position is not None and event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self._last_position = None
            if self._is_picking_distance:
                self._preview_distance_at(event.position())
            event.accept()
        elif self._selection_start is not None and event.button() == Qt.MouseButton.LeftButton:
            start = self._selection_start
            position = event.position()
            dragged = self._is_selection_drag(start, position)
            self._selection_start = None
            self._selection_overlay.hide()
            width, height = self.width(), self.height()
            matrix = self._camera.matrix(width, height)
            extend = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            if self._is_picking_distance:
                if not dragged:
                    self._measure_distance_at(matrix, position)
            elif dragged:
                guids = self._drawing.pick_window(matrix, start.toTuple(), position.toTuple(), width, height)
                annotations = self._annotation_overlay.pick_window(start, position)
                self.objects_picked.emit(guids, extend, annotations)
            else:
                annotation = self._annotation_overlay.pick(position)
                if annotation is None:
                    guid = self._drawing.pick(matrix, position.x(), position.y(), width, height)
                    self.object_picked.emit(guid, extend)
                else:
                    self.annotation_picked.emit(annotation, extend)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event: "QWheelEvent") -> None:
        """Zoom in response to wheel or trackpad scroll input.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Send a wheel event to an exposed viewport.

        >>> QApplication.sendEvent(viewport, wheel_event)  # doctest: +SKIP

        """
        pixels = event.pixelDelta().y()
        steps = pixels / 40 if pixels else event.angleDelta().y() / 120
        self._camera.zoom(steps)
        self._camera_changed()
        event.accept()

    def keyPressEvent(self, event: "QKeyEvent") -> None:
        """Apply a viewport shortcut or cancel the active left-button interaction.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Focus the current selection through the viewport shortcut.

        >>> QTest.keyClick(viewport, Qt.Key.Key_F)  # doctest: +SKIP

        """
        key = event.key()
        if key == Qt.Key.Key_Escape and (self._selection_start is not None or self.is_measuring_distance):
            self._selection_start = None
            self._selection_overlay.hide()
            self.cancel_distance_measurement()
        elif key in _KEY_VIEWS:
            self.set_view(_KEY_VIEWS[key])
        elif key == ord(FIT_SCENE_SHORTCUT):
            self.fit_scene()
        elif key == ord(FOCUS_SELECTED_SHORTCUT) and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.focus_selected_requested.emit()
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def _measure_distance_at(self, matrix: "NDArray[np.float32]", position: QPointF) -> None:
        """Accept a snapped endpoint and complete the measurement or dimension.

        Parameters
        ----------
        matrix
            The current world-to-clip transformation.
        position
            The viewport click in logical pixels.

        Examples
        --------
        Activate Measure Distance and click near a visible point.

        >>> QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=point)  # doctest: +SKIP

        """
        point, anchor = self._distance_target(matrix, position)
        if point is None and self._distance_future is not None:
            self._distance_prompt.setText("Preparing snap points. Esc to cancel.")
        elif point is None:
            self._distance_prompt.setText(f"No snap point nearby. {self._distance_instruction()}")
        elif self._distance_start is None:
            self._distance_start = point
            self._distance_anchor = anchor
            coordinates = ", ".join(f"{coordinate:.8g}" for coordinate in point)
            second = "anchor" if anchor is not None else "point"
            self._distance_prompt.setText(f"Picked ({coordinates}). Pick the second {second}. Esc to cancel.")
        else:
            if self._on_anchors_complete is not None and self._distance_anchor is not None and anchor is not None:
                first_anchor, on_anchors = self._distance_anchor, self._on_anchors_complete
                self.cancel_distance_measurement()
                on_anchors(first_anchor, anchor)
                return
            if self._on_distance_complete is not None:
                start, on_complete = self._distance_start, self._on_distance_complete
                self.cancel_distance_measurement()
                on_complete(start, point)
                return
            self._distance_end = point
            self._stop_distance_hover()
            self._distance_prompt.setText("Esc to clear measurement")
            self._distance_prompt.adjustSize()
            self._show_distance_result(matrix)
            return
        self._distance_prompt.adjustSize()
        self._show_distance_preview(matrix, position, point)

    def _preview_distance_at(self, position: QPointF) -> None:
        """Update the distance overlay for the cursor in the current view.

        Parameters
        ----------
        position
            The cursor in logical viewport pixels.

        Examples
        --------
        Move near a point with the distance tool active.

        >>> QTest.mouseMove(viewport, point_pixel)  # doctest: +SKIP

        """
        matrix = self._camera.matrix(self.width(), self.height())
        point, _ = self._distance_target(matrix, position)
        self._show_distance_preview(matrix, position, point)

    def _distance_target(self, matrix: "NDArray[np.float32]", position: QPointF) -> "tuple[WorldPoint | None, ComponentAnchor | None]":
        """Resolve a hover or click against the current view's snap index.

        Parameters
        ----------
        matrix
            The camera projection for this input event.
        position
            The cursor in logical viewport pixels.

        Returns
        -------
        tuple[WorldPoint | None, ComponentAnchor | None]
            The visible world point and its semantic anchor when picking an associative dimension.

        Examples
        --------
        >>> viewport._distance_target(matrix, position)  # doctest: +SKIP

        """
        query = self._distance_index(matrix)
        if query is None:
            return None, None
        if self._on_anchors_complete is not None:
            return query.anchor_at(position.toTuple()) or (None, None)
        return query.point_at(position.toTuple(), self._grid), None

    def _distance_index(self, matrix: "NDArray[np.float32]") -> "SnapQuery | None":
        """Reuse the current projection or index eligible geometry in the background.

        Parameters
        ----------
        matrix
            The camera's current world-to-clip transform.

        Returns
        -------
        SnapQuery | None
            The current index, or None while the background job is pending.

        Examples
        --------
        >>> viewport.measure_distance()  # doctest: +SKIP

        """
        size = self.width(), self.height()
        query = self._distance_query
        if query is not None and query.viewport == size and np.array_equal(query.matrix, matrix):
            return query
        if self._distance_future is not None:
            return None
        self._distance_query = None
        drawing = self._drawing
        if self._on_anchors_complete is not None:
            rows = len(drawing.vertices) + sum(len(batch.positions) for batch in drawing.anchors) + 2 * len(drawing.anchor_lines)
            options = {"associative": True}
        else:
            marker_rows = sum(len(batch.rows) for batch in drawing.components if batch.primitive is Primitive.POINTS and batch.snap_enabled)
            rows = len(drawing.vertices) + sum(len(points) for points in drawing.snap_points) + marker_rows
            options = {}
        if rows >= _BACKGROUND_SNAP_ROWS:
            self._distance_future = _SNAP_WORKER.submit(drawing.snap_query, matrix, size, **options)
            self._distance_timer.start(16)
            return None
        self._distance_query = drawing.snap_query(matrix, size, **options)
        return self._distance_query

    def _refresh_distance_preview(self) -> None:
        """Accept a completed index and resume hover for the latest camera view.

        Examples
        --------
        Hold the cursor in place while a dense scene prepares its snap targets.

        >>> QTest.qWait(200)  # doctest: +SKIP

        """
        future = self._distance_future
        if future is not None:
            if not future.done():
                self._distance_timer.start(16)
                return
            self._distance_future = None
            self._distance_query = future.result()
            if self._distance_prompt.text().startswith("Preparing snap points"):
                self._distance_prompt.setText(self._distance_instruction())
                self._distance_prompt.adjustSize()
        if self._distance_position is not None and self._last_position is None:
            self._preview_distance_at(self._distance_position)

    def _show_distance_preview(self, matrix: "NDArray[np.float32]", position: QPointF, target: "WorldPoint | None") -> None:
        """Draw snap feedback and preview the distance between two associative anchors.

        Parameters
        ----------
        matrix
            The camera projection for both preview endpoints.
        position
            The cursor in logical viewport pixels.
        target
            The current world-space snap candidate, if any.

        Examples
        --------
        >>> viewport._show_distance_preview(matrix, position, (0.0, 0.0, 0.0))  # doctest: +SKIP

        """
        if not QRectF(self.rect()).contains(position):
            self._distance_position = None
            self._distance_overlay.hide()
            return
        self._distance_position = position
        viewport = self.width(), self.height()
        start = project_snap_point(self._distance_start, matrix, viewport) if self._distance_start is not None else None
        end = project_snap_point(target, matrix, viewport) if target is not None else None
        label = ""
        if self._on_anchors_complete is not None and self._distance_start is not None and target is not None:
            label = f"{dist(self._distance_start, target):.8g} scene units"
        self._distance_overlay.show_measurement(
            QPointF(*start) if start is not None else None, QPointF(*end) if end is not None else position, end is not None, self._theme, label=label
        )

    def _show_distance_result(self, matrix: "NDArray[np.float32]") -> None:
        """Project the saved endpoints and label the completed measurement.

        Parameters
        ----------
        matrix
            The current world-to-clip transformation.

        Examples
        --------
        Complete a measurement and change views to reproject its endpoints.

        >>> viewport.set_view(View.PERSPECTIVE)  # doctest: +SKIP

        """
        if self._distance_start is None or self._distance_end is None:
            return
        size = self.width(), self.height()
        start = project_snap_point(self._distance_start, matrix, size)
        end = project_snap_point(self._distance_end, matrix, size)
        if start is None or end is None:
            self._distance_overlay.hide()
            return
        distance = dist(self._distance_start, self._distance_end)
        self._distance_overlay.show_measurement(QPointF(*start), QPointF(*end), True, self._theme, label=f"{distance:.8g} scene units")

    def _request_frame(self) -> None:
        """Schedule a repaint after the drawing, camera, or appearance changes.

        Examples
        --------
        >>> viewport.set_selected((occurrence.guid,))  # doctest: +SKIP

        """
        self.update()

    def _camera_changed(self) -> None:
        """Reproject annotations and measurement feedback for the current camera.

        Examples
        --------
        >>> viewport.set_view(View.PERSPECTIVE)  # doctest: +SKIP

        """
        if self._distance_end is not None:
            self._show_distance_result(self._camera.matrix(self.width(), self.height()))
        elif self._distance_position is not None:
            matrix = self._camera.matrix(self.width(), self.height())
            self._show_distance_preview(matrix, self._distance_position, None)
            if self._last_position is None:
                self._distance_timer.start(45)
        self._annotation_overlay.update()
        self._request_frame()

    def cancel_distance_measurement(self) -> None:
        """Turn off distance measurement and clear its endpoints and overlay.

        Examples
        --------
        Start measuring, then clear the preview or completed result.

        >>> viewport.cancel_distance_measurement()  # doctest: +SKIP

        """
        if not self.is_measuring_distance:
            return
        self._on_distance_complete = None
        self._on_anchors_complete = None
        self._distance_anchor = None
        self._distance_start = None
        self._distance_end = None
        self._selection_start = None
        self._selection_overlay.hide()
        self._stop_distance_hover()
        self._distance_overlay.hide()
        self._distance_prompt.hide()
        self.distance_measurement_changed.emit()

    def _stop_distance_hover(self) -> None:
        """Stop pointer tracking and discard snap queries when picking ends.

        Examples
        --------
        The second endpoint click stops hover tracking and keeps the result.

        >>> QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=second_point)  # doctest: +SKIP
        >>> viewport.hasMouseTracking()  # doctest: +SKIP
        False

        """
        self._distance_position = None
        self._distance_query = None
        self._distance_timer.stop()
        if self._distance_future is not None:
            self._distance_future.cancel()
            self._distance_future = None
        self.setMouseTracking(False)

    def _is_selection_drag(self, start: QPointF, end: QPointF) -> bool:
        """Check whether a left gesture has started drawing a selection window.

        Parameters
        ----------
        start
            The initial cursor position.
        end
            The current cursor position.

        Returns
        -------
        bool
            Whether the gesture is a window drag.

        Examples
        --------
        >>> viewport._is_selection_drag(QPointF(0, 0), QPointF(100, 100))  # doctest: +SKIP

        """
        return not self._selection_overlay.isHidden() or (end - start).manhattanLength() >= QApplication.startDragDistance()

    def _grid_vertices(self) -> "NDArray[np.float32] | None":
        """Prepare guide vertices for the current grid and theme.

        Returns
        -------
        NDArray[np.float32] | None
            The guide vertices, or None if the grid is hidden.

        Examples
        --------
        >>> guides = viewport._grid_vertices()  # doctest: +SKIP

        """
        return grid_vertices(self._grid.spacing, self._grid.steps, self._theme) if self._grid.visible else None

    def _update_clip_bounds(self) -> None:
        """Recompute clipping bounds from visible geometry, annotations, and guides.

        Examples
        --------
        >>> viewport._update_clip_bounds()  # doctest: +SKIP

        """
        positions = self._drawing.positions()
        annotations = self._annotation_overlay.positions
        if self._guides is None:
            self._camera.set_clip_bounds(positions, annotations)
        else:
            self._camera.set_clip_bounds(positions, annotations, self._guides[:, :3])


class Viewport(_ViewportInteraction, QOpenGLWidget):
    """Draw the scene using OpenGL in a Qt viewport.

    The method examples use the `viewport` and `drawing` created below. Show
    the viewport before trying the Qt event examples.

    Parameters
    ----------
    drawing
        The prepared scene drawing.
    config
        The configuration supplied at construction.

    Examples
    --------
    >>> from PySide6.QtWidgets import QApplication
    >>> import numpy as np
    >>> from compas_desktop import ViewportConfig
    >>> app = QApplication.instance()
    >>> if app is None:
    ...     QSurfaceFormat.setDefaultFormat(surface_format())
    ...     app = QApplication([])
    >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
    >>> viewport = Viewport(drawing, ViewportConfig())
    >>> viewport.set_view(View.TOP)

    """

    def __init__(self, drawing: SceneDrawing, config: "ViewportConfig") -> None:
        """Set up the OpenGL viewport and request its surface format.

        Parameters
        ----------
        drawing
            The prepared scene drawing.
        config
            The viewport startup settings.

        Examples
        --------
        >>> viewport = Viewport(drawing, ViewportConfig(samples=4))  # doctest: +SKIP

        """
        super().__init__(drawing, config)
        self.setFormat(surface_format(config.samples))
        self._renderer: OpenGLRenderer | None = None

    def initializeGL(self) -> None:
        """Create GPU resources for the current Qt OpenGL context.

        Examples
        --------
        Qt initializes OpenGL once a surface is available.

        >>> viewport.show()  # doctest: +SKIP

        """
        self.context().aboutToBeDestroyed.connect(self.release_renderer)

    def paintGL(self) -> None:
        """Upload pending geometry and its marker topology, then draw the frame.

        Examples
        --------
        Qt schedules the OpenGL repaint.

        >>> viewport.update()  # doctest: +SKIP

        """
        size = self.width(), self.height()
        matrix = self._camera.matrix(*size)
        opacity = 0.5 if self._render_mode is RenderMode.GHOSTED else 1.0
        arrowheads = self._drawing.arrowheads(matrix, size)
        if self._renderer is None:
            self._renderer = OpenGLRenderer()
            self._upload_pending = True
        renderer = self._renderer
        if self._upload_pending:
            renderer.upload(
                self._drawing.vertices,
                self._guides,
                self._drawing.components,
                ranges=self._drawing.ranges,
                normals=self._drawing.normals,
                face_vertex_keys=self._drawing.face_vertex_keys,
                splats=self._drawing.splats,
            )
            self._upload_pending = False
            self._placement_updates.clear()
        elif self._placement_updates:
            renderer.update_placements(self._drawing, self._placement_updates)
            self._placement_updates.clear()
        ratio = self.devicePixelRatioF()
        width, height = size
        spans = tuple(span for guid, span in self._drawing.ranges.items() if guid in self._selected)
        renderer.draw(
            matrix,
            round(width * ratio),
            round(height * ratio),
            self._theme.background,
            highlight=(spans, self._theme.selection) if self._selected else None,
            selected=self._selected,
            pixel_ratio=ratio,
            lit=self._render_mode is RenderMode.LIT,
            opacity=opacity,
            arrowheads=arrowheads,
        )

    def release_renderer(self) -> None:
        """Dispose of GPU resources before the Qt surface goes away.

        Examples
        --------
        >>> viewport.release_renderer()  # doctest: +SKIP

        """
        if self._renderer is not None:
            self.makeCurrent()
            try:
                self._renderer.close()
            finally:
                self._renderer = None
                self.doneCurrent()
