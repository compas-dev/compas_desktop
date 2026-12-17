"""Undoable updates to the document's saved camera settings."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .scene_document import DocumentChange

if TYPE_CHECKING:
    from ..interaction import CameraSettings
    from .scene_document import SceneDocument


@dataclass(frozen=True, slots=True)
class SetSavedView:
    """Save, replace, or remove a named camera view.

    Parameters
    ----------
    name
        The name of the view to update.
    settings
        The settings to save, or None to remove the entry.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> from compas_desktop import SceneDocument
    >>> from compas_desktop.interaction import Camera
    >>> document = SceneDocument(Scene())
    >>> undo = SetSavedView("Overview", Camera().settings).apply(document)
    >>> tuple(document.saved_views)
    ('Overview',)

    """

    name: str
    settings: "CameraSettings | None"
    change = DocumentChange.SAVED_VIEWS

    def apply(self, document: "SceneDocument") -> "SetSavedView | None":
        """Update the bookmark and capture its previous value for Undo.

        Parameters
        ----------
        document
            The working document whose saved views are being edited.

        Returns
        -------
        SetSavedView | None
            The inverse command, or None if the saved views did not change.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop import SceneDocument
        >>> SetSavedView("Overview", None).apply(SceneDocument(Scene())) is None
        True

        """
        name = self.name.strip()
        if not name:
            raise ValueError("Enter a name for the saved view.")
        views = document._saved_views
        previous = views.get(name)
        if previous == self.settings:
            return None
        if self.settings is None:
            del views[name]
        else:
            views[name] = self.settings
        return SetSavedView(name, previous)
