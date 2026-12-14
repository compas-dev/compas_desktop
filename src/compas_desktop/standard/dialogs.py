"""Shared controls for the stock popup dialogs."""

from PySide6.QtGui import QColor
from PySide6.QtGui import QIcon
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox


def dialog_buttons(dialog: QDialog) -> QDialogButtonBox:
    """Create the standard OK and Cancel buttons wired to the dialog.

    Parameters
    ----------
    dialog
        The dialog that owns the OK and Cancel buttons.

    Returns
    -------
    QDialogButtonBox
        The button box connected to the dialog's accept and reject slots.

    Examples
    --------
    >>> form.addRow(dialog_buttons(dialog))  # doctest: +SKIP

    """
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


def color_swatch(color: QColor, second: QColor | None = None) -> QIcon:
    """Make a square icon, split when the selection has mixed colors.

    Parameters
    ----------
    color
        The primary swatch color.
    second
        The second color for a split swatch, if supplied.

    Returns
    -------
    QIcon
        The square icon showing one color or a split between two colors.

    Examples
    --------
    >>> button.setIcon(color_swatch(QColor("red"), QColor("blue")))  # doctest: +SKIP

    """
    swatch = QPixmap(16, 16)
    swatch.fill(color)
    if second is not None:
        painter = QPainter(swatch)
        painter.fillRect(8, 0, 8, 16, second)
        painter.end()
    return QIcon(swatch)
