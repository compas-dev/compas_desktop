"""The document and the categories of change its views handle."""

from collections.abc import Iterable
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from enum import Enum
from enum import auto
from itertools import chain
from types import MappingProxyType
from typing import TYPE_CHECKING

from compas.scene import Scene

if TYPE_CHECKING:
    from uuid import UUID

    from compas.data import Data


@dataclass(frozen=True, slots=True, init=False)
class SceneDocument:
    """Own the working Core scene and the data store it uses.

    Parameters
    ----------
    scene
        The Core scene.
    item_store
        An optional dictionary of document items keyed by GUID. If omitted, the
        document takes responsibility for the scene's existing item store.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> scene = Scene(name="Survey", context="ViewerPrototype")
    >>> point = Point(1, 2, 3)
    >>> occurrence = scene.add(point)
    >>> document = SceneDocument(scene)
    >>> document.scene is scene
    True
    >>> scene.remove(occurrence)
    >>> document.item_store[point.guid] is point
    True

    """

    scene: Scene
    _items: dict["UUID", "Data"] = field(repr=False, compare=False)

    def __init__(self, scene: Scene, *, item_store: dict["UUID", "Data"] | None = None) -> None:
        """Attach the scene to the document's item store without copying data.

        Parameters
        ----------
        scene
            The working Core scene.
        item_store
            An optional store that can also contain unplaced items.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> point = Point(1, 2, 3)
        >>> document = SceneDocument(Scene(), item_store={point.guid: point})
        >>> document.item_store[point.guid] is point
        True

        """
        object.__setattr__(self, "_items", scene.attach_item_store(item_store))
        object.__setattr__(self, "scene", scene)

    @property
    def item_store(self) -> Mapping["UUID", "Data"]:
        """Return a read-only view of placed and unplaced document data.

        Returns
        -------
        Mapping[UUID, Data]
            The document items keyed by their own GUID.

        Examples
        --------
        >>> SceneDocument(Scene()).item_store == {}
        True

        """
        return MappingProxyType(self._items)

    def _discard_unreferenced_items(self, guids: Iterable["UUID"]) -> None:
        """Reverse the introduction of data during a failed or undone insertion.

        Parameters
        ----------
        guids
            Items introduced by the insertion being reversed.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> point = Point(0, 0, 0)
        >>> document = SceneDocument(Scene(), item_store={point.guid: point})
        >>> document._discard_unreferenced_items((point.guid,))
        >>> document.item_store == {}
        True

        """
        candidates = set(guids)
        if candidates:
            referenced = {entry.item_guid for entry in chain(self.scene.object_store.values(), self.scene.annotations)}
            for guid in candidates - referenced:
                self._items.pop(guid, None)


class DocumentChange(Enum):
    """Describe which parts of a document a change affects.

    Examples
    --------
    >>> def needs_new_triangles(change: DocumentChange) -> bool:
    ...     return change is DocumentChange.SCENE
    >>> needs_new_triangles(DocumentChange.OBJECT_NAME)
    False

    """

    OBJECT_NAME = auto()
    SCENE = auto()
