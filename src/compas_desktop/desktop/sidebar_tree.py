"""Draw sidebar tree disclosure controls from the Viewer palette."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from PySide6.QtWidgets import QTreeWidget

if TYPE_CHECKING:
    from PySide6.QtCore import QModelIndex
    from PySide6.QtCore import QPersistentModelIndex
    from PySide6.QtCore import QRect


class SidebarTree(QTreeWidget):
    """Draw matching group disclosure chevrons in the sidebar trees.

    Examples
    --------
    In a running Qt application, use the tree for a hierarchy such as scene groups.

    >>> tree = SidebarTree()  # doctest: +SKIP

    """

    def drawBranches(self, painter: QPainter, rect: "QRect", index: "QModelIndex | QPersistentModelIndex") -> None:
        """Draw an expanded or collapsed chevron in Qt's existing branch area.

        Parameters
        ----------
        painter
            The painter supplied by Qt.
        rect
            The indentation area beside the row.
        index
            The model index for the row.

        Examples
        --------
        Qt repaints the branch when a group is collapsed or selected.

        >>> tree.topLevelItem(0).setExpanded(False)  # doctest: +SKIP

        """
        if not self.model().hasChildren(index):
            return
        palette = self.palette()
        selected = self.selectionModel().isSelected(index)
        foreground = palette.highlightedText() if selected else palette.text()
        right_to_left = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        half_indent = self.indentation() / 2
        x = rect.left() + half_indent if right_to_left else rect.right() + 1 - half_indent
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(foreground, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.translate(x, rect.y() + rect.height() / 2)
        if self.isExpanded(index):
            painter.rotate(90)
        elif right_to_left:
            painter.rotate(180)
        painter.drawPolyline(QPolygonF([QPointF(-2.25, -4), QPointF(2.25, 0), QPointF(-2.25, 4)]))
        painter.restore()
