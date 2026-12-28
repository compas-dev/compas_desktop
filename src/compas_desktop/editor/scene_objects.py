"""Undoable insertion and rearrangement of Core scene occurrences."""

from collections.abc import Callable
from collections.abc import Iterable
from dataclasses import dataclass
from dataclasses import field
from operator import attrgetter
from typing import TYPE_CHECKING
from typing import ClassVar
from uuid import UUID

from compas.scene import Scene

from .delete_objects import DeleteObjects
from .scene_document import DocumentChange
from .scene_document import SceneDocument

if TYPE_CHECKING:
    from compas.scene import SceneObject


def selected_roots(scene: Scene, guids: Iterable[UUID]) -> tuple["SceneObject", ...]:
    """Return the selected branches in tree order, each included once.

    Parameters
    ----------
    scene
        The Core scene containing the selected objects.
    guids
        The selected occurrence identifiers.

    Returns
    -------
    tuple[SceneObject, ...]
        Selected occurrences with no selected ancestor, excluding the scene root.

    Examples
    --------
    >>> scene = Scene()
    >>> group = scene.add_group("Assembly")
    >>> child = scene.add_group("Detail", parent=group)
    >>> selected_roots(scene, (child.guid, group.guid)) == (group,)
    True

    """
    selected = (set(guids) & scene.object_store.keys()) - {scene.root.guid}
    return tuple(obj for obj in scene.objects if obj.guid in selected and not any(parent.guid in selected for parent in obj.ancestors))


@dataclass(frozen=True, slots=True)
class InsertObjects:
    """Append detached occurrences to a scene as a single edit.

    Parameters
    ----------
    objects
        Detached roots to append with their generated children.
    parent
        The destination parent GUID, or None for the scene root.
    validate
        Optional validation of the attached occurrences before committing the edit.

    Examples
    --------
    >>> from compas.scene import Group
    >>> document = SceneDocument(Scene())
    >>> _ = InsertObjects((Group("Assembly"),)).apply(document)
    >>> document.scene.objects[0].name
    'Assembly'

    """

    objects: tuple["SceneObject", ...]
    parent: UUID | None = None
    validate: Callable[["SceneObject"], object] | None = field(default=None, kw_only=True, repr=False)
    change: DocumentChange = field(default=DocumentChange.SCENE, init=False, repr=False)
    history_label: ClassVar[str] = "Add objects"

    def apply(self, document: SceneDocument) -> DeleteObjects | None:
        """Attach occurrences and record any document items introduced by the edit.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        DeleteObjects | None
            The inverse edit, or None when there was nothing to insert.

        Examples
        --------
        >>> from compas.scene import Group
        >>> document = SceneDocument(Scene())
        >>> group = Group("Assembly")
        >>> InsertObjects((group,)).apply(document).guids == (group.guid,)
        True

        """
        scene = document.scene
        parent = scene.root_node if self.parent is None else scene.node(self.parent)
        existing = set(document.item_store)
        attached = []
        try:
            for obj in self.objects:
                attached.append(scene.add_branch(obj, parent=parent))
            if self.validate is not None:
                for root in attached:
                    for occurrence in root.traverse():
                        self.validate(occurrence)
        except Exception:
            for obj in reversed(attached):
                scene.remove(obj)
            document._discard_unreferenced_items(document.item_store.keys() - existing)
            raise
        introduced = tuple(guid for guid in document.item_store if guid not in existing)
        return DeleteObjects(tuple(obj.guid for obj in attached), _introduced_items=introduced) if attached else None


