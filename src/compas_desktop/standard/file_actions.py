"""Working-document actions for the default Viewer extension."""

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QMessageBox

from ..assets import icon_resource
from ..extensions import Action
from ..extensions import ExtensionRegistry

if TYPE_CHECKING:
    from ..viewer import Viewer


def register_file_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register the default File menu actions and return their IDs.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    tuple[str, ...]
        The action IDs in File menu order.

    Examples
    --------
    >>> from compas_desktop.extensions import Menu
    >>> registry = ExtensionRegistry()
    >>> file_menu = Menu("File", register_file_actions(registry))
    >>> next(file_menu.action_ids())
    'viewer.new'

    """
    actions = (
        Action("viewer.new", "New Document", _new_document, icon_resource("new")),
        Action("viewer.open", "Open Document…", _open_document, icon_resource("open")),
        Action("viewer.save", "Save Document", _save_document, icon_resource("save")),
        Action("viewer.save_as", "Save Document As…", _save_document_as, icon_resource("save")),
        Action("viewer.screenshot", "Save Screenshot…", _save_screenshot),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _new_document(viewer: "Viewer") -> None:
    """Start an untitled document after resolving pending edits.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.new")  # doctest: +SKIP

    """
    if _can_replace_document(viewer):
        viewer.new_document()


def _open_document(viewer: "Viewer") -> None:
    """Open a document chosen in a file dialog.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.open")  # doctest: +SKIP

    """
    filename, _ = QFileDialog.getOpenFileName(viewer.window, "Open Document", filter=_file_filter(viewer))
    if filename and _can_replace_document(viewer):
        try:
            viewer.open_document(Path(filename))
        except (OSError, TypeError, ValueError, KeyError) as error:
            QMessageBox.critical(viewer.window, "Could not open document", str(error))


def _save_document(viewer: "Viewer") -> bool:
    """Save the working document, asking for a path when it is untitled.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Returns
    -------
    bool
        Whether the document was saved.

    Examples
    --------
    >>> viewer.run_action("viewer.save")  # doctest: +SKIP

    """
    if viewer.document_path is None:
        return _save_document_as(viewer)
    return _write_document(viewer)


def _save_document_as(viewer: "Viewer") -> bool:
    """Prompt for a destination and save the working document there.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Returns
    -------
    bool
        Whether the user chose a path and the document was written.

    Examples
    --------
    >>> viewer.run_action("viewer.save_as")  # doctest: +SKIP

    """
    dialog = QFileDialog(viewer.window, "Save Document As")
    dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialog.setNameFilter(_file_filter(viewer))
    dialog.setDefaultSuffix(viewer.store.suffix.removeprefix("."))
    if viewer.document_path is not None:
        dialog.selectFile(str(viewer.document_path))
    return bool(dialog.exec()) and _write_document(viewer, Path(dialog.selectedFiles()[0]))


def _save_screenshot(viewer: "Viewer") -> None:
    """Prompt for a PNG destination and save the current viewport.

    Parameters
    ----------
    viewer
        The Viewer whose viewport will be captured.

    Examples
    --------
    >>> viewer.run_action("viewer.screenshot")  # doctest: +SKIP

    """
    dialog = QFileDialog(viewer.window, "Save Screenshot")
    dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialog.setNameFilter("PNG images (*.png)")
    dialog.setDefaultSuffix("png")
    dialog.selectFile("screenshot.png")
    if dialog.exec() and (paths := dialog.selectedFiles()):
        try:
            viewer.save_screenshot(Path(paths[0]))
        except (OSError, RuntimeError, ValueError) as error:
            QMessageBox.critical(viewer.window, "Could not save screenshot", str(error))


def _write_document(viewer: "Viewer", path: Path | None = None) -> bool:
    """Write the document and report errors in the window.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.
    path
        The filesystem path used by the operation.

    Returns
    -------
    bool
        Whether the save succeeded.

    Examples
    --------
    >>> written = _write_document(viewer, Path("survey.compasscene"))  # doctest: +SKIP

    """
    try:
        viewer.save_document(path)
    except (OSError, TypeError, ValueError, KeyError) as error:
        QMessageBox.critical(viewer.window, "Could not save document", str(error))
        return False
    return True


def _can_replace_document(viewer: "Viewer") -> bool:
    """Ask how to handle unsaved changes before replacing the working document.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Returns
    -------
    bool
        Whether the current document may be replaced.

    Examples
    --------
    >>> if _can_replace_document(viewer):  # doctest: +SKIP
    ...     viewer.new_document()

    """
    if not viewer.has_unsaved_changes:
        return True

    buttons = QMessageBox.StandardButton
    decision = QMessageBox.question(
        viewer.window,
        "Unsaved Changes",
        "Save changes before replacing the current document?",
        buttons.Save | buttons.Discard | buttons.Cancel,
        buttons.Save,
    )
    return decision == buttons.Discard or (decision == buttons.Save and _save_document(viewer))


def _file_filter(viewer: "Viewer") -> str:
    """Build the Qt file filter from the active document store.

    Parameters
    ----------
    viewer
        The Viewer whose document store supplies the file suffix.

    Returns
    -------
    str
        The file picker filter for the active document format.

    Examples
    --------
    >>> file_filter = _file_filter(viewer)  # doctest: +SKIP

    """
    return f"Scene documents (*{viewer.store.suffix})"
