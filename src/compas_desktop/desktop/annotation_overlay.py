"""Paint Core Scene annotations in viewport coordinates."""

from math import hypot
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPainterPathStroker
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from PySide6.QtWidgets import QWidget

from compas.scene import ArrowAnnotation
from compas.scene import DistanceDimension
from compas.scene import TextAnnotation
from compas.scene.exceptions import SceneItemNotBoundError
from compas.tolerance import TOL

from ..rendering.arrowheads import arrowhead_polygon
from ..rendering.arrowheads import arrowhead_size
from ..rendering.snap_query import project_snap_point
from ..theme import LIGHT_THEME

if TYPE_CHECKING:
    from uuid import UUID

    from numpy.typing import NDArray
    from PySide6.QtGui import QPaintEvent

    from compas.colors import Color
    from compas.geometry import Point
    from compas.scene import Scene
    from compas.scene import SceneAnnotation

    from ..interaction import Camera
    from ..theme import Theme


class AnnotationOverlay(QWidget):
    """Project visible scene text, arrows, and dimensions over the viewport.

    Parameters
    ----------
    camera
        The camera shared with the spatial drawing.
    parent
        The viewport hosting this overlay.

    Examples
    --------
    >>> overlay = AnnotationOverlay(camera, viewport)  # doctest: +SKIP
    >>> overlay.set_scene(scene)  # doctest: +SKIP

    """

    def __init__(self, camera: "Camera", parent: QWidget) -> None:
        """Create a drawing layer that lets pointer events reach the viewport.

        Parameters
        ----------
        camera
            The camera shared with the spatial drawing.
        parent
            The viewport hosting this overlay.

        Examples
        --------
        >>> overlay = AnnotationOverlay(camera, viewport)  # doctest: +SKIP

        """
        super().__init__(parent)
        self.setObjectName("viewport.annotations")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.theme = LIGHT_THEME
        self._camera = camera
        self._selected: frozenset[UUID] = frozenset()
        self._hits: list[tuple[UUID, QPainterPath]] = []
        self._entries: list[tuple[SceneAnnotation, TextAnnotation | ArrowAnnotation | DistanceDimension]] = []
        self.positions = np.empty((0, 3), dtype=np.float32)
        self.hide()

    def set_scene(self, scene: "Scene") -> None:
        """Update the visible, bound annotation entries for the working scene.

        Parameters
        ----------
        scene
            The working scene with current annotation entries.

        Examples
        --------
        >>> overlay.set_scene(scene)  # doctest: +SKIP

        """
        self._entries = []
        self._hits = []
        points: list[Point] = []
        visible = getattr(scene, "visible_annotations", None)
        if visible is None:
            visible = tuple(entry for entry in scene.annotations if entry.show)
        for entry in visible:
            try:
                item = entry.item
            except SceneItemNotBoundError:
                continue
            self._entries.append((entry, item))
            if isinstance(item, TextAnnotation):
                points.append(item.anchor)
            elif isinstance(item, ArrowAnnotation):
                points.extend((item.start, item.end))
            else:
                anchors = item.resolve(scene)
                if anchors is not None:
                    points.extend(anchors)
                    points.extend(_dimension_points(entry, anchors))
        self.positions = np.array([(point.x, point.y, point.z) for point in points], dtype=np.float32).reshape(-1, 3)
        self.setVisible(bool(self._entries))
        self.update()

    def set_selected(self, guids: "frozenset[UUID]") -> None:
        """Use the viewport selection color for the supplied annotations.

        Parameters
        ----------
        guids
            Annotation entry GUIDs to highlight when visible.

        Examples
        --------
        >>> overlay.set_selected(frozenset({label.guid}))  # doctest: +SKIP

        """
        if guids != self._selected:
            self._selected = guids
            self.update()

    def set_theme(self, theme: "Theme") -> None:
        """Use the viewport theme for text and arrows with default colors.

        Parameters
        ----------
        theme
            The active viewport theme.

        Examples
        --------
        >>> overlay.set_theme(LIGHT_THEME)  # doctest: +SKIP

        """
        self.theme = theme
        self.update()

    def pick(self, position: QPointF) -> "UUID | None":
        """Pick the frontmost painted annotation under the cursor.

        Parameters
        ----------
        position
            Cursor position in logical viewport pixels.

        Returns
        -------
        UUID | None
            The matched annotation entry, or None.

        Examples
        --------
        >>> overlay.pick(QPointF(100, 100))  # doctest: +SKIP

        """
        region = QRectF(position.x() - 4, position.y() - 4, 8, 8)
        return next((guid for guid, shape in reversed(self._hits) if shape.intersects(region)), None)

    def pick_window(self, start: QPointF, end: QPointF) -> "tuple[UUID, ...]":
        """Select contained or crossing annotation graphics in a drag rectangle.

        Parameters
        ----------
        start, end
            The ordered drag endpoints in logical viewport pixels.

        Returns
        -------
        tuple[UUID, ...]
            Matched annotation entries in draw order.

        Examples
        --------
        >>> overlay.pick_window(QPointF(100, 100), QPointF(200, 200))  # doctest: +SKIP

        """
        window = QRectF(start, end).normalized()
        if end.x() < start.x():
            return tuple(guid for guid, shape in self._hits if shape.intersects(window))
        return tuple(guid for guid, shape in self._hits if window.contains(shape.boundingRect()))

    def paintEvent(self, event: "QPaintEvent") -> None:
        """Draw the annotations using the current camera.

        Parameters
        ----------
        event
            The Qt repaint event.

        Examples
        --------
        >>> overlay.update()  # doctest: +SKIP

        """
        size = self.width(), self.height()
        matrix = self._camera.matrix(*size)
        painter = QPainter(self)
        self._hits = []
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            selection = QColor.fromRgbF(*self.theme.selection)
            for entry, item in self._entries:
                shape = QPainterPath()
                highlight = selection if entry.guid in self._selected else None
                authored = getattr(entry, "color", None)
                color = highlight if highlight is not None else _qt_color(authored) if authored is not None else QColor(self.theme.text)
                painter.setPen(color)
                if isinstance(item, TextAnnotation):
                    point = self._project(item.anchor, matrix)
                    if point is not None:
                        height = item.height
                        if item.height_mode == "world":
                            depth = matrix[3] @ np.array([*item.anchor, 1.0])
                            height *= float(np.linalg.norm(matrix[1, :3])) * self.height() / (2 * depth)
                        shape = _draw_label(painter, entry, item.text, point, height, item.horizontal_alignment, item.vertical_alignment, selected=highlight is not None)
                elif isinstance(item, ArrowAnnotation):
                    painter.setPen(QPen(color, 4 if highlight is not None else 3))
                    start, end = self._project(item.start, matrix), self._project(item.end, matrix)
                    if start is not None and end is not None:
                        shape = _draw_arrow(painter, start, end, *arrowhead_size(3))
                else:
                    shape = self._draw_dimension(painter, entry, item, matrix, highlight)
                if not shape.isEmpty():
                    self._hits.append((entry.guid, shape))
        finally:
            painter.end()

    def _project(self, point: "Point", matrix: "NDArray[np.float32]") -> QPointF | None:
        """Project a world point within the camera's depth range.

        Parameters
        ----------
        point
            The world point to project.
        matrix
            The world-to-clip matrix.

        Returns
        -------
        QPointF | None
            Logical viewport coordinates, or None outside the camera depth range.

        Examples
        --------
        >>> overlay._project(Point(0, 0, 0), matrix)  # doctest: +SKIP

        """
        position = project_snap_point((point.x, point.y, point.z), matrix, (self.width(), self.height()))
        return QPointF(*position) if position is not None else None

    def _draw_dimension(self, painter: QPainter, entry: "SceneAnnotation", item: DistanceDimension, matrix: "NDArray[np.float32]", highlight: QColor | None) -> QPainterPath:
        """Draw the resolved dimension line, extension lines, and formatted label.

        Parameters
        ----------
        painter
            The active annotation painter.
        entry
            The scene entry supplying layout and style.
        item
            The distance dimension with fixed or associative anchors.
        matrix
            The world-to-clip matrix.
        highlight
            The viewport selection color, or None for the authored dimension colors.

        Returns
        -------
        QPainterPath
            The painted region for viewport picking.

        Examples
        --------
        >>> region = overlay._draw_dimension(painter, entry, dimension, matrix, None)  # doctest: +SKIP

        """
        shape = QPainterPath()
        anchors = item.resolve(entry.scene)
        style = entry.style
        if anchors is None or style is None:
            return shape
        points = _dimension_points(entry, anchors)

        start, end = (self._project(point, matrix) for point in points)
        if start is None or end is None:
            return shape
        color = highlight if highlight is not None else _qt_color(style.color)
        if points is not anchors:
            painter.setPen(QPen(color, style.extension_line_width))
            for point, end_point in zip(anchors, (start, end), strict=True):
                projected = self._project(point, matrix)
                if projected is not None:
                    shape = shape.united(_draw_line(painter, projected, end_point))
        painter.setPen(QPen(color, style.line_width + (1 if highlight is not None else 0)))
        shape = shape.united(_draw_arrow(painter, start, end, style.arrow_size * 4 / 3, style.arrow_size))
        label = self._project((points[0] + points[1]) * 0.5, matrix)
        if label is not None:
            delta = end - start
            length = hypot(delta.x(), delta.y())
            if length:
                label += QPointF(delta.y(), -delta.x()) * (style.label_offset / length)
            text = _draw_label(painter, entry, item.formatted_label(entry.scene) or "", label, style.text_size, "center", "center", selected=highlight is not None)
            shape = shape.united(text)
        return shape