@dataclass(frozen=True, slots=True)
class MoveObjects:
    """Move selected branches under a new parent, retaining local transforms.

    Parameters
    ----------
    guids
        The selected occurrences to move.
    parent
        The destination parent GUID, or None for the scene root.
    index
        The destination gap among children before removal. None appends.

    Examples
    --------
    >>> from compas.geometry import Translation
    >>> scene = Scene()
    >>> assembly = scene.add_group("Assembly", transformation=Translation.from_vector([10, 0, 0]))
    >>> local = Translation.from_vector([0, 2, 0])
    >>> detail = scene.add_group("Detail", transformation=local)
    >>> _ = MoveObjects((detail.guid,), assembly.guid).apply(SceneDocument(scene))
    >>> detail.transformation is local
    True
    >>> detail.worldtransformation == assembly.worldtransformation * local
    True

    """

    guids: tuple[UUID, ...]
    parent: UUID | None
    index: int | None = None
    change: DocumentChange = field(default=DocumentChange.SCENE, init=False, repr=False)
    history_label: ClassVar[str] = "Move scene objects"

    def apply(self, document: SceneDocument) -> "_PlaceObjects | None":
        """Move the branches and record their original placements.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        _PlaceObjects | None
            The inverse edit, or None if placement is already correct.

        Examples
        --------
        >>> scene = Scene()
        >>> parent = scene.add_group("Assembly")
        >>> child = scene.add_group("Detail")
        >>> _ = MoveObjects((child.guid,), parent.guid).apply(SceneDocument(scene))
        >>> child.parent is parent
        True

        """
        scene = document.scene
        objects = selected_roots(scene, self.guids)
        if not objects:
            return None
        destination = scene.root if self.parent is None else scene.object(self.parent)
        moving = {obj.guid for obj in objects}
        if moving.intersection({destination.guid, *(obj.guid for obj in destination.ancestors)}):
            raise ValueError("A scene object cannot be moved into its own branch.")
        children = destination.children
        gap = len(children) if self.index is None else self.index
        if not 0 <= gap <= len(children):
            raise IndexError("The destination index is outside the group.")
        index = gap - sum(child.guid in moving for child in children[:gap])
        placements = tuple(_Placement(obj.guid, destination.guid, index + offset) for offset, obj in enumerate(objects))
        return _PlaceObjects(placements).apply(document)


@dataclass(frozen=True, slots=True)
class _Placement:
    """Record the parent and sibling position of an occurrence.

    Parameters
    ----------
    guid
        Occurrence being placed.
    parent
        Its parent occurrence.
    index
        Its sibling position.

    Examples
    --------
    >>> placement = _Placement(UUID(int=1), UUID(int=2), 0)
    >>> placement.index
    0

    """

    guid: UUID
    parent: UUID
    index: int


@dataclass(frozen=True, slots=True)
class _PlaceObjects:
    """Restore the parents and exact sibling positions of moved branches.

    Parameters
    ----------
    placements
        The destination of each moved occurrence.

    Examples
    --------
    >>> command = _PlaceObjects(())
    >>> command.apply(SceneDocument(Scene())) is None
    True

    """

    placements: tuple[_Placement, ...]
    change: DocumentChange = field(default=DocumentChange.SCENE, init=False, repr=False)

    def apply(self, document: SceneDocument) -> "_PlaceObjects | None":
        """Apply the placements and retain the inverse for history replay.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        _PlaceObjects | None
            The original placements, or None when nothing changed.

        Examples
        --------
        >>> scene = Scene()
        >>> group = scene.add_group("Assembly")
        >>> place = _PlaceObjects((_Placement(group.guid, scene.root.guid, 0),))
        >>> place.apply(SceneDocument(scene)) is None
        True

        """
        scene = document.scene
        previous = []
        for entry in self.placements:
            node = scene.node(entry.guid)
            parent = node.parent
            if parent is None:
                raise ValueError("The scene root cannot be moved.")
            previous.append(_Placement(entry.guid, parent.object_guid, parent.children.index(node)))
        original = tuple(previous)
        if original == self.placements:
            return None
        try:
            _place(scene, self.placements)
        except Exception:
            _place(scene, original)
            raise
        return _PlaceObjects(original)


def _place(scene: Scene, placements: tuple[_Placement, ...]) -> None:
    """Move hierarchy nodes and invalidate caches in branches with new parents.

    Parameters
    ----------
    scene
        The Core scene to edit.
    placements
        Destinations whose indices refer to the final sibling order.

    Examples
    --------
    >>> scene = Scene()
    >>> a = scene.add_group("A")
    >>> b = scene.add_group("B")
    >>> _place(scene, (_Placement(b.guid, a.guid, 0),))
    >>> b.parent is a
    True

    """
    nodes = [(scene.node(entry.guid), scene.node(entry.parent), entry) for entry in sorted(placements, key=attrgetter("index"))]
    reparented = [node for node, parent, _ in nodes if node.parent is not parent]
    for node, _, _ in nodes:
        if node.parent is not None:
            node.parent.remove(node)
    for node, parent, entry in nodes:
        parent.add(node, index=entry.index)
    for branch in reparented:
        for node in branch.traverse():
            scene.object(node.object_guid).invalidate()
