"""Depth-sort and blend Gaussian kernels in an OpenGL viewport."""

from ctypes import c_void_p
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np
from numpy.typing import NDArray
from OpenGL import GL
from OpenGL.GL.shaders import compileProgram
from OpenGL.GL.shaders import compileShader

from ..assets import shader_source
from .gaussian_drawing import _PIXEL_VARIANCE

if TYPE_CHECKING:
    from ..theme import RGB
    from .gaussian_drawing import GaussianDrawing


class GaussianPass:
    """Own the shaders and GPU buffers for one viewport's Gaussian kernels.

    Examples
    --------
    With an OpenGL context current, create a pass and upload its drawing.

    >>> gaussians = GaussianPass()  # doctest: +SKIP
    >>> gaussians.upload(drawing.splats)  # doctest: +SKIP

    """

    def __init__(self) -> None:
        """Allocate the kernel, depth index, and highlight buffers.

        Examples
        --------
        >>> gaussians = GaussianPass()  # doctest: +SKIP

        """
        self._program = compileProgram(
            compileShader(shader_source("gaussian.vert"), GL.GL_VERTEX_SHADER),
            compileShader(shader_source("gaussian.geom"), GL.GL_GEOMETRY_SHADER),
            compileShader(shader_source("gaussian.frag"), GL.GL_FRAGMENT_SHADER),
            validate=False,
        )
        self._transform = GL.glGetUniformLocation(self._program, "transform")
        self._viewport = GL.glGetUniformLocation(self._program, "viewport_size")
        self._variance = GL.glGetUniformLocation(self._program, "pixel_variance")
        self._highlight = GL.glGetUniformLocation(self._program, "selection_color")
        self._opacity = GL.glGetUniformLocation(self._program, "opacity")
        self._array = int(GL.glGenVertexArrays(1))
        self._kernels, self._indices, self._highlights = map(int, GL.glGenBuffers(3))
        self._batches: tuple["GaussianDrawing", ...] = ()
        self._centers = np.empty((0, 3), dtype=np.float32)
        self._sort_axis: NDArray[np.float32] | None = None
        self._selected: frozenset[UUID] | None = None

        GL.glBindVertexArray(self._array)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._kernels)
        stride = 17 * np.dtype(np.float32).itemsize
        for location, size, offset in ((0, 3, 0), (1, 3, 3), (2, 3, 6), (3, 3, 9), (4, 4, 12), (5, 1, 16)):
            GL.glEnableVertexAttribArray(location)
            GL.glVertexAttribPointer(location, size, GL.GL_FLOAT, GL.GL_FALSE, stride, c_void_p(offset * np.dtype(np.float32).itemsize))
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._highlights)
        GL.glEnableVertexAttribArray(6)
        GL.glVertexAttribPointer(6, 1, GL.GL_UNSIGNED_BYTE, GL.GL_FALSE, 0, c_void_p(0))
        GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, self._indices)
        GL.glBindVertexArray(0)

    def upload(self, batches: tuple["GaussianDrawing", ...]) -> None:
        """Upload all kernels and invalidate the camera-dependent order.

        Parameters
        ----------
        batches
            Visible world-space splats grouped by their scene occurrences.

        Examples
        --------
        >>> gaussians.upload(drawing.splats)  # doctest: +SKIP

        """
        self._batches = batches
        self._sort_axis = None
        self._selected = None
        rows = np.concatenate([batch.rows for batch in batches]) if batches else np.empty((0, 17), dtype=np.float32)
        self._centers = np.ascontiguousarray(rows[:, :3])
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._kernels)
        GL.glBufferData(GL.GL_ARRAY_BUFFER, rows.nbytes, rows, GL.GL_STATIC_DRAW)

    def draw(
        self,
        matrix: NDArray[np.float32],
        viewport: tuple[int, int],
        *,
        selected: frozenset[UUID],
        selection_color: "RGB",
        pixel_ratio: float,
        opacity: float,
    ) -> None:
        """Blend the splats back to front while testing against scene depth.

        Parameters
        ----------
        matrix
            World-to-clip transform.
        viewport
            Physical framebuffer width and height.
        selected
            The highlighted occurrence identifiers.
        selection_color
            The viewport highlight color.
        pixel_ratio
            Physical pixels per logical viewport pixel.
        opacity
            The overall opacity from the render mode.

        Examples
        --------
        >>> gaussians.draw(camera.matrix(800, 600), (800, 600), selected=frozenset(), selection_color=(1, 1, 0), pixel_ratio=1, opacity=1)  # doctest: +SKIP

        """
        if not len(self._centers):
            return
        GL.glBindVertexArray(self._array)
        # Perspective clip W is linear depth. Orthographic clip Z is linear already.
        axis = matrix[3, :3] if np.any(matrix[3, :3]) else matrix[2, :3]
        if self._sort_axis is None or not np.array_equal(self._sort_axis, axis):
            order = np.argsort(-(self._centers @ axis), kind="stable").astype(np.uint32)
            GL.glBufferData(GL.GL_ELEMENT_ARRAY_BUFFER, order.nbytes, order, GL.GL_DYNAMIC_DRAW)
            self._sort_axis = axis.copy()
        if self._selected != selected:
            highlights = np.empty(len(self._centers), dtype=np.uint8)
            start = 0
            for batch in self._batches:
                stop = start + len(batch.rows)
                highlights[start:stop] = batch.guid in selected
                start = stop
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._highlights)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, highlights.nbytes, highlights, GL.GL_DYNAMIC_DRAW)
            self._selected = selected

        GL.glUseProgram(self._program)
        GL.glUniformMatrix4fv(self._transform, 1, GL.GL_FALSE, np.ascontiguousarray(matrix.T))
        GL.glUniform2f(self._viewport, *viewport)
        GL.glUniform1f(self._variance, _PIXEL_VARIANCE * pixel_ratio**2)
        GL.glUniform3f(self._highlight, *selection_color)
        GL.glUniform1f(self._opacity, opacity)
        GL.glEnable(GL.GL_BLEND)
        GL.glDepthMask(GL.GL_FALSE)
        try:
            GL.glDrawElements(GL.GL_POINTS, len(self._centers), GL.GL_UNSIGNED_INT, c_void_p(0))
        finally:
            GL.glDepthMask(GL.GL_TRUE)
            GL.glDisable(GL.GL_BLEND)
            GL.glBindVertexArray(0)

    def close(self) -> None:
        """Release the OpenGL resources while their context is current.

        Examples
        --------
        >>> gaussians.close()  # doctest: +SKIP

        """
        GL.glDeleteBuffers(3, [self._kernels, self._indices, self._highlights])
        GL.glDeleteVertexArrays(1, [self._array])
        GL.glDeleteProgram(self._program)