def _dimension_points(entry: "SceneAnnotation", anchors: "tuple[Point, Point]") -> "tuple[Point, Point]":
    """Apply the authored dimension offset in its world-space plane.

    Parameters
    ----------
    entry
        The annotation entry with the dimension layout.
    anchors
        The two resolved anchor points.

    Returns
    -------
    tuple[Point, Point]
        The dimension line endpoints, with a valid offset applied when present.

    Examples
    --------
    >>> from compas.geometry import Point, Vector
    >>> from compas.scene import DistanceDimensionLayout, PointAnchor, SceneAnnotation
    >>> anchors = Point(0, 0, 0), Point(3, 0, 0)
    >>> item = DistanceDimension(PointAnchor(anchors[0]), PointAnchor(anchors[1]))
    >>> entry = SceneAnnotation(item, layout=DistanceDimensionLayout(2, Vector(0, 0, 1)))
    >>> _dimension_points(entry, anchors)[0].y
    2.0

    """
    layout = entry.layout
    if layout is None or not layout.offset:
        return anchors
    normal = layout.plane_normal
    if normal is None:
        return anchors
    direction = normal.cross(anchors[1] - anchors[0])
    if TOL.is_zero(direction.length):
        return anchors
    displacement = direction.unitized() * layout.offset
    return anchors[0] + displacement, anchors[1] + displacement


