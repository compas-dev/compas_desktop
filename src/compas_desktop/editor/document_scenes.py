"""Undoable creation and activation of scenes in a document."""

from dataclasses import dataclass
from dataclasses import field
from typing import TYPE_CHECKING

from .scene_document import DocumentChange

if TYPE_CHECKING:
    from uuid import UUID

    from compas.scene import Scene

    from .scene_document import SceneDocument


@dataclass(frozen=True, slots=True)
class ActivateScene:
    """Make an existing scene active on the document history timeline.

    Parameters
    ----------
    guid
        The GUID of a scene in the document.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene("Survey"))
    >>> ActivateScene(document.scene.guid).apply(document) is None
    True

    """

    guid: "UUID"
    change: DocumentChange = field(default=DocumentChange.ACTIVE_SCENE, init=False, repr=False)

    def apply(self, document: "SceneDocument") -> "ActivateScene | None":
        """Switch scenes and retain the previous active scene for undo.

        Parameters
        ----------
        document
            The document containing both scenes.

        Returns
        -------
        ActivateScene | None
            The inverse edit when the active scene changed.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import SceneDocument
        >>> survey = Scene("Survey")
        >>> document = SceneDocument(survey)
        >>> inspection = Scene("Inspection")
        >>> document._add_scene(inspection)
        >>> ActivateScene(inspection.guid).apply(document).guid == survey.guid
        True

        """
        previous = document.scene.guid
        if self.guid == previous:
            return None
        document._activate_scene(self.guid)
        return ActivateScene(previous)


@dataclass(frozen=True, slots=True)
class AddScene:
    """Add and activate a scene over the document's shared item store.

    Parameters
    ----------
    scene
        The new Core scene. Its GUID stays the same on redo.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene("Survey"))
    >>> _ = AddScene(Scene("Inspection")).apply(document)
    >>> document.scene.name
    'Inspection'

    """

    scene: "Scene"
    change: DocumentChange = field(default=DocumentChange.ACTIVE_SCENE, init=False, repr=False)

    def apply(self, document: "SceneDocument") -> "_RemoveAddedScene":
        """Register the new scene and make it active in one edit.

        Parameters
        ----------
        document
            The document whose item store will be shared.

        Returns
        -------
        _RemoveAddedScene
            The edit that removes the scene and restores the previous one.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import SceneDocument
        >>> document = SceneDocument(Scene("Survey"))
        >>> _ = AddScene(Scene("Inspection")).apply(document).apply(document)
        >>> document.scene.name
        'Survey'

        """
        previous = document.scene.guid
        document._add_scene(self.scene)
        document._activate_scene(self.scene.guid)
        return _RemoveAddedScene(self.scene.guid, previous)


@dataclass(frozen=True, slots=True)
class _RemoveAddedScene:
    """Reverse scene creation after any subsequent edits have been undone.

    Parameters
    ----------
    guid
        The GUID of the scene created by the original edit.
    previous
        The GUID of the scene that was active before creation.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene("Survey"))
    >>> undo = AddScene(Scene("Inspection")).apply(document)
    >>> undo.previous != undo.guid
    True

    """

    guid: "UUID"
    previous: "UUID"
    change: DocumentChange = field(default=DocumentChange.ACTIVE_SCENE, init=False, repr=False)

    def apply(self, document: "SceneDocument") -> AddScene:
        """Remove the added scene and restore the previous scene.

        Parameters
        ----------
        document
            The document containing both scenes.

        Returns
        -------
        AddScene
            The redo edit with the same Core scene GUID.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import SceneDocument
        >>> document = SceneDocument(Scene("Survey"))
        >>> inspection = Scene("Inspection")
        >>> redo = AddScene(inspection).apply(document).apply(document)
        >>> redo.scene is inspection
        True

        """
        scene = document.scenes[self.guid]
        document._activate_scene(self.previous)
        del document._scenes[self.guid]
        return AddScene(scene)
