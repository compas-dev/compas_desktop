"""Remove scene branches and restore their original placements on undo."""

from dataclasses import dataclass
from dataclasses import field
from typing import TYPE_CHECKING
from typing import ClassVar
from uuid import UUID

from .scene_document import DocumentChange
from .scene_document import SceneDocument

if TYPE_CHECKING:
    from compas.scene import Scene
    from compas.scene import SceneObject


@dataclass(frozen=True, slots=True)
class DeleteObjects:
    """Remove the selected non-root objects and their descendants as one edit.

    Parameters
    ----------
    guids
        The scene occurrence identifiers.
    _introduced_items
        Items to release when this command reverses an insertion that originally added them.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> from compas_desktop.editor import DocumentEditor
    >>> scene = Scene(context="ViewerPrototype")
    >>> group = scene.add_group("Assembly")
    >>> editor = DocumentEditor(SceneDocument(scene))
    >>> editor.execute(DeleteObjects((group.guid,)))
    True
    >>> scene.objects
    []
    >>> editor.undo()
    True
    >>> scene.objects[0] is group
    True

    """

    guids: tuple[UUID, ...]
    _introduced_items: tuple[UUID, ...] = field(default=(), kw_only=True, repr=False)
    history_label: ClassVar[str] = "Delete objects"

    @property
    def change(self) -> DocumentChange:
        """Deleting objects changes both the scene hierarchy and drawing.

        Returns
        -------
        DocumentChange
            Deleting objects changes both the scene hierarchy and drawing.

        Examples
        --------
        >>> from uuid import uuid4
        >>> command = DeleteObjects((uuid4(),))
        >>> command.change is DocumentChange.SCENE
        True

        """
        return DocumentChange.SCENE

    def apply(self, document: SceneDocument) -> "_RestoreObjects | None":
        """Detach selected branches and release data only when undoing its introduction.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        _RestoreObjects | None
            The command that restores the removed objects, or None if no objects were removed.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> group = scene.add_group("Assembly")
        >>> document = SceneDocument(scene)
        >>> restore = DeleteObjects((group.guid,)).apply(document)
        >>> scene.objects
        []

        """
        scene = document.scene
        selected = set(self.guids)
        removed: dict[UUID, _Placement] = {}
        roots = []
        for node in scene.nodes:
            parent = node.parent
            if parent is None:
                continue
            guid = node.object_guid
            parent_removed = parent.object_guid in removed
            if guid in selected or parent_removed:
                obj = scene.object(guid)
                removed[guid] = (obj, parent.object_guid, parent.children.index(node))
                if not parent_removed:
                    roots.append(obj)

        if not roots:
            return None

        inverse = _RestoreObjects(tuple(roots), tuple(removed.values()), self._introduced_items)
        try:
            for root in roots:
                scene.remove(root)
        except Exception:
            inverse.restore(scene)
            raise
        document._discard_unreferenced_items(self._introduced_items)
        return inverse


type _Placement = tuple["SceneObject", UUID, int]


@dataclass(frozen=True, slots=True)
class _RestoreObjects:
    """Reattach deleted branches using their original objects and placements.

    Parameters
    ----------
    roots
        The top-level occurrences removed by the delete command.
    placements
        The detached occurrences with their original parent GUIDs and sibling indices.
    introduced_items
        The data originally introduced with the restored occurrences.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> scene = Scene(context="ViewerPrototype")
    >>> group = scene.add_group("Assembly")
    >>> document = SceneDocument(scene)
    >>> restore = DeleteObjects((group.guid,)).apply(document)
    >>> _ = restore.apply(document)
    >>> scene.objects[0] is group
    True

    """

    roots: tuple["SceneObject", ...]
    placements: tuple[_Placement, ...]
    introduced_items: tuple[UUID, ...]

    @property
    def change(self) -> DocumentChange:
        """Restoring objects changes both the scene hierarchy and drawing.

        Returns
        -------
        DocumentChange
            Restoring objects changes both the scene hierarchy and drawing.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> group = scene.add_group("Assembly")
        >>> document = SceneDocument(scene)
        >>> inverse = DeleteObjects((group.guid,)).apply(document)
        >>> inverse.change is DocumentChange.SCENE
        True

        """
        return DocumentChange.SCENE

    def apply(self, document: SceneDocument) -> DeleteObjects:
        """Restore occurrences and preserve the data lifetime for the inverse edit.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        DeleteObjects
            The delete command that reverses the restoration.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> group = scene.add_group("Assembly")
        >>> document = SceneDocument(scene)
        >>> inverse = DeleteObjects((group.guid,)).apply(document)
        >>> redo = inverse.apply(document)
        >>> scene.objects[0] is group
        True

        """
        scene = document.scene
        items = document.item_store
        introduced = tuple(guid for guid in self.introduced_items if guid not in items)
        try:
            self.restore(scene)
        except Exception:
            for root in self.roots:
                if root.scene is scene:
                    scene.remove(root)
            document._discard_unreferenced_items(introduced)
            raise
        return DeleteObjects(tuple(root.guid for root in self.roots), _introduced_items=introduced)

    def restore(self, scene: "Scene") -> None:
        """Restore detached objects in parent-first sibling order.

        Parameters
        ----------
        scene
            The Core scene.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> group = scene.add_group("Assembly")
        >>> document = SceneDocument(scene)
        >>> inverse = DeleteObjects((group.guid,)).apply(document)
        >>> inverse.restore(document.scene)
        >>> scene.objects[0] is group
        True

        """
        for obj, parent, index in self.placements:
            if obj.scene is None:
                scene.add_object(obj, parent=scene.node(parent), index=index)
