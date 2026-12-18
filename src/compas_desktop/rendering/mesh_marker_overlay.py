"""Extend indexed vertex markers over their visible incident geometry."""

from collections.abc import Iterable
from collections.abc import Mapping
from uuid import UUID

import numpy as np
from numpy.typing import NDArray
from OpenGL import GL
from OpenGL.GL.shaders import compileProgram
from OpenGL.GL.shaders import compileShader

from ..assets import shader_source
from ..theme import RGB
from .scene_drawing import ComponentDrawing
from .scene_drawing import FaceVertexKeys
from .scene_drawing import Primitive

type _Draw = tuple[int, range, int, float]


class MeshMarkerOverlay:
    """Draw the part of each mesh marker that lies behind its own visible primitives.

    The ordinary point pass supplies coverage wherever the point passes the depth
    test. The overlay redraws visible incident triangles and edges in batches.
    Each fragment can use only the marker indices carried by its source primitive.

    Examples
    --------
    Create the overlay while the viewport's OpenGL context is current.

    >>> overlay = MeshMarkerOverlay()  # doctest: +SKIP

    """

    def __init__(self, *, edge_surface_unit: int = 2) -> None:
        """Allocate texture buffers and record the rasterization precision for strokes.

        Parameters
        ----------
        edge_surface_unit
            Texture unit where the renderer binds the incident triangle support points.

        Examples
        --------
        >>> overlay = MeshMarkerOverlay()  # doctest: +SKIP

        """
        self._buffers = tuple(int(buffer) for buffer in GL.glGenBuffers(2))
        self._textures = tuple(int(texture) for texture in GL.glGenTextures(2))
        self._raster_subpixel = 2.0 ** -int(GL.glGetIntegerv(GL.GL_SUBPIXEL_BITS))
        self._edge_surface_unit = edge_surface_unit
        self._programs: dict[int, tuple[int, dict[str, int]]] = {}
        self._draws: dict[UUID, list[_Draw]] = {}
        self._marker_starts: dict[int, int] = {}
        self.objects: frozenset[UUID] = frozenset()

    def upload(
        self,
        components: tuple[ComponentDrawing, ...],
        component_starts: list[int],
        faces: Mapping[UUID, range],
        face_keys: Mapping[UUID, FaceVertexKeys],
    ) -> None:
        """Upload marker rows and incidence and remember the marker buffer offsets.

        Parameters
        ----------
        components
            The styled stroke and marker batches.
        component_starts
            The first vertex row of each batch in the renderer's buffer.
        faces
            The triangle row ranges by scene occurrence.
        face_keys
            The source polygon keys for each triangle in an indexed batch.

        Examples
        --------
        >>> overlay.upload((), [], {}, {})  # doctest: +SKIP

        """
        vertices: dict[UUID, dict[int, int]] = {}
        marker_rows = []
        marker_starts = {}
        start = 0
        for index, batch in enumerate(components):
            if batch.primitive is Primitive.POINTS and batch.vertex_keys is not None:
                indices = vertices.setdefault(batch.guid, {})
                indices.update((key, start + row) for row, key in enumerate(batch.vertex_keys))
                rows = self._pack_markers(batch)
                marker_starts[index] = start
                marker_rows.append(rows)
                start += len(rows)

        self.objects = frozenset(vertices)
        self._draws = {}
        incidence: list[int] = []
        for guid, keys in face_keys.items():
            if guid in vertices:
                offset = _append_incidence(incidence, keys, len(keys), vertices[guid])
                if offset is not None:
                    self._draws.setdefault(guid, []).append((int(GL.GL_TRIANGLES), faces[guid], offset, 0.0))
        for first, batch in zip(component_starts, components):
            if batch.primitive is Primitive.LINES and batch.vertex_keys is not None and batch.guid in vertices:
                pairs = zip(batch.vertex_keys[::2], batch.vertex_keys[1::2])
                offset = _append_incidence(incidence, pairs, len(batch.rows) // 2, vertices[batch.guid])
                if offset is not None:
                    rows = range(first, first + len(batch.rows))
                    self._draws.setdefault(batch.guid, []).append((int(GL.GL_LINES), rows, offset, batch.size))
        self._marker_starts = marker_starts if incidence else {}

        for buffer, texture, internal_format, rows in zip(
            self._buffers,
            self._textures,
            (GL.GL_RGBA32F, GL.GL_RG32I),
            (
                np.concatenate(marker_rows) if marker_rows and incidence else np.empty(0, dtype=np.float32),
                np.asarray(incidence, dtype=np.int32),
            ),
        ):
            GL.glBindBuffer(GL.GL_TEXTURE_BUFFER, buffer)
            GL.glBufferData(GL.GL_TEXTURE_BUFFER, rows.nbytes, rows if rows.nbytes else None, GL.GL_STATIC_DRAW)
            if rows.nbytes:
                GL.glBindTexture(GL.GL_TEXTURE_BUFFER, texture)
                GL.glTexBuffer(GL.GL_TEXTURE_BUFFER, internal_format, buffer)
        GL.glBindBuffer(GL.GL_TEXTURE_BUFFER, 0)
        GL.glBindTexture(GL.GL_TEXTURE_BUFFER, 0)

    def update_placements(self, components: tuple[ComponentDrawing, ...], indices: Iterable[int]) -> None:
        """Replace the affected indexed marker rows without rebuilding incidence.

        Parameters
        ----------
        components
            Component batches with updated world-space positions.
        indices
            Indices of components with unchanged topology and new placement.

        Examples
        --------
        >>> overlay.update_placements(drawing.components, (0,))  # doctest: +SKIP

        """
        if not self._marker_starts:
            return
        GL.glBindBuffer(GL.GL_TEXTURE_BUFFER, self._buffers[0])
        try:
            for index in indices:
                if index in self._marker_starts:
                    rows = self._pack_markers(components[index])
                    if rows.size:
                        offset = self._marker_starts[index] * rows.strides[0]
                        GL.glBufferSubData(GL.GL_TEXTURE_BUFFER, offset, rows.nbytes, rows)
        finally:
            GL.glBindBuffer(GL.GL_TEXTURE_BUFFER, 0)

    @staticmethod
    def _pack_markers(batch: ComponentDrawing) -> NDArray[np.float32]:
        """Pack coordinates, colors, and footprint settings for the marker texture buffer.

        Parameters
        ----------
        batch
            Point marker batch with world-space coordinates.

        Returns
        -------
        NDArray[np.float32]
            Two RGBA texture elements for every marker.

        Examples
        --------
        >>> from uuid import uuid4
        >>> batch = ComponentDrawing(uuid4(), Primitive.POINTS, np.zeros((1, 6), dtype=np.float32), 5)
        >>> MeshMarkerOverlay._pack_markers(batch).shape
        (1, 8)

        """
        rows = np.empty((len(batch.rows), 8), dtype=np.float32)
        rows[:, :3] = batch.rows[:, :3]
        rows[:, 3] = batch.size
        rows[:, 4:7] = batch.rows[:, 3:]
        rows[:, 7] = batch.round_points
        return rows

    def draw(
        self,
        guid: UUID,
        transform: NDArray[np.float32],
        viewport: tuple[int, int],
        pixel_ratio: float,
        selected: bool,
        selection_color: RGB,
        opacity: float,
    ) -> None:
        """Shade markers using the same stroke depth as the ordinary geometry pass.

        Parameters
        ----------
        guid
            The occurrence being overlaid.
        transform
            Column-major world-to-clip matrix.
        viewport
            The framebuffer dimensions in physical pixels.
        pixel_ratio
            Physical pixels per logical pixel.
        selected
            Whether to tint the marker as part of the selection.
        selection_color
            The viewer's selection color.
        opacity
            The opacity of the vertex markers.

        Examples
        --------
        >>> overlay.draw(guid, transform, (800, 600), 1.0, False, (1.0, 1.0, 0.0), 1.0)  # doctest: +SKIP

        """
        draws = self._draws.get(guid)
        if not draws:
            return
        texture_unit = int(GL.GL_TEXTURE0)
        for unit, texture in enumerate(self._textures):
            GL.glActiveTexture(texture_unit + unit)
            GL.glBindTexture(GL.GL_TEXTURE_BUFFER, texture)
        for primitive, rows, offset, width in draws:
            if primitive not in self._programs:
                self._programs[primitive] = _overlay_program(primitive)
            program, uniforms = self._programs[primitive]
            GL.glUseProgram(program)
            GL.glUniformMatrix4fv(uniforms["transform"], 1, GL.GL_FALSE, transform)
            GL.glUniform2f(uniforms["viewport_size"], *viewport)
            GL.glUniform1f(uniforms["pixel_ratio"], pixel_ratio)
            GL.glUniform1i(uniforms["selected"], selected)
            GL.glUniform3f(uniforms["selection_color"], *selection_color)
            GL.glUniform1f(uniforms["opacity"], opacity)
            GL.glUniform1i(uniforms["primitive_start"], offset)
            GL.glUniform1i(uniforms["markers"], 0)
            GL.glUniform1i(uniforms["incidence"], 1)
            if primitive == GL.GL_LINES:
                GL.glUniform1f(uniforms["line_width"], width * pixel_ratio)
                GL.glUniform2f(uniforms["arrow_trim"], 0.0, 0.0)
                GL.glUniform1f(uniforms["raster_subpixel"], self._raster_subpixel)
                GL.glUniform1i(uniforms["edge_surface_points"], self._edge_surface_unit)
            GL.glDrawArrays(primitive, rows.start, len(rows))
        for unit in reversed(range(len(self._textures))):
            GL.glActiveTexture(texture_unit + unit)
            GL.glBindTexture(GL.GL_TEXTURE_BUFFER, 0)

    def close(self) -> None:
        """Release the texture buffers and programs in the owning context.

        Examples
        --------
        >>> overlay.close()  # doctest: +SKIP

        """
        GL.glDeleteTextures(self._textures)
        GL.glDeleteBuffers(len(self._buffers), self._buffers)
        for program, _ in self._programs.values():
            GL.glDeleteProgram(program)


def _append_incidence(buffer: list[int], primitives: Iterable[tuple[int, ...]], count: int, markers: Mapping[int, int]) -> int | None:
    """Pack per-primitive ranges followed by the eligible marker indices.

    Parameters
    ----------
    buffer
        The integer pairs already packed for previous batches.
    primitives
        The source vertex keys for each drawn primitive.
    count
        The number of primitives in this draw.
    markers
        The vertex-key lookup for displayed markers on the occurrence.

    Returns
    -------
    int | None
        The first primitive's range texel, or None if no primitive has a displayed marker.

    Examples
    --------
    >>> buffer = []
    >>> _append_incidence(buffer, [(4, 5), (5, 6)], 2, {4: 0})
    0
    >>> buffer
    [2, 3, 3, 3, 0, 0]

    """
    start = len(buffer)
    buffer.extend([0] * (2 * count))
    end = len(buffer)
    lower = upper = end // 2
    previous = None
    for row, keys in enumerate(primitives):
        # The triangles of one source polygon share the same key tuple.
        if keys is not previous:
            lower = len(buffer) // 2
            for key in keys:
                if key in markers:
                    buffer.extend((markers[key], 0))
            upper = len(buffer) // 2
            previous = keys
        offset = start + 2 * row
        buffer[offset] = lower
        buffer[offset + 1] = upper
    if len(buffer) == end:
        del buffer[start:]
        return None
    return start // 2


def _overlay_program(primitive: int) -> tuple[int, dict[str, int]]:
    """Compile the overlay shader with the same face or stroke rasterization.

    Parameters
    ----------
    primitive
        The OpenGL triangle or line draw mode.

    Returns
    -------
    tuple[int, dict[str, int]]
        The linked program with its uniform locations.

    Examples
    --------
    >>> program, uniforms = _overlay_program(GL.GL_TRIANGLES)  # doctest: +SKIP

    """
    shaders = [compileShader(shader_source("mesh.vert"), GL.GL_VERTEX_SHADER)]
    if primitive == GL.GL_LINES:
        shaders.append(compileShader(shader_source("mesh_edge.geom"), GL.GL_GEOMETRY_SHADER))
    shaders.append(compileShader(shader_source("mesh_marker.frag"), GL.GL_FRAGMENT_SHADER))
    program = compileProgram(*shaders, validate=False)
    names = (
        "transform",
        "viewport_size",
        "pixel_ratio",
        "selected",
        "selection_color",
        "opacity",
        "primitive_start",
        "markers",
        "incidence",
        "line_width",
        "arrow_trim",
        "raster_subpixel",
        "edge_surface_points",
    )
    return program, {name: GL.glGetUniformLocation(program, name) for name in names}
