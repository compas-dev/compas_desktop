"""Show the key-value attributes of a picked graph node."""

from collections.abc import Hashable
from collections.abc import Mapping
from pprint import pformat

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox
from PySide6.QtWidgets import QHeaderView
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QTableWidget
from PySide6.QtWidgets import QTableWidgetItem
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget


def show_node_attributes(parent: QWidget, graph_name: str, node_key: Hashable, attributes: Mapping[str, object]) -> None:
    """Open a read-only table of the node's current attributes.

    Parameters
    ----------
    parent
        The window that owns the dialog.
    graph_name
        The graph occurrence name used in the dialog title.
    node_key
        The key of the inspected graph node.
    attributes
        Attribute names and values, including inherited values supplied by Core.

    Examples
    --------
    In a running Viewer, show the attributes of a graph node.

    >>> show_node_attributes(viewer.window, "Network", "inlet", {"capacity": 12})  # doctest: +SKIP

    """
    dialog = QDialog(parent)
    dialog.setObjectName("graphNodeAttributes")
    title = f"{graph_name} · Node {node_key!r}"
    dialog.setWindowTitle(title)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.resize(520, 340)
    layout = QVBoxLayout(dialog)
    heading = QLabel(title, dialog)
    heading.setTextFormat(Qt.TextFormat.PlainText)
    heading.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    layout.addWidget(heading)

    table = QTableWidget(len(attributes), 2, dialog)
    table.setHorizontalHeaderLabels(["Attribute", "Value"])
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setAlternatingRowColors(True)
    table.verticalHeader().hide()
    table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    for row, (name, value) in enumerate(sorted(attributes.items())):
        table.setItem(row, 0, QTableWidgetItem(name))
        table.setItem(row, 1, QTableWidgetItem(value if isinstance(value, str) else pformat(value, compact=True, sort_dicts=False)))
    layout.addWidget(table)

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, dialog)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.open()
