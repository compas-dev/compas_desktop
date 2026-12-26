"""Sample a camera move independently of playback and rendering."""

from dataclasses import dataclass
from math import isfinite

from .camera import Camera
from .camera import CameraSettings


@dataclass(frozen=True, slots=True)
class CameraMove:
    """Interpolate between two camera bookmarks over a fixed duration.

    Both bookmarks use the same camera preset. Perspective views interpolate
    yaw along the shortest arc. Orthographic views keep their preset orientation.

    Parameters
    ----------
    start
        The first camera bookmark.
    end
        The final camera bookmark.
    duration
        The positive duration in seconds.

    Examples
    --------
    >>> start = Camera().settings
    >>> end = start.with_position((4, -2, 1), (2, 0, 0))
    >>> CameraMove(start, end, 2).sample(1).target
    (1.0, 0.0, 0.0)

    """

    start: CameraSettings
    end: CameraSettings
    duration: float

    def __post_init__(self) -> None:
        """Validate both camera bookmarks and the duration before playback.

        Examples
        --------
        >>> start = Camera().settings
        >>> CameraMove(start, start, 1).duration
        1

        """
        if not isfinite(self.duration) or self.duration <= 0:
            raise ValueError("Camera move duration must be positive and finite.")
        if self.start.view != self.end.view:
            raise ValueError("Choose saved views that use the same camera preset.")
        camera = Camera()
        camera.set_settings(self.start)
        camera.set_settings(self.end)

    def sample(self, time: float) -> CameraSettings:
        """Get the camera at a time clamped to the move's endpoints.

        Parameters
        ----------
        time
            Elapsed time in seconds.

        Returns
        -------
        CameraSettings
            The interpolated camera.

        Examples
        --------
        >>> settings = Camera().settings
        >>> CameraMove(settings, settings, 1).sample(2) is settings
        True
        >>> from dataclasses import replace
        >>> move = CameraMove(replace(settings, yaw=170), replace(settings, yaw=-170), 2)
        >>> move.sample(1).yaw
        180.0

        """
        if not isfinite(time):
            raise ValueError("Camera sample time must be finite.")
        if time <= 0:
            return self.start
        if time >= self.duration:
            return self.end
        t = time / self.duration
        start, end = self.start, self.end
        yaw_delta = (end.yaw - start.yaw + 180) % 360 - 180
        x, y, z = (a * (1 - t) + b * t for a, b in zip(start.target, end.target, strict=True))
        return CameraSettings(
            start.view,
            (x, y, z),
            start.distance * (1 - t) + end.distance * t,
            start.yaw + yaw_delta * t,
            start.pitch * (1 - t) + end.pitch * t,
            start.field_of_view * (1 - t) + end.field_of_view * t,
        )
