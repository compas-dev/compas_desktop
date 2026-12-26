"""Schedule one Viewer callback and optionally record its viewport frames."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtCore import QTimer

from .drawing_video import record_mp4

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from PySide6.QtGui import QImage

    from ..viewer import Viewer


class ViewerTimer(QTimer):
    """Run a callback while its Viewer is open.

    Parameters
    ----------
    viewer
        The owning Viewer and source of any captured frames.
    interval
        The timer interval in milliseconds.
    callback
        The function to call with each zero-based frame number.
    frames
        The maximum number of callbacks, or None to run until the window closes.
    capture
        The optional MP4 destination.
    fps
        The playback frame rate for a recording.

    Examples
    --------
    Register a timed callback for a Viewer before showing its window.

    >>> timer = ViewerTimer(viewer, 40, print, 25, None, 25)  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer", interval: int, callback: "Callable[[int], object]", frames: int | None, capture: "Path | None", fps: float) -> None:
        """Bind the timer and recording to the lifetime of the Viewer window.

        Parameters
        ----------
        viewer
            The owning Viewer and viewport capture source.
        interval
            The timer interval in milliseconds.
        callback
            The timed function.
        frames
            The maximum number of callbacks, if set.
        capture
            The MP4 destination, if recording.
        fps
            The playback frame rate.

        Examples
        --------
        >>> timer = ViewerTimer(viewer, 100, print, 10, None, 10)  # doctest: +SKIP

        """
        window = viewer._window
        super().__init__(window)
        self._viewer = viewer
        self._callback = callback
        self._frames = frames
        self._capture = capture
        self._fps = fps
        self._frame = 0
        self._running_callback = False
        self._finished = False
        self._recording = ExitStack()
        self._write: "Callable[[QImage], None] | None" = None
        self.setInterval(interval)
        self.setTimerType(Qt.TimerType.PreciseTimer)
        self.timeout.connect(self._tick)
        window.shown.connect(self.start)
        window.closing.connect(self._finish)
        self.destroyed.connect(self._recording.close)
        if window.isVisible():
            self.start()

    def _tick(self) -> None:
        """Run the next callback and record the viewport after it returns.

        Examples
        --------
        The connected Qt timer invokes the step while the Viewer is open.

        >>> timer.start()  # doctest: +SKIP

        """
        if self._running_callback or self._finished:
            return
        self._running_callback = True
        try:
            if self._capture is not None and self._write is None:
                self._write = self._recording.enter_context(record_mp4(self._capture, fps=self._fps))
            self._callback(self._frame)
            if self._finished:
                return
            if self._write is not None:
                self._write(self._viewer._capture_viewport_image())
            self._frame += 1
            if self._frame == self._frames:
                self._finish()
        except BaseException:
            self._stop()
            with self._recording:
                raise
        finally:
            self._running_callback = False

    def _finish(self) -> None:
        """Stop the timer and publish any successfully captured frames.

        Examples
        --------
        Closing the Viewer stops its timer and finalizes an active recording.

        >>> viewer.window.close()  # doctest: +SKIP

        """
        self._stop()
        self._recording.close()

    def _stop(self) -> None:
        """Stop scheduling and remove this timer from the owning window.

        Examples
        --------
        >>> timer._stop()  # doctest: +SKIP

        """
        if self._finished:
            return
        self._finished = True
        self.stop()
        self._viewer._window.shown.disconnect(self.start)
        self._viewer._window.closing.disconnect(self._finish)
        self.deleteLater()
