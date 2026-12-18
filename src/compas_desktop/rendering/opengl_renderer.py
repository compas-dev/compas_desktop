"""Draw scene geometry and viewport guides in the current OpenGL context."""

from collections.abc import Mapping
from ctypes import c_void_p
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from numpy.typing import NDArray
from OpenGL import GL
from OpenGL.GL.shaders import compileProgram
from OpenGL.GL.shaders import compileShader

from ..assets import shader_source
from ..theme import LIGHT_THEME
from ..theme import RGB
from .arrowheads import ARROW_END_ON_LIMIT
from .arrowheads import ProjectedArrowhead
from .arrowheads import arrowhead_size
from .gaussian_pass import GaussianPass
from .mesh_marker_overlay import MeshMarkerOverlay
from .scene_drawing import ComponentDrawing
from .scene_drawing import FaceVertexKeys
from .scene_drawing import Primitive

if TYPE_CHECKING:
    from .edge_surfaces import EdgeSurfaces
    from .gaussian_drawing import GaussianDrawing
    from .scene_drawing import SceneDrawing

_EDGE_SURFACE_TEXTURE_UNIT = 2


class OpenGLRenderer:
    """Own the shader program and buffer of one viewport.

    Create, upload, draw, and close while the owning OpenGL context is current.

    Examples
    --------
    >>> renderer = OpenGLRenderer()  # doctest: +SKIP
    >>> renderer.upload(np.empty((0, 6), dtype=np.float32))  # doctest: +SKIP
    >>> renderer.draw(np.eye(4, dtype=np.float32), 800, 600, (0.1, 0.2, 0.3))  # doctest: +SKIP
    >>> renderer.close()  # doctest: +SKIP

    """

    def __init__(self) -> None:
        """Allocate shaders and buffers and record the OpenGL rasterization precision.

        Examples
        --------
        With the viewport’s OpenGL context current, create its renderer.

        >>> renderer = OpenGLRenderer()  # doctest: +SKIP

        """
        self._program = compileProgram(
            compileShader(shader_source("mesh.vert"), GL.GL_VERTEX_SHADER),
            compileShader(shader_source("mesh.frag"), GL.GL_FRAGMENT_SHADER),
            validate=False,  # Draw-state validation requires a bound vertex array.
        )
        self._transform = GL.glGetUniformLocation(self._program, "transform")
        self._unlit = GL.glGetUniformLocation(self._program, "unlit")
        self._point_size = GL.glGetUniformLocation(self._program, "point_size")
        self._round_points = GL.glGetUniformLocation(self._program, "round_points")
        self._selected_uniform = GL.glGetUniformLocation(self._program, "selected")
        self._selection_color = GL.glGetUniformLocation(self._program, "selection_color")
        self._opacity = GL.glGetUniformLocation(self._program, "opacity")
        self._edge_program = compileProgram(
            compileShader(shader_source("mesh.vert"), GL.GL_VERTEX_SHADER),
            compileShader(shader_source("mesh_edge.geom"), GL.GL_GEOMETRY_SHADER),
            compileShader(shader_source("mesh_edge.frag"), GL.GL_FRAGMENT_SHADER),
            validate=False,
        )
        self._edge_transform = GL.glGetUniformLocation(self._edge_program, "transform")
        self._edge_width = GL.glGetUniformLocation(self._edge_program, "line_width")
        self._edge_round_caps = GL.glGetUniformLocation(self._edge_program, "round_caps")
        self._edge_arrow_trim = GL.glGetUniformLocation(self._edge_program, "arrow_trim")
        self._edge_viewport = GL.glGetUniformLocation(self._edge_program, "viewport_size")
        self._edge_raster_subpixel = GL.glGetUniformLocation(self._edge_program, "raster_subpixel")
        self._raster_subpixel = 2.0 ** -int(GL.glGetIntegerv(GL.GL_SUBPIXEL_BITS))
        self._edge_selected = GL.glGetUniformLocation(self._edge_program, "selected")
        self._edge_selection_color = GL.glGetUniformLocation(self._edge_program, "selection_color")
        self._edge_opacity = GL.glGetUniformLocation(self._edge_program, "opacity")
        self._edge_surface_points = GL.glGetUniformLocation(self._edge_program, "edge_surface_points")
        self._array = int(GL.glGenVertexArrays(1))
        self._buffer = int(GL.glGenBuffers(1))
        self._normal_buffer = int(GL.glGenBuffers(1))
        self._edge_surface_buffer = int(GL.glGenBuffers(1))
        self._edge_surface_indices = int(GL.glGenBuffers(1))
        self._edge_surface_texture = int(GL.glGenTextures(1))
        self._edge_surface_capacity = int(GL.glGetIntegerv(GL.GL_MAX_TEXTURE_BUFFER_SIZE))
        self._edge_surface_starts: dict[int, int] = {}
        self._overlay_array = int(GL.glGenVertexArrays(1))
        self._overlay_buffer = int(GL.glGenBuffers(1))
        self._indices = int(GL.glGenBuffers(1))
        self._mesh_markers = MeshMarkerOverlay(edge_surface_unit=_EDGE_SURFACE_TEXTURE_UNIT)
        self._gaussians: GaussianPass | None = None
        self._count = 0
        self._guide_count = 0
        self._guide_start = 0
        self._faces = np.empty((0, 6), dtype=np.float32)
        self._components: tuple[ComponentDrawing, ...] = ()
        self._ranges: Mapping[UUID, range] = {}
        self._component_starts: list[int] = []
        self._component_indices: dict[UUID, list[int]] = {}
        self._regular_batches: list[int] = []
        self._opaque_runs: list[range] = []
        self._line_batches: dict[UUID, list[int]] = {}
        self._marker_batches: dict[UUID, list[int]] = {}
        attachment = GL.GL_STENCIL_ATTACHMENT if GL.glGetIntegerv(GL.GL_DRAW_FRAMEBUFFER_BINDING) else GL.GL_STENCIL
        self._has_stencil = bool(GL.glGetFramebufferAttachmentParameteriv(GL.GL_DRAW_FRAMEBUFFER, attachment, GL.GL_FRAMEBUFFER_ATTACHMENT_OBJECT_TYPE))
        self._multisampled = bool(GL.glGetIntegerv(GL.GL_SAMPLE_BUFFERS))
        self._primitives: tuple[NDArray[np.float32], NDArray[np.uint32], NDArray[np.uint32], NDArray[np.intp]] | None = None
        stride = 6 * np.dtype(np.float32).itemsize
        for array, buffer in ((self._array, self._buffer), (self._overlay_array, self._overlay_buffer)):
            GL.glBindVertexArray(array)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, buffer)
            for location, offset in ((0, 0), (1, stride // 2)):
                GL.glEnableVertexAttribArray(location)
                GL.glVertexAttribPointer(location, 3, GL.GL_FLOAT, GL.GL_FALSE, stride, c_void_p(offset))
        GL.glBindVertexArray(self._array)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._normal_buffer)
        GL.glVertexAttribPointer(2, 3, GL.GL_FLOAT, GL.GL_FALSE, 0, c_void_p(0))
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._edge_surface_indices)
        GL.glVertexAttribIPointer(3, 1, GL.GL_UNSIGNED_INT, 0, c_void_p(0))
        GL.glVertexAttribI4ui(3, 0, 0, 0, 0)
        GL.glBindVertexArray(0)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_MULTISAMPLE)
        GL.glEnable(GL.GL_PROGRAM_POINT_SIZE)

    def upload(
        self,
        vertices: NDArray[np.float32],
        guides: NDArray[np.float32] | None = None,
        components: tuple[ComponentDrawing, ...] = (),
        *,
        ranges: Mapping[UUID, range] | None = None,
        normals: NDArray[np.float32] | None = None,
        face_vertex_keys: Mapping[UUID, FaceVertexKeys] | None = None,
        splats: tuple["GaussianDrawing", ...] = (),
    ) -> None:
        """Replace scene buffers, including support points for strokes that follow face depth.

        Parameters
        ----------
        vertices
            The packed world-space XYZ and RGB rows for scene triangles.
        guides
            Packed XYZ and RGB rows for viewport guides, or None to omit them.
        components
            The batches of styled point and line geometry.
        ranges
            Face row ranges keyed by the owning occurrence.
        normals
            Optional world-space normals aligned with the scene triangle rows.
        face_vertex_keys
            The source polygon vertex keys for triangles with indexed vertex markers.
        splats
            The world-space Gaussian drawing batches.

        Examples
        --------
        >>> renderer.upload(drawing.vertices, components=drawing.components, ranges=drawing.ranges)  # doctest: +SKIP

        """
        self._count = len(vertices)
        self._guide_count = 0 if guides is None else len(guides)
        self._faces = vertices
        self._components = components
        self._ranges = ranges if ranges is not None else {}
        self._component_starts = []
        self._component_indices = {}
        self._line_batches = {}
        self._marker_batches = {}
        start = self._count
        for index, batch in enumerate(components):
            self._component_starts.append(start)
            self._component_indices.setdefault(batch.guid, []).append(index)
            start += len(batch.rows)
            if batch.primitive is Primitive.LINES:
                self._line_batches.setdefault(batch.guid, []).append(index)
        self._component_starts.append(start)
        self._guide_start = start
        self._regular_batches = []
        for index, batch in enumerate(components):
            if batch.primitive is Primitive.POINTS and (batch.guid in self._ranges or batch.guid in self._line_batches):
                self._marker_batches.setdefault(batch.guid, []).append(index)
            else:
                self._regular_batches.append(index)
        self._regular_batches.sort(key=lambda index: (components[index].primitive is not Primitive.TRIANGLES, components[index].primitive is Primitive.POINTS))
        self._opaque_runs = []
        previous_style = None
        for index in self._regular_batches:
            batch = components[index]
            style = (batch.size, batch.round_caps, batch.arrowhead) if batch.primitive is Primitive.LINES and len(batch.rows) % 2 == 0 else None
            # Preserve the established order and leave gaps for components drawn in other passes.
            if style is not None and style == previous_style and self._opaque_runs[-1].stop == index:
                self._opaque_runs[-1] = range(self._opaque_runs[-1].start, index + 1)
            else:
                self._opaque_runs.append(range(index, index + 1))
            previous_style = style
        self._mesh_markers.upload(components, self._component_starts, self._ranges, face_vertex_keys or {})
        if splats and self._gaussians is None:
            self._gaussians = GaussianPass()
        if self._gaussians is not None:
            self._gaussians.upload(splats)
        self._primitives = None
        rows = [vertices, *(batch.rows for batch in components)]
        if guides is not None:
            rows.append(guides)
        vertices = np.concatenate(rows)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._buffer)
        GL.glBufferData(GL.GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL.GL_STATIC_DRAW)
        GL.glBindVertexArray(self._array)
        if normals is None:
            GL.glDisableVertexAttribArray(2)
            GL.glVertexAttrib3f(2, 0.0, 0.0, 0.0)
        else:
            normal_rows = np.zeros((len(vertices), 3), dtype=np.float32)
            normal_rows[: self._count] = normals
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._normal_buffer)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, normal_rows.nbytes, normal_rows, GL.GL_STATIC_DRAW)
            GL.glEnableVertexAttribArray(2)
        self._upload_edge_surfaces(components, len(vertices))
        GL.glBindVertexArray(0)

    def _upload_edge_surfaces(self, components: tuple[ComponentDrawing, ...], row_count: int) -> None:
        """Upload packed incident triangle points and each edge's buffer range.

        Parameters
        ----------
        components
            Component drawing batches in vertex-buffer order.
        row_count
            Total vertex rows, including faces and guides.

        Examples
        --------
        With the scene vertex array bound, upload the current stroke supports.

        >>> renderer._upload_edge_surfaces(drawing.components, renderer._guide_start + renderer._guide_count)  # doctest: +SKIP

        """
        batches = [(index, batch.edge_surfaces) for index, batch in enumerate(components) if batch.edge_surfaces is not None]
        self._edge_surface_starts = {}
        if not batches or sum(len(surfaces.points) for _, surfaces in batches) > self._edge_surface_capacity:
            GL.glDisableVertexAttribArray(3)
            return
        indices = np.zeros(row_count, dtype=np.uint32)
        positions = []
        start = 0
        for index, surfaces in batches:
            self._edge_surface_starts[index] = start
            offsets = np.asarray(surfaces.offsets, dtype=np.uint32) + start
            first, last = self._component_starts[index : index + 2]
            indices[first:last:2] = offsets[:-1]
            indices[first + 1 : last : 2] = offsets[1:]
            positions.append(self._edge_surface_rows(surfaces))
            start += len(surfaces.points)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._edge_surface_indices)
        GL.glBufferData(GL.GL_ARRAY_BUFFER, indices.nbytes, indices, GL.GL_STATIC_DRAW)
        GL.glEnableVertexAttribArray(3)
        points = np.concatenate(positions)
        GL.glBindBuffer(GL.GL_TEXTURE_BUFFER, self._edge_surface_buffer)
        GL.glBufferData(GL.GL_TEXTURE_BUFFER, points.nbytes, points, GL.GL_STATIC_DRAW)
        GL.glActiveTexture(int(GL.GL_TEXTURE0) + _EDGE_SURFACE_TEXTURE_UNIT)
        GL.glBindTexture(GL.GL_TEXTURE_BUFFER, self._edge_surface_texture)
        GL.glTexBuffer(GL.GL_TEXTURE_BUFFER, GL.GL_RGBA32F, self._edge_surface_buffer)
        GL.glBindTexture(GL.GL_TEXTURE_BUFFER, 0)
        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindBuffer(GL.GL_TEXTURE_BUFFER, 0)

    @staticmethod
    def _edge_surface_rows(surfaces: "EdgeSurfaces") -> NDArray[np.float32]:
        """Pack homogeneous world positions for the stroke support texture.

        Parameters
        ----------
        surfaces
            The incident triangle points of a stroke batch.

        Returns
        -------
        NDArray[np.float32]
            Packed XYZW rows.

        Examples
        --------
        >>> from compas_desktop.rendering.edge_surfaces import EdgeSurfaces
        >>> supports = EdgeSurfaces(np.array([[0.0, 1.0, 0.0]]), (0, 1))
        >>> OpenGLRenderer._edge_surface_rows(supports).tolist()
        [[0.0, 1.0, 0.0, 1.0]]

        """
        rows = np.ones((len(surfaces.points), 4), dtype=np.float32)
        rows[:, :3] = surfaces.points
        return rows

    def update_placements(self, drawing: "SceneDrawing", changed: set[UUID]) -> None:
        """Update vertex, stroke support, and marker rows without changing their layout.

        Parameters
        ----------
        drawing
            The updated drawing with the layout of the most recent full upload.
        changed
            Occurrence IDs with new world-space geometry.

        Examples
        --------
        With the renderer's owning context current, upload a moved occurrence.

        >>> renderer.update_placements(drawing, {object_guid})  # doctest: +SKIP

        """
        self._faces = drawing.vertices
        self._components = drawing.components
        self._primitives = None
        spans = [self._ranges[guid] for guid in changed if guid in self._ranges]
        indices = [index for guid in changed for index in self._component_indices.get(guid, ())]
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._buffer)
        try:
            for span in spans:
                rows = drawing.vertices[span.start : span.stop]
                GL.glBufferSubData(GL.GL_ARRAY_BUFFER, span.start * rows.strides[0], rows.nbytes, rows)
            for index in indices:
                rows = np.ascontiguousarray(drawing.components[index].rows)
                if rows.size:
                    GL.glBufferSubData(GL.GL_ARRAY_BUFFER, self._component_starts[index] * rows.strides[0], rows.nbytes, rows)
            if drawing.normals is not None:
                GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._normal_buffer)
                for span in spans:
                    rows = drawing.normals[span.start : span.stop]
                    GL.glBufferSubData(GL.GL_ARRAY_BUFFER, span.start * rows.strides[0], rows.nbytes, rows)
            for index in indices:
                if index in self._edge_surface_starts and (surfaces := drawing.components[index].edge_surfaces) is not None:
                    rows = self._edge_surface_rows(surfaces)
                    GL.glBindBuffer(GL.GL_TEXTURE_BUFFER, self._edge_surface_buffer)
                    GL.glBufferSubData(GL.GL_TEXTURE_BUFFER, self._edge_surface_starts[index] * rows.strides[0], rows.nbytes, rows)
            self._mesh_markers.update_placements(drawing.components, indices)
        finally:
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
            GL.glBindBuffer(GL.GL_TEXTURE_BUFFER, 0)

    def draw(
        self,
        matrix: NDArray[np.float32],
        width: int,
        height: int,
        background: RGB,
        *,
        highlight: tuple[tuple[range, ...], RGB] | None = None,
        selected: frozenset[UUID] = frozenset(),
        pixel_ratio: float = 1.0,
        lit: bool = True,
        opacity: float = 1.0,
        arrowheads: tuple[ProjectedArrowhead, ...] = (),
    ) -> None:
        """Draw scene geometry, guides, and topology-aware marker overlays.

        Strokes and round markers use coverage in physical framebuffer pixels.
        Surface strokes follow the depth of their incident triangles.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        width
            Physical framebuffer width in pixels.
        height
            Physical framebuffer height in pixels.
        background
            The viewport background as a normalized RGB triple.
        highlight
            Selected face row ranges and the highlight RGB color, if supplied.
        selected
            The GUIDs of highlighted occurrences.
        pixel_ratio
            Physical pixels per logical pixel.
        lit
            Whether to apply lighting to face colors.
        opacity
            Shared opacity for scene geometry. Viewport guides use their regular colors.
        arrowheads
            Projected arrowheads in logical viewport pixels.

        Examples
        --------
        >>> renderer.draw(camera.matrix(800, 600), 800, 600, LIGHT_THEME.background)  # doctest: +SKIP

        """
        GL.glViewport(0, 0, width, height)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_MULTISAMPLE)
        GL.glEnable(GL.GL_PROGRAM_POINT_SIZE)
        GL.glBlendFuncSeparate(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA, GL.GL_ONE, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glDepthFunc(GL.GL_LESS)
        GL.glDepthMask(GL.GL_TRUE)
        GL.glClearColor(*background, 1.0)
        GL.glClear(int(GL.GL_COLOR_BUFFER_BIT) | int(GL.GL_DEPTH_BUFFER_BIT))
        transform = np.ascontiguousarray(matrix.T)
        spans, selection_color = highlight if highlight is not None else ((), LIGHT_THEME.selection)
        GL.glUseProgram(self._edge_program)
        GL.glUniformMatrix4fv(self._edge_transform, 1, GL.GL_FALSE, transform)
        GL.glUniform2f(self._edge_viewport, width, height)
        GL.glUniform1f(self._edge_raster_subpixel, self._raster_subpixel)
        GL.glUniform3f(self._edge_selection_color, *selection_color)
        GL.glUniform1f(self._edge_opacity, opacity)
        GL.glUniform1i(self._edge_surface_points, _EDGE_SURFACE_TEXTURE_UNIT)
        if self._edge_surface_starts:
            GL.glActiveTexture(int(GL.GL_TEXTURE0) + _EDGE_SURFACE_TEXTURE_UNIT)
            GL.glBindTexture(GL.GL_TEXTURE_BUFFER, self._edge_surface_texture)
            GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glUseProgram(self._program)
        GL.glUniformMatrix4fv(self._transform, 1, GL.GL_FALSE, transform)
        GL.glUniform3f(self._selection_color, *selection_color)
        GL.glUniform1f(self._opacity, 1.0)
        GL.glBindVertexArray(self._array)
        GL.glUniform1i(self._unlit, not lit)
        try:
            if opacity < 1.0:
                self._draw_guides()
                GL.glUniform1f(self._opacity, opacity)
                self._draw_translucent(matrix, spans, selected, pixel_ratio, lit)
                if self._marker_batches:
                    # Build the nearest-geometry depth used by the marker overlay.
                    GL.glColorMask(GL.GL_FALSE, GL.GL_FALSE, GL.GL_FALSE, GL.GL_FALSE)
                    try:
                        self._draw_opaque((), frozenset(), pixel_ratio)
                    finally:
                        GL.glColorMask(GL.GL_TRUE, GL.GL_TRUE, GL.GL_TRUE, GL.GL_TRUE)
            else:
                if self._multisampled:
                    # Write color and depth only to samples covered by the opaque primitive.
                    GL.glEnable(GL.GL_SAMPLE_ALPHA_TO_COVERAGE)
                    GL.glEnable(GL.GL_SAMPLE_ALPHA_TO_ONE)
                else:
                    GL.glEnable(GL.GL_BLEND)
                self._draw_opaque(spans, selected, pixel_ratio)
                self._draw_guides()
            if self._marker_batches:
                self._draw_marker_overlays(transform, (width, height), selected, selection_color, pixel_ratio, opacity)
            if self._gaussians is not None:
                if opacity >= 1.0 and self._multisampled:
                    GL.glDisable(GL.GL_SAMPLE_ALPHA_TO_COVERAGE)
                    GL.glDisable(GL.GL_SAMPLE_ALPHA_TO_ONE)
                self._gaussians.draw(matrix, (width, height), selected=selected, selection_color=selection_color, pixel_ratio=pixel_ratio, opacity=opacity)
            if arrowheads:
                scale = np.array([2 * pixel_ratio / width, -2 * pixel_ratio / height])
                self._draw_arrowheads(arrowheads, scale, selected, selection_color, opacity)
        finally:
            if opacity >= 1.0:
                if self._multisampled:
                    GL.glDisable(GL.GL_SAMPLE_ALPHA_TO_COVERAGE)
                    GL.glDisable(GL.GL_SAMPLE_ALPHA_TO_ONE)
                else:
                    GL.glDisable(GL.GL_BLEND)
            if self._edge_surface_starts:
                GL.glActiveTexture(int(GL.GL_TEXTURE0) + _EDGE_SURFACE_TEXTURE_UNIT)
                GL.glBindTexture(GL.GL_TEXTURE_BUFFER, 0)
                GL.glActiveTexture(GL.GL_TEXTURE0)
            GL.glBindVertexArray(0)
            GL.glUseProgram(0)

    def _draw_arrowheads(
        self,
        heads: tuple[ProjectedArrowhead, ...],
        scale: NDArray[np.float64],
        selected: frozenset[UUID],
        selection_color: RGB,
        opacity: float,
    ) -> None:
        """Draw viewport arrowheads over the scene using a separate vertex buffer.

        Parameters
        ----------
        heads
            The screen-space arrowhead polygons.
        scale
            The factors for converting logical pixels to clip coordinates.
        selected
            The GUIDs of highlighted occurrences.
        selection_color
            The normalized RGB selection tint.
        opacity
            The overlay opacity for the current rendering mode.

        Examples
        --------
        >>> renderer._draw_arrowheads(heads, scale, frozenset(), LIGHT_THEME.selection, 1.0)  # doctest: +SKIP

        """
        rows = []
        for head in heads:
            corners = [0, 1, 2] if len(head.polygon) == 3 else [0, 1, 2, 0, 2, 3]
            xy = head.polygon[corners] * scale + [-1, 1]
            color = 0.2 * head.color + 0.8 * np.asarray(selection_color) if head.guid in selected else head.color
            rows.append(np.column_stack((xy, np.zeros(len(corners)), np.broadcast_to(color, (len(corners), 3)))))
        vertices = np.concatenate(rows).astype(np.float32)
        GL.glBindVertexArray(self._overlay_array)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._overlay_buffer)
        GL.glBufferData(GL.GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL.GL_STREAM_DRAW)
        GL.glUseProgram(self._program)
        GL.glUniformMatrix4fv(self._transform, 1, GL.GL_FALSE, np.eye(4, dtype=np.float32))
        GL.glUniform1i(self._unlit, True)
        GL.glUniform1i(self._round_points, False)
        GL.glUniform1i(self._selected_uniform, False)
        GL.glUniform1f(self._opacity, opacity)
        GL.glDisable(GL.GL_DEPTH_TEST)
        if opacity < 1.0:
            GL.glEnable(GL.GL_BLEND)
        try:
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, len(vertices))
        finally:
            GL.glDisable(GL.GL_BLEND)
            GL.glEnable(GL.GL_DEPTH_TEST)

    def _draw_opaque(self, spans: tuple[range, ...], selected: frozenset[UUID], pixel_ratio: float) -> None:
        """Draw opaque geometry, coalescing contiguous strokes with identical draw state.

        Parameters
        ----------
        spans
            The face row ranges to highlight.
        selected
            The occurrence GUIDs to highlight.
        pixel_ratio
            Physical pixels per logical pixel.

        Examples
        --------
        >>> renderer._draw_opaque((), frozenset(), 1.0)  # doctest: +SKIP

        """
        GL.glUseProgram(self._program)
        GL.glUniform1i(self._round_points, False)
        GL.glUniform1i(self._selected_uniform, False)
        start = 0
        for span in spans:
            GL.glDrawArrays(GL.GL_TRIANGLES, start, span.start - start)
            GL.glUniform1i(self._selected_uniform, True)
            GL.glDrawArrays(GL.GL_TRIANGLES, span.start, len(span))
            GL.glUniform1i(self._selected_uniform, False)
            start = span.stop
        GL.glDrawArrays(GL.GL_TRIANGLES, start, self._count - start)

        if self._opaque_runs:
            GL.glDepthFunc(GL.GL_LEQUAL)
            for run in self._opaque_runs:
                first = run.start
                if selected and len(run) > 1:
                    highlighted = self._components[first].guid in selected
                    for index in range(first + 1, run.stop):
                        next_highlighted = self._components[index].guid in selected
                        if next_highlighted != highlighted:
                            self._draw_component(first, selected, pixel_ratio, stop=index)
                            first, highlighted = index, next_highlighted
                self._draw_component(first, selected, pixel_ratio, stop=run.stop)
            GL.glDepthFunc(GL.GL_LESS)

    def _draw_component(self, index: int, selected: frozenset[UUID], pixel_ratio: float, *, stop: int | None = None) -> None:
        """Draw a component or a contiguous run with the same style and selection tint.

        Parameters
        ----------
        index
            The component batch index.
        selected
            The GUIDs of highlighted occurrences.
        pixel_ratio
            Physical pixels per logical pixel.
        stop
            Exclusive end of a coalesced run. Omit to draw only the indexed component.

        Examples
        --------
        >>> renderer._draw_component(0, frozenset(), 1.0)  # doctest: +SKIP

        """
        batch = self._components[index]
        primitive = self._select_component_program(batch, batch.guid in selected, pixel_ratio)
        first_row = self._component_starts[index]
        end_row = self._component_starts[index + 1 if stop is None else stop]
        GL.glDrawArrays(primitive, first_row, end_row - first_row)

    def _mark_visible_owner(self, guid: UUID, pixel_ratio: float) -> None:
        """Mark the pixels where an occurrence owns the frontmost geometry.

        Parameters
        ----------
        guid
            The occurrence whose faces and strokes are marked in the stencil.
        pixel_ratio
            Physical pixels per logical pixel.

        Examples
        --------
        >>> renderer._mark_visible_owner(object_guid, 1.0)  # doctest: +SKIP

        """
        GL.glClear(GL.GL_STENCIL_BUFFER_BIT)
        GL.glStencilFunc(GL.GL_ALWAYS, 1, 0xFF)
        GL.glStencilOp(GL.GL_KEEP, GL.GL_KEEP, GL.GL_REPLACE)
        GL.glDepthMask(GL.GL_FALSE)
        GL.glDepthFunc(GL.GL_EQUAL)
        GL.glColorMask(GL.GL_FALSE, GL.GL_FALSE, GL.GL_FALSE, GL.GL_FALSE)
        try:
            span = self._ranges.get(guid)
            if span is not None:
                GL.glUseProgram(self._program)
                GL.glUniform1i(self._unlit, True)
                GL.glUniform1i(self._round_points, False)
                GL.glDrawArrays(GL.GL_TRIANGLES, span.start, len(span))
            for index in self._line_batches.get(guid, ()):
                self._draw_component(index, frozenset(), pixel_ratio)
        finally:
            GL.glColorMask(GL.GL_TRUE, GL.GL_TRUE, GL.GL_TRUE, GL.GL_TRUE)
            GL.glStencilOp(GL.GL_KEEP, GL.GL_KEEP, GL.GL_KEEP)

    def _draw_marker_overlays(
        self,
        transform: NDArray[np.float32],
        viewport: tuple[int, int],
        selected: frozenset[UUID],
        selection_color: RGB,
        pixel_ratio: float,
        opacity: float,
    ) -> None:
        """Draw depth-tested markers and extend each indexed marker over its incident geometry.

        Parameters
        ----------
        transform
            The column-major world-to-clip transform.
        viewport
            The physical framebuffer dimensions.
        selected
            The GUIDs of highlighted occurrences.
        selection_color
            The current RGB selection highlight.
        pixel_ratio
            Physical pixels per logical pixel.
        opacity
            The scene's geometry opacity.

        Examples
        --------
        >>> renderer._draw_marker_overlays(transform, (800, 600), frozenset(), (1.0, 1.0, 0.0), 1.0, 1.0)  # doctest: +SKIP

        """
        translucent = opacity < 1.0
        if self._has_stencil:
            GL.glStencilMask(0xFF)
            GL.glClearStencil(0)
        if translucent:
            GL.glEnable(GL.GL_BLEND)
        try:
            for guid, markers in self._marker_batches.items():
                indexed = guid in self._mesh_markers.objects
                stencil = not indexed and self._has_stencil
                if stencil:
                    GL.glEnable(GL.GL_STENCIL_TEST)
                    self._mark_visible_owner(guid, pixel_ratio)
                    GL.glStencilFunc(GL.GL_ALWAYS, 0, 0xFF)
                GL.glDepthFunc(GL.GL_LEQUAL)
                GL.glDepthMask(GL.GL_FALSE if translucent else GL.GL_TRUE)
                for index in markers:
                    self._draw_component(index, selected, pixel_ratio)
                if indexed:
                    GL.glDepthMask(GL.GL_FALSE)
                    GL.glDepthFunc(GL.GL_EQUAL)
                    self._mesh_markers.draw(guid, transform, viewport, pixel_ratio, guid in selected, selection_color, opacity)
                elif stencil:
                    # Extend the marker over its owner's visible faces and strokes only.
                    GL.glStencilFunc(GL.GL_EQUAL, 1, 0xFF)
                    GL.glDepthMask(GL.GL_FALSE)
                    GL.glDepthFunc(GL.GL_GREATER)
                    for index in markers:
                        self._draw_component(index, selected, pixel_ratio)
                    GL.glDisable(GL.GL_STENCIL_TEST)
        finally:
            GL.glDisable(GL.GL_STENCIL_TEST)
            GL.glDisable(GL.GL_BLEND)
            GL.glDepthMask(GL.GL_TRUE)
            GL.glDepthFunc(GL.GL_LESS)

    def _draw_guides(self) -> None:
        """Draw the viewport grid and axes without writing depth.

        Examples
        --------
        >>> renderer._draw_guides()  # doctest: +SKIP

        """
        if self._guide_count:
            GL.glUseProgram(self._program)
            GL.glUniform1i(self._unlit, True)
            GL.glUniform1i(self._round_points, False)
            GL.glUniform1i(self._selected_uniform, False)
            # Guides are occluded by the scene but do not occlude each other.
            GL.glDepthMask(GL.GL_FALSE)
            try:
                GL.glDrawArrays(GL.GL_LINES, self._guide_start, self._guide_count)
            finally:
                GL.glDepthMask(GL.GL_TRUE)

    def _select_component_program(self, batch: ComponentDrawing, selected: bool, pixel_ratio: float) -> int:
        """Apply draw settings for strokes, markers, and unlit section fills.

        Parameters
        ----------
        batch
            Drawing batch that supplies the primitive type and logical size.
        selected
            Whether the owning occurrence is highlighted.
        pixel_ratio
            Physical pixels per logical pixel.

        Returns
        -------
        int
            The OpenGL primitive mode for the batch.

        Examples
        --------
        >>> mode = renderer._select_component_program(batch, selected=False, pixel_ratio=2.0)  # doctest: +SKIP

        """
        if batch.primitive is Primitive.LINES:
            GL.glUseProgram(self._edge_program)
            GL.glUniform1f(self._edge_width, batch.size * pixel_ratio)
            GL.glUniform1i(self._edge_round_caps, batch.round_caps)
            trim = arrowhead_size(batch.size)[0] if batch.arrowhead else 0.0
            GL.glUniform2f(self._edge_arrow_trim, trim * pixel_ratio, ARROW_END_ON_LIMIT * pixel_ratio)
            GL.glUniform1i(self._edge_selected, selected)
            return GL.GL_LINES
        GL.glUseProgram(self._program)
        GL.glUniform1i(self._unlit, True)
        GL.glUniform1i(self._selected_uniform, selected)
        if batch.primitive is Primitive.TRIANGLES:
            GL.glUniform1i(self._round_points, False)
            return GL.GL_TRIANGLES
        GL.glUniform1f(self._point_size, batch.size * pixel_ratio + float(batch.round_points))
        GL.glUniform1i(self._round_points, batch.round_points)
        return GL.GL_POINTS

    def _primitive_layout(self) -> tuple[NDArray[np.float32], NDArray[np.uint32], NDArray[np.uint32], NDArray[np.intp]]:
        """Describe the drawable primitives for depth sorting.

        Returns
        -------
        tuple[NDArray[np.float32], NDArray[np.uint32], NDArray[np.uint32], NDArray[np.intp]]
            World-space centers, first vertex indices, vertex counts, and batch IDs.

        Examples
        --------
        >>> centers, starts, sizes, batches = renderer._primitive_layout()  # doctest: +SKIP

        """
        if self._primitives is None:
            centers, starts, sizes, batches = [], [], [], []
            blocks = [(self._faces, 3, 0, 0)]
            blocks.extend((self._components[i].rows, int(self._components[i].primitive), self._component_starts[i], i + 2) for i in self._regular_batches)
            for rows, size, offset, batch in blocks:
                count = len(rows) // size
                centers.append(rows[:, :3].reshape(count, size, 3).mean(axis=1))
                starts.append(np.arange(offset, offset + len(rows), size, dtype=np.uint32))
                sizes.append(np.full(count, size, dtype=np.uint32))
                batches.append(np.full(count, batch, dtype=np.intp))
            self._primitives = (np.concatenate(centers), np.concatenate(starts), np.concatenate(sizes), np.concatenate(batches))
        return self._primitives

    def _draw_translucent(self, matrix: NDArray[np.float32], spans: tuple[range, ...], selected: frozenset[UUID], pixel_ratio: float, lit: bool) -> None:
        """Blend faces, strokes, and markers from back to front.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        spans
            The face row ranges to highlight.
        selected
            The occurrence GUIDs to highlight.
        pixel_ratio
            Physical pixels per logical pixel.
        lit
            Whether to apply lighting to face colors.

        Examples
        --------
        >>> renderer._draw_translucent(camera.matrix(800, 600), (), frozenset(), 1.0, lit=False)  # doctest: +SKIP

        """
        centers, starts, sizes, batches = self._primitive_layout()
        if not len(centers):
            return

        # Perspective clip W is view-space depth. Orthographic clip Z is already linear in depth.
        axis = matrix[3, :3] if np.any(matrix[3, :3]) else matrix[2, :3]
        order = np.argsort(-(centers @ axis), kind="stable")
        ordered_sizes = sizes[order]
        corners = np.arange(3, dtype=np.uint32)
        indices = (starts[order, None] + corners)[corners < ordered_sizes[:, None]]

        if spans:
            batches = batches.copy()
            for span in spans:
                batches[span.start // 3 : span.stop // 3] = 1
        ordered_batches = batches[order]
        runs = np.r_[0, np.flatnonzero(ordered_batches[1:] != ordered_batches[:-1]) + 1, len(order)]
        offsets = np.r_[0, np.cumsum(ordered_sizes, dtype=np.intp)]

        GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, self._indices)
        GL.glBufferData(GL.GL_ELEMENT_ARRAY_BUFFER, indices.nbytes, indices, GL.GL_STREAM_DRAW)
        GL.glEnable(GL.GL_BLEND)
        GL.glDepthMask(GL.GL_FALSE)
        try:
            for start, stop in zip(runs[:-1], runs[1:]):
                index = int(ordered_batches[start])
                if index < 2:
                    GL.glUseProgram(self._program)
                    GL.glUniform1i(self._unlit, not lit)
                    GL.glUniform1i(self._round_points, False)
                    GL.glUniform1i(self._selected_uniform, index == 1)
                    primitive = GL.GL_TRIANGLES
                else:
                    batch = self._components[index - 2]
                    primitive = self._select_component_program(batch, batch.guid in selected, pixel_ratio)
                first, last = int(offsets[start]), int(offsets[stop])
                GL.glDrawElements(primitive, last - first, GL.GL_UNSIGNED_INT, c_void_p(first * indices.itemsize))
        finally:
            GL.glDepthMask(GL.GL_TRUE)
            GL.glDisable(GL.GL_BLEND)
            GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, 0)

    def close(self) -> None:
        """Release scene buffers and the Gaussian and marker resources in their current context.

        Examples
        --------
        Make the owning OpenGL context current before releasing its resources.

        >>> renderer.close()  # doctest: +SKIP

        """
        self._mesh_markers.close()
        if self._gaussians is not None:
            self._gaussians.close()
        GL.glDeleteBuffers(6, [self._buffer, self._indices, self._overlay_buffer, self._normal_buffer, self._edge_surface_buffer, self._edge_surface_indices])
        GL.glDeleteTextures(1, [self._edge_surface_texture])
        GL.glDeleteVertexArrays(2, [self._array, self._overlay_array])
        GL.glDeleteProgram(self._program)
        GL.glDeleteProgram(self._edge_program)
