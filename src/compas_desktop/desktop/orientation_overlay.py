"""Draw the viewport's world-frame indicator in screen coordinates."""

from math import hypot
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QWidget

from ..theme import LIGHT_THEME
from ..theme import Theme

if TYPE_CHECKING:
    from PySide6.QtGui import QPaintEvent

    from ..interaction import Camera


class OrientationOverlay(QWidget):
    """Show the world axes at a fixed size as the camera rotates.

    Parameters
    ----------
    camera
        The camera whose rotation determines the overlay axes.
    parent
        The parent Qt widget.

    Examples
    --------
    >>> overlay = OrientationOverlay(camera, viewport)  # doctest: +SKIP

    """

    def __init__(self, camera: "Camera", parent: QWidget) -> None:
        """Bind a fixed-size orientation overlay to its viewport and camera.

        Parameters
        ----------
        camera
            The camera whose rotation determines the overlay axes.
        parent
            The parent Qt widget.

        Examples
        --------
        >>> overlay = OrientationOverlay(camera, viewport)  # doctest: +SKIP

        """
        super().__init__(parent)
        self._camera = camera
        self._theme = LIGHT_THEME
        self.setObjectName("viewport.worldOrientation")
        self.setFixedSize(84, 84)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_theme(self, theme: Theme) -> None:
        """Apply the current viewport and panel colors.

        Parameters
        ----------
        theme
            The resolved Viewer theme.

        Examples
        --------
        >>> overlay.set_theme(LIGHT_THEME)  # doctest: +SKIP

        """
        self._theme = theme
        self.update()

    def paintEvent(self, event: "QPaintEvent") -> None:
        """Project the positive world axes onto the camera plane.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        Qt schedules the paint callback.

        >>> overlay.update()  # doctest: +SKIP

        """
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            origin = QPointF(self.width() / 2, self.height() / 2)
            background = QColor(self._theme.panel)
            background.setAlpha(224)
            border = QColor(self._theme.divider)
            border.setAlpha(140)
            painter.setPen(QPen(border, 1))
            painter.setBrush(background)
            painter.drawEllipse(origin, 39, 39)

            font = painter.font()
            font.setPixelSize(11)
            font.setBold(True)
            painter.setFont(font)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            axes = self._camera.world_axes_in_view()
            colors = (
                QColor.fromRgbF(*self._theme.x_axis),
                QColor.fromRgbF(*self._theme.y_axis),
                QColor(self._theme.accent),
            )
            for index in axes[:, 2].argsort():
                x, y, depth = axes[index]
                direction = QPointF(float(x), -float(y))
                length = hypot(x, y)
                color = colors[index]
                tip = origin + direction * 23
                pen = QPen(color, 2)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                if length < 0.15:
                    # End-on axes point either toward the viewer or into the screen.
                    if depth > 0:
                        painter.setBrush(color)
                    painter.drawEllipse(tip, 3, 3)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    label = tip + QPointF(-9, 10)
                else:
                    painter.drawLine(origin, tip)
                    label = tip + direction * (10 / length)
                painter.drawText(QRectF(label.x() - 7, label.y() - 7, 14, 14), Qt.AlignmentFlag.AlignCenter, "XYZ"[index])
        finally:
            painter.end()
