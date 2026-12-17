"""Browse and run the actions registered for the current Viewer."""

from collections import defaultdict
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox
from PySide6.QtWidgets import QHeaderView
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QTableWidget
from PySide6.QtWidgets import QTableWidgetItem
from PySide6.QtWidgets import QVBoxLayout

from ..desktop.theme import button_style
from ..desktop.theme import settings_field_style
from ..desktop.theme import table_style
from ..desktop.theme import window_palette
from ..extensions import Menu

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ..extensions import Action
    from ..extensions import ExtensionRegistry
    from ..viewer import Viewer


ACTION_OVERVIEW_ID = "viewer.action_overview"


def show_action_overview(viewer: "Viewer", *, registry: "ExtensionRegistry") -> None:
    """Open the searchable action list and run the chosen action after it closes.

    Parameters
    ----------
    viewer
        The Viewer receiving the selected action.
    registry
        The complete action registry for this Viewer, including extension actions.

    Examples
    --------
    In the stock UI, open Help and choose All Actions.

    >>> viewer.run_action("viewer.action_overview")  # doctest: +SKIP

    """
    layout = registry.resolve_layout()
    mounted = frozenset(layout.action_ids())
    locations: dict[str, list[str]] = defaultdict(list)
    for menu in layout.menus:
        for action_id, path in _menu_locations(menu):
            locations[action_id].append(path)
    for action_id in layout.toolbar:
        locations[action_id].append("Toolbar")

    actions = sorted(registry.actions.values(), key=lambda action: action.title.casefold())
    searchable: list[str] = []
    status_cells: list[QTableWidgetItem] = []
    theme = viewer.viewport_base_theme
    dialog = QDialog(viewer.window)
    dialog.setObjectName("viewerActionOverview")
    dialog.setWindowTitle("All Actions")
    dialog.resize(780, 470)
    dialog.setPalette(window_palette(theme))
    dialog.setAutoFillBackground(True)
    dialog.setStyleSheet(settings_field_style(theme) + table_style(theme) + button_style(theme))
    content = QVBoxLayout(dialog)

    search = QLineEdit()
    search.setAccessibleName("Search actions")
    search.setPlaceholderText("Search actions, menus, or shortcuts")
    search.setClearButtonEnabled(True)
    content.addWidget(search)

    table = QTableWidget(len(actions), 4)
    table.setAccessibleName("Viewer actions")
    table.setHorizontalHeaderLabels(("Action", "Location", "Shortcut", "Status"))
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().hide()
    header = table.horizontalHeader()
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
    content.addWidget(table)

    empty = QLabel("No actions match your search.")
    empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
    content.addWidget(empty, stretch=1)
    buttons = QDialogButtonBox()
    close = buttons.addButton(QDialogButtonBox.StandardButton.Close)
    close.setAutoDefault(False)
    run = buttons.addButton("Run", QDialogButtonBox.ButtonRole.AcceptRole)
    run.setDefault(True)
    content.addWidget(buttons)
    selected_id: str | None = None

    def status(action: "Action") -> str:
        """Describe an action that cannot be launched from the current overview.

        Parameters
        ----------
        action
            The action to evaluate against the active Viewer.

        Returns
        -------
        str
            The current status, or an empty string when the action can run.

        Examples
        --------
        >>> status(registry.actions["viewer.action_overview"])  # doctest: +SKIP
        'Open'

        """
        if action.id == ACTION_OVERVIEW_ID:
            return "Open"
        return "Unavailable" if action.enabled is not None and not action.enabled(viewer) else ""

    for row, action in enumerate(actions):
        location = " · ".join(locations[action.id]) or "Action overview"
        portable = action.shortcut if action.id in mounted and action.shortcut else ""
        shortcut = QKeySequence(portable, QKeySequence.SequenceFormat.PortableText).toString(QKeySequence.SequenceFormat.NativeText)
        cells = tuple(QTableWidgetItem(value) for value in (action.title, location, shortcut, status(action)))
        cells[0].setData(Qt.ItemDataRole.UserRole, action.id)
        status_cells.append(cells[3])
        for column, cell in enumerate(cells):
            cell.setToolTip(cell.text())
            table.setItem(row, column, cell)
        searchable.append(" ".join((action.title, action.id, location, shortcut, portable)).casefold())

    def update_run() -> None:
        """Match the Run button to the availability of the visible current row.

        Examples
        --------
        >>> update_run()  # doctest: +SKIP

        """
        row = table.currentRow()
        run.setEnabled(row >= 0 and not table.isRowHidden(row) and not status_cells[row].text())

    def filter_actions(query: str) -> None:
        """Find actions whose searchable fields contain every search term.

        Parameters
        ----------
        query
            The text currently in the search field.

        Examples
        --------
        >>> filter_actions("cutting planes export")  # doctest: +SKIP

        """
        terms = query.casefold().split()
        matches = []
        for row, text in enumerate(searchable):
            visible = all(term in text for term in terms)
            table.setRowHidden(row, not visible)
            if visible:
                matches.append(row)
        first = next((row for row in matches if not status_cells[row].text()), matches[0] if matches else -1)
        table.setCurrentCell(first, 0)
        table.setVisible(bool(matches))
        empty.setVisible(not matches)
        update_run()

    def accept_action() -> None:
        """Accept the current row only when the action can still run.

        Examples
        --------
        >>> accept_action()  # doctest: +SKIP

        """
        nonlocal selected_id
        row = table.currentRow()
        if row < 0 or table.isRowHidden(row):
            return
        action = actions[row]
        current = status(action)
        status_cells[row].setText(current)
        update_run()
        if not current:
            selected_id = action.id
            dialog.accept()

    search.textChanged.connect(filter_actions)
    search.returnPressed.connect(accept_action)
    table.currentCellChanged.connect(update_run)
    table.cellDoubleClicked.connect(accept_action)
    buttons.accepted.connect(accept_action)
    buttons.rejected.connect(dialog.reject)
    filter_actions("")
    search.setFocus()
    try:
        if dialog.exec() == QDialog.DialogCode.Accepted and selected_id is not None:
            viewer.run_action(selected_id)
    finally:
        dialog.deleteLater()


def _menu_locations(menu: Menu, parents: tuple[str, ...] = ()) -> "Iterator[tuple[str, str]]":
    """Yield each action ID and its location in a nested menu.

    Parameters
    ----------
    menu
        The current menu definition.
    parents
        The labels of the containing menus, from the menu bar inwards.

    Returns
    -------
    Iterator[tuple[str, str]]
        Action IDs paired with their visible menu paths.

    Examples
    --------
    >>> view = Menu("View", (Menu("Cutting Planes", ("viewer.add_clip_plane",)),))
    >>> list(_menu_locations(view))
    [('viewer.add_clip_plane', 'View › Cutting Planes')]

    """
    path = (*parents, menu.title)
    location = " › ".join(path)
    for entry in menu.actions:
        if isinstance(entry, Menu):
            yield from _menu_locations(entry, path)
        elif entry is not None:
            yield entry, location
