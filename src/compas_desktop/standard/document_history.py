"""Show the working document's edit timeline."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QListWidget
from PySide6.QtWidgets import QVBoxLayout

if TYPE_CHECKING:
    from ..viewer import Viewer


def show_document_history(viewer: "Viewer") -> None:
    """Display the current edit history and let the user jump to any position.

    Parameters
    ----------
    viewer
        The Viewer that owns the working document.

    Examples
    --------
    >>> viewer.run_action("viewer.document_history")  # doctest: +SKIP

    """
    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Document History")
    dialog.resize(420, 300)
    layout = QVBoxLayout(dialog)
    history = QListWidget()
    history.setAccessibleName("Document edit timeline")
    history.setWordWrap(True)
    history.setTextElideMode(Qt.TextElideMode.ElideNone)
    layout.addWidget(history)
    error = QLabel()
    error.setWordWrap(True)
    error.setTextFormat(Qt.TextFormat.PlainText)
    error.hide()
    layout.addWidget(error)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    go = buttons.addButton("Go to State", QDialogButtonBox.ButtonRole.ActionRole)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)

    def refresh() -> None:
        """Show the active timeline and mark the current and saved positions.

        Examples
        --------
        Refresh the rows after the Viewer changes the document position.

        >>> refresh()  # doctest: +SKIP

        """
        editor = viewer.editor
        error.hide()
        current = editor.history_position
        saved = editor.saved_history_position if viewer.document_path is not None else None
        labels = ("Start of history", *(entry.label for entry in editor.history))
        history.clear()
        for position, label in enumerate(labels):
            tags = []
            if position == current:
                tags.append("Current")
            if position == saved:
                tags.append("Saved")
            history.addItem(f"{label}  ({', '.join(tags)})" if tags else label)
        history.setCurrentRow(current)

    def seek() -> None:
        """Replay edits up to the selected row and show the resulting position.

        Examples
        --------
        >>> history.setCurrentRow(0)  # doctest: +SKIP
        >>> go.click()  # doctest: +SKIP

        """
        position = history.currentRow()
        if position < 0:
            return
        try:
            viewer.editor.seek(position)
        except Exception as exc:
            error.setText(str(exc))
            error.show()

    history.currentRowChanged.connect(lambda row: go.setEnabled(row >= 0 and row != viewer.editor.history_position))
    go.clicked.connect(seek)
    refresh()
    viewer.scene_refreshed.connect(refresh)
    try:
        dialog.exec()
    finally:
        viewer.scene_refreshed.disconnect(refresh)
        dialog.deleteLater()
