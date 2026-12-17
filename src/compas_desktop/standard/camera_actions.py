"""Stock controls for camera positioning and saved views."""

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox
from PySide6.QtWidgets import QDoubleSpinBox
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QListWidget
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QVBoxLayout

from ..extensions import Action
from ..extensions import ExtensionRegistry
from .dialogs import dialog_buttons

if TYPE_CHECKING:
    from ..viewer import Viewer


def register_camera_actions(registry: ExtensionRegistry) -> tuple[str, str]:
    """Register the position and saved-view dialogs for a Viewer layout.

    Parameters
    ----------
    registry
        The registry that receives the actions.

    Returns
    -------
    tuple[str, str]
        The position and saved-views action IDs in menu order.

    Examples
    --------
    >>> register_camera_actions(ExtensionRegistry())
    ('viewer.camera_position', 'viewer.saved_views')

    """
    registry.add_action(Action("viewer.camera_position", "Set Camera Position…", _set_position))
    registry.add_action(Action("viewer.saved_views", "Saved Views…", _manage_views))
    return "viewer.camera_position", "viewer.saved_views"


def _set_position(viewer: "Viewer") -> None:
    """Edit the perspective camera eye and target in scene units.

    Parameters
    ----------
    viewer
        The Viewer whose camera is being positioned.

    Examples
    --------
    >>> viewer.run_action("viewer.camera_position")  # doctest: +SKIP

    """
    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Set Camera Position")
    form = QFormLayout(dialog)
    current = viewer.camera_settings
    originals: dict[QDoubleSpinBox, tuple[float, float]] = {}

    def add_coordinates(label: str, key: str, values: tuple[float, float, float]) -> list[QDoubleSpinBox]:
        """Add one XYZ input group with the requested initial coordinates.

        Parameters
        ----------
        label
            The visible title of the group.
        key
            The object-name prefix for its fields.
        values
            The initial world-space coordinates.

        Returns
        -------
        list[QDoubleSpinBox]
            The X, Y, and Z input fields.

        Examples
        --------
        >>> fields = add_coordinates("Target", "target", (0, 0, 0))  # doctest: +SKIP

        """
        group = QGroupBox(label)
        row = QHBoxLayout(group)
        fields = []
        for axis, coordinate in zip("XYZ", values, strict=True):
            field = QDoubleSpinBox()
            field.setObjectName(f"camera.{key}_{axis.lower()}")
            field.setAccessibleName(f"{key.title()} {axis}")
            field.setDecimals(9)
            limit = max(1e12, abs(coordinate))
            field.setRange(-limit, limit)
            field.setPrefix(f"{axis} ")
            field.setValue(coordinate)
            originals[field] = (coordinate, field.value())
            row.addWidget(field)
            fields.append(field)
        form.addRow(group)
        return fields

    eye = add_coordinates("Position (scene units)", "position", current.position)
    target = add_coordinates("Target (scene units)", "target", current.target)
    notice = QLabel()
    notice.setWordWrap(True)
    form.addRow(notice)
    buttons = dialog_buttons(dialog)
    form.addRow(buttons)
    accept = buttons.button(QDialogButtonBox.StandardButton.Ok)

    def read(fields: list[QDoubleSpinBox]) -> tuple[float, float, float]:
        """Read XYZ values while preserving unchanged coordinates at full precision.

        Parameters
        ----------
        fields
            The three coordinate controls.

        Returns
        -------
        tuple[float, float, float]
            The edited world-space coordinates.

        Examples
        --------
        >>> position = read(eye)  # doctest: +SKIP

        """
        x, y, z = (originals[field][0] if field.value() == originals[field][1] else field.value() for field in fields)
        return x, y, z

    def update_validity() -> None:
        """Show a message and disable OK when the camera pose is invalid.

        Examples
        --------
        >>> eye[0].valueChanged.connect(update_validity)  # doctest: +SKIP

        """
        message = ""
        try:
            current.with_position(read(eye), read(target))
        except ValueError as error:
            message = str(error)
        notice.setText(message)
        notice.setVisible(bool(message))
        accept.setEnabled(not message)

    for field in (*eye, *target):
        field.valueChanged.connect(update_validity)
    update_validity()
    if dialog.exec() == QDialog.DialogCode.Accepted:
        viewer.set_camera_position(read(eye), read(target))


