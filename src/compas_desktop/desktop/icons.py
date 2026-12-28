"""Turn a packaged SVG into a Qt icon at standard and Retina scale."""

from importlib.resources.abc import Traversable

from PySide6.QtCore import QByteArray
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPixmap
from PySide6.QtSvg import QSvgRenderer


def svg_icon(source: Traversable, foreground: str, *, size: int = 20, selected_foreground: str | None = None, checked_foreground: str | None = None) -> QIcon:
    """Render an SVG icon in the requested colors and logical size.

    SVGs using `currentColor` are symbolic. Native menus can tint them
    against their own background.

    Parameters
    ----------
    source
        The SVG resource to render.
    foreground
        The display color used for symbolic SVGs.
    size
        The logical width and height of the icon.
    selected_foreground
        The optional display color for selected items.
    checked_foreground
        The optional display color for the checked state of a button.

    Returns
    -------
    QIcon
        The icon ready for a Qt action or item.

    Examples
    --------
    With a Qt application running, load and tint the Fit icon.

    >>> from compas_desktop.assets import icon_resource
    >>> icon = svg_icon(icon_resource("fit"), "#242B35")  # doctest: +SKIP

    """
    data = source.read_bytes()
    symbolic = b"currentColor" in data
    states = [(QIcon.Mode.Normal, QIcon.State.Off, foreground)]
    if selected_foreground is not None:
        states.append((QIcon.Mode.Selected, QIcon.State.Off, selected_foreground))
    if checked_foreground is not None:
        states.append((QIcon.Mode.Normal, QIcon.State.On, checked_foreground))
    icon = QIcon()
    for mode, state, color in states:
        svg = QSvgRenderer(QByteArray(data.replace(b"currentColor", color.encode("ascii"))))
        for ratio in (1, 2):
            pixmap = QPixmap(size * ratio, size * ratio)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            try:
                svg.render(painter)
            finally:
                painter.end()
            pixmap.setDevicePixelRatio(ratio)
            icon.addPixmap(pixmap, mode, state)
    icon.setIsMask(symbolic)
    return icon
