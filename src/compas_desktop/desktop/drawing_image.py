"""Render a prepared drawing into a standalone image."""

from typing import TYPE_CHECKING

from OpenGL import GL
from OpenGL.error import Error as OpenGLError
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from PySide6.QtGui import QOffscreenSurface
from PySide6.QtGui import QOpenGLContext
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtOpenGL import QOpenGLFramebufferObject
from PySide6.QtOpenGL import QOpenGLFramebufferObjectFormat

from ..config import RenderMode
from ..rendering.opengl_renderer import OpenGLRenderer

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray

    from ..rendering.scene_drawing import SceneDrawing
    from ..theme import RGB


def render_drawing_image(
    drawing: "SceneDrawing",
    matrix: "NDArray[np.float32]",
    size: tuple[int, int],
    *,
    surface_format: QSurfaceFormat,
    mode: RenderMode,
    background: "RGB",
) -> QImage:
    """Render a drawing with the desktop renderer in its own offscreen context.

    Parameters
    ----------
    drawing
        The scene geometry and component styles to render.
    matrix
        The world-to-clip transform for the export view.
    size
        The image width and height in pixels.
    surface_format
        The viewport format used to request a compatible OpenGL context.
    mode
        The desktop face and opacity settings to render.
    background
        The viewport background color.

    Returns
    -------
    QImage
        The rendered image with an upper-left origin.

    Examples
    --------
    Run this in a desktop Qt session with OpenGL available.

    >>> image = render_drawing_image(drawing, transform, (1600, 1200), surface_format=format, mode=RenderMode.LIT, background=(1, 1, 1))  # doctest: +SKIP

    """
    context = QOpenGLContext()
    format = QSurfaceFormat(surface_format)
    format.setSamples(0)
    context.setFormat(format)
    if not context.create():
        raise RuntimeError("Could not create an OpenGL context for the clip image.")

    surface = QOffscreenSurface()
    surface.setFormat(context.format())
    surface.create()
    previous = QOpenGLContext.currentContext()
    previous_surface = previous.surface() if previous is not None else None
    if not surface.isValid() or not context.makeCurrent(surface):
        raise RuntimeError("Could not start offscreen rendering for the clip image.")

    try:
        limit = min(int(GL.glGetIntegerv(GL.GL_MAX_TEXTURE_SIZE)), int(GL.glGetIntegerv(GL.GL_MAX_RENDERBUFFER_SIZE)))
        if max(size) > limit:
            raise ValueError(f"Clip images on this graphics device are limited to {limit} pixels per side.")
        attachments = QOpenGLFramebufferObjectFormat()
        attachments.setAttachment(QOpenGLFramebufferObject.Attachment.CombinedDepthStencil)
        attachments.setSamples(min(max(0, surface_format.samples()), int(GL.glGetIntegerv(GL.GL_MAX_SAMPLES))))
        framebuffer = QOpenGLFramebufferObject(QSize(*size), attachments)
        try:
            if not framebuffer.isValid() or not framebuffer.bind():
                raise RuntimeError("Could not allocate the framebuffer for the clip image.")
            renderer = OpenGLRenderer()
            try:
                renderer.upload(
                    drawing.vertices,
                    components=drawing.components,
                    ranges=drawing.ranges,
                    normals=drawing.normals,
                    face_vertex_keys=drawing.face_vertex_keys,
                    splats=drawing.splats,
                )
                renderer.draw(
                    matrix,
                    *size,
                    background,
                    lit=mode is RenderMode.LIT,
                    opacity=0.5 if mode is RenderMode.GHOSTED else 1.0,
                    arrowheads=drawing.arrowheads(matrix, size),
                )
                image = framebuffer.toImage()
                if image.isNull():
                    raise RuntimeError("Could not read the rendered clip image.")
                return image
            finally:
                renderer.close()
        finally:
            framebuffer.release()
            del framebuffer
    except OpenGLError as error:
        raise RuntimeError(f"OpenGL could not render the clip image: {error}") from error
    finally:
        context.doneCurrent()
        if previous is not None and previous_surface is not None:
            previous.makeCurrent(previous_surface)
