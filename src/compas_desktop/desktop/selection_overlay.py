"""Paint the viewport selection rectangle in logical pixel coordinates."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QWidget

if TYPE_CHECKING:
    from PySide6.QtGui import QPaintEvent


class SelectionOverlay(QWidget):
    """Show a dashed outline above the viewport during window selection.

    Parameters
    ----------
    parent
        The viewport hosting the overlay.

    Examples
    --------
    >>> overlay = SelectionOverlay(viewport)  # doctest: +SKIP

    """

    def __init__(self, parent: QWidget) -> None:
        """Create a hidden overlay that lets mouse events reach the viewport.

        Parameters
        ----------
        parent
            The viewport hosting the overlay.

        Examples
        --------
        >>> overlay = SelectionOverlay(viewport)  # doctest: +SKIP
        >>> overlay.isHidden()  # doctest: +SKIP

        """
        super().__init__(parent)
        self._rectangle = QRectF()
        self._color = QColor()
        self.setObjectName("viewport.selectionWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def show_rectangle(self, rectangle: QRectF, color: str) -> None:
        """Display the current drag bounds in the Viewer accent color.

        Parameters
        ----------
        rectangle
            The normalized selection rectangle in viewport coordinates.
        color
            The outline color in hexadecimal notation.

        Examples
        --------
        >>> overlay.show_rectangle(QRectF(20, 20, 150, 80), "#245DC1")  # doctest: +SKIP

        """
        self._rectangle = rectangle
        self._color = QColor(color)
        self.show()
        self.update()

    def paintEvent(self, event: "QPaintEvent") -> None:
        """Draw the dashed outline when Qt repaints the overlay.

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
            painter.setPen(QPen(self._color, 1.5, Qt.PenStyle.DashLine, Qt.PenCapStyle.FlatCap))
            painter.drawRect(self._rectangle)
        finally:
            painter.end()
