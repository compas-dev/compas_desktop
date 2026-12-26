"""Display the applied vertex color range as a mouse-transparent viewport legend."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QImage
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QVBoxLayout

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from compas.colors import Color

    from ..mesh_colormap import MeshColorMap
    from ..theme import Theme


def color_ramp(colors: Sequence["Color"]) -> QPixmap:
    """Make a ramp from the exact colors used by the mesh renderer.

    Parameters
    ----------
    colors
        Palette samples in ascending data order.

    Returns
    -------
    QPixmap
        A one-pixel-high ramp for a scaled Qt label.

    Examples
    --------
    With a running Qt application, create a ramp for a label.

    >>> color_ramp(ColorMap.from_mpl("viridis").colors)  # doctest: +SKIP

    """
    image = QImage(len(colors), 1, QImage.Format.Format_RGB32)
    for index, color in enumerate(colors):
        image.setPixelColor(index, 0, QColor.fromRgbF(*color.rgb))
    return QPixmap.fromImage(image)


class MeshColorScale(QFrame):
    """Draw the applied range of one visible mesh near the bottom-right corner.

    Parameters
    ----------
    parent
        The viewport hosting the scale.

    Examples
    --------
    >>> scale = MeshColorScale(viewport)  # doctest: +SKIP

    """

    def __init__(self, parent: "QWidget") -> None:
        """Create the palette ramp and its minimum and maximum labels.

        Parameters
        ----------
        parent
            The viewport hosting the scale.

        Examples
        --------
        >>> scale = MeshColorScale(viewport)  # doctest: +SKIP

        """
        super().__init__(parent)
        self.setObjectName("viewport.meshColorScale")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAutoFillBackground(True)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._title = QLabel()
        self._title.setTextFormat(Qt.TextFormat.PlainText)
        self._ramp = QLabel()
        self._ramp.setAccessibleName("Color scale from minimum to maximum")
        self._ramp.setFixedHeight(12)
        self._ramp.setScaledContents(True)
        self._ramp.setMinimumWidth(1)
        self._minimum, self._maximum = QLabel(), QLabel()
        self._minimum.setObjectName("meshColorScale.minimum")
        self._maximum.setObjectName("meshColorScale.maximum")
        labels = QHBoxLayout()
        labels.addWidget(self._minimum)
        labels.addStretch()
        labels.addWidget(self._maximum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)
        layout.addWidget(self._title)
        layout.addWidget(self._ramp)
        layout.addLayout(labels)
        self._display: tuple[str, "MeshColorMap"] | None = None
        self.hide()

    def set_scale(self, name: str, applied: "MeshColorMap | None") -> None:
        """Show the mesh and source labels with the applied ramp, or hide the legend.

        Parameters
        ----------
        name
            The displayed mesh occurrence name.
        applied
            The applied color map or None if no scale should be visible.

        Examples
        --------
        >>> scale.set_scale(occurrence.name, applied)  # doctest: +SKIP

        """
        display = (name, applied) if applied is not None else None
        if display == self._display:
            return
        self._display = display
        if applied is None:
            self.hide()
            return
        self._ramp.setPixmap(color_ramp(applied.colors))
        self._minimum.setText(f"{applied.bounds[0]:.8g}")
        self._maximum.setText(f"{applied.bounds[1]:.8g}")
        self._maximum.setVisible(applied.bounds[0] != applied.bounds[1])
        self.reposition()
        self.show()
        self.raise_()

    def set_theme(self, theme: "Theme") -> None:
        """Use the current Viewer panel and text colors.

        Parameters
        ----------
        theme
            The resolved Viewer theme.

        Examples
        --------
        >>> scale.set_theme(LIGHT_THEME)  # doctest: +SKIP

        """
        palette = self.palette()
        palette.setColor(self.backgroundRole(), QColor(theme.panel))
        palette.setColor(self.foregroundRole(), QColor(theme.text))
        self.setPalette(palette)

    def reposition(self) -> None:
        """Fit the legend to the viewport and align it to the bottom right.

        Examples
        --------
        >>> scale.reposition()  # doctest: +SKIP

        """
        parent = self.parentWidget()
        if self._display is None or parent is None:
            return
        name, applied = self._display
        width = max(1, min(250, parent.width() - 24))
        self._title.setText(self._title.fontMetrics().elidedText(f"{name} · {applied.source or 'Computed values'}", Qt.TextElideMode.ElideRight, max(1, width - 22)))
        height = self.sizeHint().height()
        self.setGeometry(max(0, parent.width() - width - 12), max(0, parent.height() - height - 12), width, height)