def _manage_views(viewer: "Viewer") -> None:
    """Save the current camera and restore or remove named views.

    Parameters
    ----------
    viewer
        The Viewer whose working document owns the bookmarks.

    Examples
    --------
    >>> viewer.run_action("viewer.saved_views")  # doctest: +SKIP

    """
    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Saved Views")
    layout = QVBoxLayout(dialog)
    views = QListWidget()
    views.setObjectName("savedViews.list")
    views.setAccessibleName("Saved views")
    layout.addWidget(views)

    save_row = QHBoxLayout()
    name = QLineEdit()
    name.setObjectName("savedViews.name")
    name.setAccessibleName("View name")
    name.setPlaceholderText("View name")
    save = QPushButton("Save Current View")
    save.setObjectName("savedViews.save")
    save_row.addWidget(name, 1)
    save_row.addWidget(save)
    layout.addLayout(save_row)

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    restore = buttons.addButton("Restore", QDialogButtonBox.ButtonRole.AcceptRole)
    restore.setObjectName("savedViews.restore")
    remove = buttons.addButton("Remove", QDialogButtonBox.ButtonRole.DestructiveRole)
    remove.setObjectName("savedViews.remove")
    for button in (restore, remove, buttons.button(QDialogButtonBox.StandardButton.Close)):
        button.setAutoDefault(False)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    save.setDefault(True)

    def refresh(selected: str | None = None) -> None:
        """Reload the list and highlight the requested entry if it exists.

        Parameters
        ----------
        selected
            The name to highlight after an edit.

        Examples
        --------
        >>> refresh("Overview")  # doctest: +SKIP

        """
        names = list(viewer.saved_views)
        views.clear()
        views.addItems(names)
        views.setCurrentRow(names.index(selected) if selected in names else 0)
        restore.setEnabled(bool(names))
        remove.setEnabled(bool(names))

    def save_current() -> None:
        """Store the current camera under the entered name.

        Examples
        --------
        >>> name.setText("Overview")  # doctest: +SKIP
        >>> save_current()  # doctest: +SKIP

        """
        key = name.text().strip()
        if not key:
            return
        if key in viewer.saved_views and viewer.saved_views[key] != viewer.camera_settings:
            if QMessageBox.question(dialog, "Replace Saved View", f"Replace the saved view “{key}” with the current camera?") != QMessageBox.StandardButton.Yes:
                return
        viewer.save_view(key)
        refresh(key)
        name.clear()

    def restore_selected() -> None:
        """Apply the selected camera and close the dialog.

        Examples
        --------
        >>> views.setCurrentRow(0)  # doctest: +SKIP
        >>> restore_selected()  # doctest: +SKIP

        """
        if item := views.currentItem():
            viewer.restore_view(item.text())
            dialog.accept()

    def remove_selected() -> None:
        """Remove the selected view through the document editor.

        Examples
        --------
        >>> views.setCurrentRow(0)  # doctest: +SKIP
        >>> remove_selected()  # doctest: +SKIP

        """
        if item := views.currentItem():
            viewer.remove_saved_view(item.text())
            refresh()

    save.setEnabled(False)
    save.clicked.connect(save_current)
    name.textChanged.connect(lambda text: save.setEnabled(bool(text.strip())))
    restore.clicked.connect(restore_selected)
    views.itemDoubleClicked.connect(restore_selected)
    remove.clicked.connect(remove_selected)
    refresh()
    name.setFocus()
    dialog.exec()
