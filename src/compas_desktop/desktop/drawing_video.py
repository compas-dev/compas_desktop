"""Encode rendered frames into an MP4 video with FFmpeg."""

import subprocess
import sys
from contextlib import ExitStack
from contextlib import contextmanager
from functools import partial
from itertools import chain
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from tempfile import TemporaryFile
from typing import TYPE_CHECKING

from PySide6.QtGui import QImage

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterable
    from collections.abc import Iterator
    from typing import IO

    from PySide6.QtCore import QSize


def write_mp4(path: Path, images: "Iterable[QImage]", *, fps: float) -> None:
    """Stream equally sized RGBA images into an H.264 MP4 file.

    Use FFmpeg with `libx264` from `PATH` or next to the underlying Python executable.
    Pad odd dimensions to even dimensions and publish the file after encoding completes.

    Parameters
    ----------
    path
        The final destination for the video.
    images
        Rendered frames in playback order, all at the same size.
    fps
        The positive number of frames per second.

    Examples
    --------
    With FFmpeg available, stream already rendered frames into a video.

    >>> write_mp4(Path("camera.mp4"), frames, fps=24)  # doctest: +SKIP

    """
    with record_mp4(path, fps=fps) as write:
        frames = iter(images)
        first = next(frames, None)
        if first is None:
            raise ValueError("An MP4 video needs at least one valid frame.")
        for image in chain((first,), frames):
            write(image)


@contextmanager
def record_mp4(path: Path, *, fps: float) -> "Iterator[Callable[[QImage], None]]":
    """Open an MP4 recording that receives frames one at a time.

    Start FFmpeg when the first frame sets the video dimensions. Publish the
    recording after a clean exit with at least one frame.

    Parameters
    ----------
    path
        The final destination for the video.
    fps
        The playback frame rate.

    Yields
    ------
    Callable[[QImage], None]
        A function that sends one complete frame to the recording.

    Examples
    --------
    With FFmpeg available, record two viewport frames.

    >>> with record_mp4(Path("animation.mp4"), fps=24) as write:  # doctest: +SKIP
    ...     write(first)
    ...     write(second)

    """
    ffmpeg = which("ffmpeg") or which("ffmpeg", path=str(Path(sys.executable).resolve().parent))
    if ffmpeg is None:
        raise RuntimeError("MP4 export needs FFmpeg with libx264. Install FFmpeg and make it available on PATH.")

    with TemporaryDirectory(dir=path.parent) as directory:
        staged = Path(directory) / "video.mp4"
        writer: Callable[[QImage], None] | None = None
        with ExitStack() as encoder:

            def write(image: QImage) -> None:
                """Send an image to FFmpeg, creating the encoder for the first frame.

                Parameters
                ----------
                image
                    The next full frame in playback order.

                Examples
                --------
                >>> write(first)  # doctest: +SKIP

                """
                nonlocal writer
                if image.isNull():
                    raise ValueError("An MP4 video needs valid frames.")
                if writer is None:
                    writer = encoder.enter_context(_open_encoder(ffmpeg, staged, image.size(), fps))
                writer(image)

            yield write
        if writer is not None:
            staged.replace(path)


@contextmanager
def _open_encoder(ffmpeg: str, path: Path, size: "QSize", fps: float) -> "Iterator[Callable[[QImage], None]]":
    """Open a frame writer for an FFmpeg process and wait for it on exit.

    Parameters
    ----------
    ffmpeg
        The FFmpeg executable.
    path
        The staging path for the MP4.
    size
        The input frame dimensions.
    fps
        The playback frame rate.

    Yields
    ------
    Callable[[QImage], None]
        The writer for complete images of the input frame size.

    Examples
    --------
    With FFmpeg available, encode one or more already rendered frames.

    >>> with _open_encoder("ffmpeg", Path("staged.mp4"), image.size(), 24) as write:  # doctest: +SKIP
    ...     write(image)

    """
    width, height = size.width(), size.height()
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgba",
        "-video_size",
        f"{width}x{height}",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-vf",
        "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(path),
    ]
    with (
        TemporaryFile() as log,
        subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as encoder,
    ):
        assert encoder.stdin is not None
        try:
            with encoder.stdin as stream:
                yield partial(_write_frame, stream, size)
        except BrokenPipeError:
            if not encoder.wait():
                raise RuntimeError("FFmpeg stopped accepting frames before the video was complete.") from None
        except BaseException:
            encoder.kill()
            raise

        if encoder.wait():
            log.seek(0)
            details = log.read().decode(errors="replace").strip()
            raise RuntimeError(f"FFmpeg could not encode the video.\n{details}")


def _write_frame(stream: "IO[bytes]", size: "QSize", image: QImage) -> None:
    """Write one complete, tightly packed RGBA frame.

    Parameters
    ----------
    stream
        The input pipe of the running encoder.
    size
        The dimensions the encoder expects.
    image
        The next image in playback order.

    Examples
    --------
    >>> _write_frame(stream, image.size(), image)  # doctest: +SKIP

    """
    if image.size() != size:
        raise ValueError("All frames in an animation must have the same size.")
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    stream.write(rgba.constBits())
