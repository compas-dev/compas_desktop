"""Render a prepared drawing into a standalone image."""

from contextlib import contextmanager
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
    from collections.abc import Callable
    from collections.abc import Iterator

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
    with render_drawing_frames(drawing, size, surface_format=surface_format, mode=mode, background=background) as render:
        return render(matrix)


@contextmanager
def render_drawing_frames(
    drawing: "SceneDrawing",
    size: tuple[int, int],
    *,
    surface_format: QSurfaceFormat,
    mode: RenderMode,
    background: "RGB",
) -> "Iterator[Callable[[NDArray[np.float32]], QImage]]":
    """Reuse the offscreen context, framebuffer, and uploads across camera frames.

    Parameters
    ----------
    drawing
        The prepared scene geometry and styles shared by all frames.
    size
        The output width and height in pixels.
    surface_format
        The requested OpenGL surface format.
    mode
        The Desktop render mode.
    background
        The viewport background color.

    Yields
    ------
    Callable[[NDArray[np.float32]], QImage]
        A function that renders one world-to-clip matrix to an image.

    Examples
    --------
    Render multiple cameras inside a desktop Qt session with OpenGL available.

    >>> with render_drawing_frames(drawing, (800, 600), surface_format=format, mode=RenderMode.LIT, background=(1, 1, 1)) as render:  # doctest: +SKIP
    ...     first, second = render(start_matrix), render(end_matrix)

    """
    context = QOpenGLContext()
    format = QSurfaceFormat(surface_format)
    format.setSamples(0)
    context.setFormat(format)
    if not context.create():
        raise RuntimeError("Could not create an OpenGL context for image export.")

    surface = QOffscreenSurface()
    surface.setFormat(context.format())
    surface.create()
    previous = QOpenGLContext.currentContext()
    previous_surface = previous.surface() if previous is not None else None
    if not surface.isValid() or not context.makeCurrent(surface):
        raise RuntimeError("Could not start offscreen rendering for image export.")

    try:
        limit = min(int(GL.glGetIntegerv(GL.GL_MAX_TEXTURE_SIZE)), int(GL.glGetIntegerv(GL.GL_MAX_RENDERBUFFER_SIZE)))
        if max(size) > limit:
            raise ValueError(f"Images on this graphics device are limited to {limit} pixels per side.")
        attachments = QOpenGLFramebufferObjectFormat()
        attachments.setAttachment(QOpenGLFramebufferObject.Attachment.CombinedDepthStencil)
        attachments.setSamples(min(max(0, surface_format.samples()), int(GL.glGetIntegerv(GL.GL_MAX_SAMPLES))))
        framebuffer = QOpenGLFramebufferObject(QSize(*size), attachments)
        try:
            if not framebuffer.isValid():
                raise RuntimeError("Could not allocate the framebuffer for image export.")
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

                def render(matrix: "NDArray[np.float32]") -> QImage:
                    """Rasterize one camera with the shared offscreen renderer.

                    Parameters
                    ----------
                    matrix
                        The world-to-clip transform at the output size.

                    Returns
                    -------
                    QImage
                        The rendered frame.

                    Examples
                    --------
                    >>> frame = render(matrix)  # doctest: +SKIP

                    """
                    if framebuffer is None:
                        raise RuntimeError("The offscreen image renderer is closed.")
                    if not framebuffer.bind():
                        raise RuntimeError("Could not bind the framebuffer for image export.")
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
                        raise RuntimeError("Could not read the rendered image.")
                    return image

                yield render
            finally:
                renderer.close()
        finally:
            framebuffer.release()
            framebuffer = None
    except OpenGLError as error:
        raise RuntimeError(f"OpenGL could not render the image: {error}") from error
    finally:
        context.doneCurrent()
        if previous is not None and previous_surface is not None:
            previous.makeCurrent(previous_surface)
