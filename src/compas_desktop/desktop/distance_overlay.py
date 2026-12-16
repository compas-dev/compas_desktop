"""Paint transient distance measurement feedback over the viewport."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QWidget

if TYPE_CHECKING:
    from PySide6.QtGui import QPaintEvent

    from ..theme import Theme


class DistanceOverlay(QWidget):
    """Show snap feedback and a labeled measurement in logical viewport pixels.

    Parameters
    ----------
    parent
        The viewport hosting the overlay.

    Examples
    --------
    >>> overlay = DistanceOverlay(viewport)  # doctest: +SKIP

    """

    def __init__(self, parent: QWidget) -> None:
        """Make a hidden layer that passes pointer events to the viewport.

        Parameters
        ----------
        parent
            The viewport receiving measurement input.

        Examples
        --------
        >>> overlay = DistanceOverlay(viewport)  # doctest: +SKIP
        >>> overlay.isHidden()  # doctest: +SKIP
        True

        """
        super().__init__(parent)
        self.setObjectName("viewport.distanceMeasurement")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._start: QPointF | None = None
        self._end = QPointF()
        self._snapped = False
        self._label = ""
        self._label_box = QRectF()
        self._bounds = QRectF()
        self._accent = QColor()
        self._outline = QColor()
        self._text = QColor()
        self.hide()

    def show_measurement(self, start: QPointF | None, end: QPointF, snapped: bool, theme: "Theme", *, label: str = "") -> None:
        """Draw the snap preview or the completed measurement with its label.

        Parameters
        ----------
        start
            The projected first point when it is within the camera depth range.
        end
            The projected second point, snap candidate, or raw cursor position.
        snapped
            Whether the endpoint is snapped to a world point.
        theme
            The theme supplying the overlay colors.
        label
            The optional distance and units for a completed measurement.

        Examples
        --------
        >>> overlay.show_measurement(QPointF(50, 40), QPointF(100, 120), True, LIGHT_THEME, label="3 scene units")  # doctest: +SKIP

        """
        if start is None and not snapped:
            self.hide()
            return
        accent, outline, text = QColor(theme.measurement), QColor(theme.window), QColor(theme.text)
        previous = self._start, self._end, self._snapped, self._label, self._accent, self._outline, self._text
        if not self.isHidden() and previous == (start, end, snapped, label, accent, outline, text):
            return
        previous_bounds = self._bounds
        self._start, self._end, self._snapped, self._label = start, end, snapped, label
        self._accent, self._outline, self._text = accent, outline, text
        self._bounds = QRectF(start if start is not None else end, end).normalized().adjusted(-9, -9, 9, 9)
        if label and start is not None:
            midpoint = (start + end) / 2.0
            metrics = self.fontMetrics()
            width, height = metrics.horizontalAdvance(label) + 16, metrics.height() + 8
            self._label_box = QRectF(midpoint.x() - width / 2, midpoint.y() - height - 7, width, height)
            self._bounds = self._bounds.united(self._label_box.adjusted(-2, -2, 2, 2))
        else:
            self._label_box = QRectF()
        self.show()
        self.update(previous_bounds.united(self._bounds).intersected(QRectF(self.rect())).toAlignedRect())

    def paintEvent(self, event: "QPaintEvent") -> None:
        """Paint the outlined snap feedback and the distance label when present.

        Parameters
        ----------
        event
            The paint event supplied by Qt.

        Examples
        --------
        >>> overlay.update()  # doctest: +SKIP

        """
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            for color, width in ((self._outline, 4.0), (self._accent, 2.0)):
                painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                if self._start is not None:
                    painter.drawLine(self._start, self._end)
                    painter.drawEllipse(self._start, 2.5, 2.5)
                if self._snapped:
                    painter.drawEllipse(self._end, 6.0, 6.0)
                    painter.drawPoint(self._end)
            if not self._label_box.isEmpty():
                painter.setPen(QPen(self._accent, 1.0))
                painter.setBrush(self._outline)
                painter.drawRoundedRect(self._label_box, 4.0, 4.0)
                painter.setPen(self._text)
                painter.drawText(self._label_box, Qt.AlignmentFlag.AlignCenter, self._label)
        finally:
            painter.end()