def _qt_color(color: "Color") -> QColor:
    """Convert a COMPAS color and its alpha to a Qt color.

    Parameters
    ----------
    color
        The COMPAS color.

    Returns
    -------
    QColor
        The corresponding Qt color.

    Examples
    --------
    >>> from compas.colors import Color
    >>> _qt_color(Color.red()).name()
    '#ff0000'

    """
    return QColor.fromRgbF(*color.rgba)


def _draw_label(painter: QPainter, entry: "SceneAnnotation", text: str, point: QPointF, height: float, horizontal: str, vertical: str, *, selected: bool = False) -> QPainterPath:
    """Paint aligned text and its optional background around a projected point.

    Parameters
    ----------
    painter
        The active annotation painter.
    entry
        The scene entry supplying background and padding.
    text
        The label to paint.
    point
        The projected alignment point.
    height
        The font size in logical pixels.
    horizontal, vertical
        The alignment relative to the point.
    selected
        Whether to outline the label in the current pen color.

    Returns
    -------
    QPainterPath
        The label's pickable bounds.

    Examples
    --------
    >>> region = _draw_label(painter, entry, "North", QPointF(50, 50), 14, "left", "bottom")  # doctest: +SKIP

    """
    shape = QPainterPath()
    if not text or height < 1:
        return shape
    font = painter.font()
    font.setPixelSize(round(min(height, 4096)))
    painter.setFont(font)
    flags = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
    box = painter.boundingRect(QRectF(), flags, text)
    x = point.x() - {"left": 0.0, "center": 0.5, "right": 1.0}[horizontal] * box.width()
    y = point.y() - {"top": 0.0, "center": 0.5, "bottom": 1.0}[vertical] * box.height()
    box.moveTopLeft(QPointF(x, y))
    background = entry.label_background
    padding = entry.label_background_padding if background is not None else 2
    border = box.adjusted(-padding, -padding, padding, padding)
    shape.addRect(border)
    if background is not None:
        painter.fillRect(border, _qt_color(background))
    if selected:
        pen = painter.pen()
        painter.setPen(QPen(pen.color(), 1))
        painter.drawRect(border)
        painter.setPen(pen)
    painter.drawText(box, flags, text)
    return shape


def _draw_line(painter: QPainter, start: QPointF, end: QPointF) -> QPainterPath:
    """Paint a shaft or extension segment and return its stroked region.

    Parameters
    ----------
    painter
        The active annotation painter.
    start, end
        Projected endpoints in logical viewport pixels.

    Returns
    -------
    QPainterPath
        The rendered segment footprint.

    Examples
    --------
    >>> region = _draw_line(painter, QPointF(1, 4), QPointF(10, 4))  # doctest: +SKIP

    """
    painter.drawLine(start, end)
    line = QPainterPath(start)
    line.lineTo(end)
    return QPainterPathStroker(painter.pen()).createStroke(line)


def _draw_arrow(painter: QPainter, start: QPointF, end: QPointF, length: float, width: float) -> QPainterPath:
    """Paint the standard filled arrowhead and trim the shaft to its base.

    Parameters
    ----------
    painter
        The active annotation painter.
    start, end
        The projected shaft endpoints.
    length, width
        The arrowhead dimensions in logical pixels.

    Returns
    -------
    QPainterPath
        The footprint of the shaft and head.

    Examples
    --------
    >>> region = _draw_arrow(painter, QPointF(20, 30), QPointF(90, 60), 12, 10)  # doctest: +SKIP

    """
    if width <= 0:
        return _draw_line(painter, start, end)
    points = arrowhead_polygon(np.array(start.toTuple()), np.array(end.toTuple()), length, width)
    polygon = QPolygonF([QPointF(x, y) for x, y in points])
    head = QPainterPath()
    head.addPolygon(polygon)
    head.closeSubpath()
    shape = head
    if len(points) == 3:
        base = QPointF(*((points[1] + points[2]) / 2))
        shape = head.united(_draw_line(painter, start, base))
    painter.fillPath(head, painter.pen().brush())
    return shape
