"""Embed the optional PyGfx renderer in Desktop's Qt viewport."""

from dataclasses import replace
from importlib import import_module
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from ..config import RenderMode
from ..rendering.scene_drawing import Primitive
from .viewport import _ViewportInteraction

if TYPE_CHECKING:
    from uuid import UUID

    from numpy.typing import NDArray
    from pygfx import Geometry  # pyright: ignore[reportMissingImports]
    from PySide6.QtGui import QImage
    from PySide6.QtGui import QPaintEvent
    from PySide6.QtGui import QShowEvent

    from ..config import ViewportConfig
    from ..rendering.scene_drawing import SceneDrawing
    from ..rendering.scene_drawing import VertexRows
    from ..theme import RGB


class PyGfxViewport(_ViewportInteraction, QWidget):
    """Render Desktop's face, line, and marker batches with PyGfx.

    Parameters
    ----------
    drawing
        The prepared scene drawing.
    config
        The viewport startup settings.

    Examples
    --------
    Create the trial viewport through `Viewer` in a running Qt application.

    >>> config = ViewerConfig(viewport=ViewportConfig(backend="pygfx"))  # doctest: +SKIP
    >>> viewer = Viewer(document, config=config)  # doctest: +SKIP

    """

    def __init__(self, drawing: "SceneDrawing", config: "ViewportConfig") -> None:
        """Create the shared controls and embed an on-demand render canvas.

        Parameters
        ----------
        drawing
            The prepared scene drawing.
        config
            The viewport startup settings.

        Examples
        --------
        >>> viewport = PyGfxViewport(drawing, ViewportConfig(backend="pygfx"))  # doctest: +SKIP

        """
        try:
            self._gfx = import_module("pygfx")
            rendercanvas = import_module("rendercanvas.qt")
        except ModuleNotFoundError as error:
            raise ImportError("The PyGfx viewport requires the pygfx extra. Run `uv sync --extra pygfx` or install `compas-desktop[pygfx]`.") from error

        self._canvas = None
        super().__init__(drawing, config)
        viewport = self

        class ViewportCanvas(rendercanvas.QRenderWidget):
            """Keep the previous bitmap aligned while a resized frame is pending.

            Examples
            --------
            Resize the PyGfx Viewer while the canvas is visible.

            >>> viewer.window.resize(1000, 700)  # doctest: +SKIP

            """

            def paintEvent(self, event: "QPaintEvent") -> None:
                """Paint an in-flight resize without stretching the last frame.

                Parameters
                ----------
                event
                    The event supplied by Qt.

                Examples
                --------
                Capture the canvas while Qt paints after a resize.

                >>> bitmap = viewport._canvas.grab()  # doctest: +SKIP

                """
                last_frame = getattr(self, "_last_image", None)
                if last_frame is None:
                    super().paintEvent(event)
                    return

                image = last_frame[0]
                if (image.width(), image.height()) == self.get_physical_size():
                    super().paintEvent(event)
                    return

                # The camera keeps its field of view along the shorter viewport axis.
                width, height = self.width(), self.height()
                scale = min(width, height) / min(image.width(), image.height())
                projected_width, projected_height = image.width() * scale, image.height() * scale
                target = QRectF((width - projected_width) / 2, (height - projected_height) / 2, projected_width, projected_height)
                with QPainter(self) as painter:
                    painter.fillRect(self.rect(), QColor.fromRgbF(*viewport._theme.background))
                    painter.drawImage(target, image)

        self._canvas = ViewportCanvas(parent=self, present_method="bitmap")
        self._canvas.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._canvas.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._canvas.lower()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._canvas)

        class ProjectionCamera(self._gfx.Camera):
            """Read projection coefficients prepared by Desktop's camera.

            Examples
            --------
            >>> camera = ProjectionCamera()  # doctest: +SKIP

            """

            projection = np.eye(4)

            def _update_projection_matrix(self) -> "NDArray[np.float64]":
                """Supply the current WebGPU projection to PyGfx.

                Returns
                -------
                NDArray[np.float64]
                    The camera-to-clip matrix with zero-to-one depth.

                Examples
                --------
                >>> camera.projection_matrix  # doctest: +SKIP

                """
                return self.projection

        self._renderer = self._gfx.WgpuRenderer(self._canvas, enable_events=False)
        self._gpu_camera = ProjectionCamera()
        self._gpu_scene = self._gfx.Scene()
        self._batches = []
        self._appearance: tuple[RenderMode, frozenset[UUID], RGB, RGB] | None = None
        self._canvas.request_draw(self._draw_frame)

    def set_drawing(self, drawing: "SceneDrawing", *, changed_placements: "frozenset[UUID] | None" = None) -> None:
        """Keep the shared interaction drawing aligned with the supported batches.

        Parameters
        ----------
        drawing
            The prepared scene drawing.
        changed_placements
            The occurrences whose placement changed when the drawing layout is stable.

        Examples
        --------
        >>> viewport.set_drawing(drawing)  # doctest: +SKIP

        """
        components = tuple(replace(batch, arrowhead=False) if batch.arrowhead else batch for batch in drawing.components)
        super().set_drawing(replace(drawing, components=components, splats=()), changed_placements=changed_placements)

    def capture_image(self) -> "QImage":
        """Render the pending PyGfx frame before capturing the viewport and overlays.

        Returns
        -------
        QImage
            The composited viewport image.

        Examples
        --------
        After showing the PyGfx Viewer, capture the current view.

        >>> image = viewport.capture_image()  # doctest: +SKIP

        """
        if self._canvas is not None:
            self._canvas.force_draw()
        return super().capture_image()

    def _request_frame(self) -> None:
        """Schedule an on-demand GPU frame through rendercanvas.

        Examples
        --------
        >>> viewport.fit_scene()  # doctest: +SKIP

        """
        if self._canvas is not None:
            self._canvas.request_draw()

    def showEvent(self, event: "QShowEvent") -> None:
        """Request a fresh frame after opening or reopening the viewer.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        >>> viewer.show()  # doctest: +SKIP

        """
        super().showEvent(event)
        self._request_frame()

    def release_renderer(self) -> None:
        """Release scene and renderer references when the window closes.

        Examples
        --------
        >>> viewer.window.close()  # doctest: +SKIP

        """
        self._gpu_scene.clear()
        self._batches.clear()
        if self._renderer is not None and self._canvas is not None:
            self._canvas.get_wgpu_context().unconfigure()
            self._renderer = None
        self._upload_pending = True

    def _draw_frame(self) -> None:
        """Update GPU scene data and render it using Desktop's camera.

        Examples
        --------
        >>> viewport._canvas.force_draw()  # doctest: +SKIP

        """
        canvas = self._canvas
        if canvas is None or not self.isVisible():
            return
        if self._renderer is None:
            self._renderer = self._gfx.WgpuRenderer(canvas, enable_events=False)
        appearance = self._render_mode, self._selected, self._theme.selection, self._theme.background
        if self._upload_pending or self._placement_updates or (self._appearance is not None and self._appearance[0] != self._render_mode):
            self._upload()
            self._appearance = None
        if self._appearance != appearance:
            for guid, material in self._batches:
                selected = guid in self._selected
                material.color_mode = "uniform" if selected else "vertex"
                if selected:
                    material.color = self._theme.selection
            self._background.material.set_colors(self._theme.background)
            self._appearance = appearance
        view, projection = self._camera.matrices(canvas.width(), canvas.height())
        # Map OpenGL's clip depth to WebGPU's zero-to-one depth range.
        projection[2] = (projection[2] + projection[3]) * 0.5
        self._gpu_camera.world.matrix = np.linalg.inv(view)
        self._gpu_camera.projection = projection
        self._renderer.render(self._gpu_scene, self._gpu_camera)

    def _upload(self) -> None:
        """Build PyGfx geometry and materials from Desktop's prepared drawing.

        Examples
        --------
        >>> viewport._upload()  # doctest: +SKIP

        """
        gfx = self._gfx
        self._gpu_scene.clear()
        self._batches.clear()
        self._background = gfx.Background(None, gfx.BackgroundMaterial(self._theme.background))
        light = gfx.DirectionalLight(intensity=1.5)
        light.local.position = (1, -2, 3)
        self._gpu_scene.add(self._background, gfx.AmbientLight(intensity=0.65), light)
        if self._guides is not None:
            material = gfx.LineSegmentMaterial(thickness=1, color_mode="vertex", depth_compare="<=")
            self._gpu_scene.add(gfx.Line(self._geometry(self._guides), material))
        drawing = self._drawing
        opacity = 0.5 if self._render_mode is RenderMode.GHOSTED else 1.0
        for guid, span in drawing.ranges.items():
            rows = drawing.vertices[span.start : span.stop]
            normals = drawing.normals[span.start : span.stop] if drawing.normals is not None else None
            flat = normals is None or not np.any(normals)
            material = (
                gfx.MeshPhongMaterial(color_mode="vertex", specular="black", flat_shading=flat)
                if self._render_mode is RenderMode.LIT
                else gfx.MeshBasicMaterial(color_mode="vertex", opacity=opacity)
            )
            mesh = gfx.Mesh(self._geometry(rows, triangles=True, normals=None if flat else normals), material)
            self._gpu_scene.add(mesh)
            self._batches.append((guid, material))
        for batch in drawing.components:
            if not len(batch.rows):
                continue
            geometry = self._geometry(batch.rows, triangles=batch.primitive is Primitive.TRIANGLES)
            if batch.primitive is Primitive.POINTS:
                material = gfx.PointsMarkerMaterial(size=batch.size, marker="circle" if batch.round_points else "square", edge_width=0, opacity=opacity, depth_compare="<=")
                drawable = gfx.Points(geometry, material)
            elif batch.primitive is Primitive.LINES:
                material = gfx.LineSegmentMaterial(thickness=batch.size, opacity=opacity, depth_compare="<=")
                drawable = gfx.Line(geometry, material)
            else:
                material = gfx.MeshBasicMaterial(opacity=opacity, depth_compare="<=")
                drawable = gfx.Mesh(geometry, material)
            self._gpu_scene.add(drawable)
            self._batches.append((batch.guid, material))
        self._upload_pending = False
        self._placement_updates.clear()

    def _geometry(self, rows: "VertexRows", *, triangles: bool = False, normals: "VertexRows | None" = None) -> "Geometry":
        """Convert Desktop's packed rows to separate PyGfx vertex buffers.

        Parameters
        ----------
        rows
            Packed float32 XYZ and RGB rows.
        triangles
            Whether sequential groups of three rows form face triangles.
        normals
            Optional vertex normals for shaded faces.

        Returns
        -------
        pygfx.Geometry
            The vertex buffers and optional triangle indices for PyGfx.

        Examples
        --------
        >>> geometry = viewport._geometry(drawing.vertices, triangles=True)  # doctest: +SKIP

        """
        positions = np.ascontiguousarray(rows[:, :3])
        colors = np.ascontiguousarray(rows[:, 3:6])
        attributes: dict[str, NDArray[np.float32] | NDArray[np.uint32]] = {}
        if triangles:
            # PyGfx expects linear vertex colors for meshes and sRGB for lines and points.
            colors = np.where(colors <= 0.04045, colors / 12.92, ((colors + 0.055) / 1.055) ** 2.4)
            attributes["indices"] = np.arange(len(rows), dtype=np.uint32).reshape(-1, 3)
        if normals is not None:
            attributes["normals"] = np.ascontiguousarray(normals)
        return self._gfx.Geometry(positions=positions, colors=colors, **attributes)
