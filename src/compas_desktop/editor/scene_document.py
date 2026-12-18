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

    from ..interaction import CameraSettings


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
    saved_views
        Optional named camera settings for this document.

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
    _saved_views: dict[str, "CameraSettings"] = field(repr=False, compare=False)

    def __init__(self, scene: Scene, *, item_store: dict["UUID", "Data"] | None = None, saved_views: Mapping[str, "CameraSettings"] | None = None) -> None:
        """Attach the scene to the document's item store without copying data.

        Parameters
        ----------
        scene
            The working Core scene.
        item_store
            An optional store that can also contain unplaced items.
        saved_views
            Initial bookmarks keyed by their nonempty, trimmed names.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> point = Point(1, 2, 3)
        >>> document = SceneDocument(Scene(), item_store={point.guid: point})
        >>> document.item_store[point.guid] is point
        True

        """
        views = dict(saved_views) if saved_views is not None else {}
        if any(not name or name != name.strip() for name in views):
            raise ValueError("Saved views require nonempty names without leading or trailing spaces.")
        object.__setattr__(self, "_items", scene.attach_item_store(item_store))
        object.__setattr__(self, "scene", scene)
        object.__setattr__(self, "_saved_views", views)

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

    @property
    def saved_views(self) -> Mapping[str, "CameraSettings"]:
        """The document's named camera settings in a read-only mapping.

        Returns
        -------
        Mapping[str, CameraSettings]
            The saved settings keyed by view name.

        Examples
        --------
        >>> from compas_desktop.interaction import Camera
        >>> settings = Camera().settings
        >>> document = SceneDocument(Scene(), saved_views={"Overview": settings})
        >>> document.saved_views["Overview"] == settings
        True

        """
        return MappingProxyType(self._saved_views)

    def _insert_items(self, items: Iterable["Data"]) -> tuple["Data", ...]:
        """Put unplaced data in the store, copying items whose GUID is already in use.

        Parameters
        ----------
        items
            New document data, in insertion order.

        Returns
        -------
        tuple[Data, ...]
            The items added to the store.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> document = SceneDocument(Scene())
        >>> point = Point(1, 2, 3)
        >>> document._insert_items((point, point)) == (point,)
        True

        """
        added: dict[UUID, Data] = {}
        for item in items:
            existing = added.get(item.guid, self._items.get(item.guid))
            if existing is item:
                continue
            if existing is not None:
                item = item.copy()
            added[item.guid] = item
        self._items.update(added)
        return tuple(added.values())

    def _discard_unreferenced_items(self, guids: Iterable["UUID"]) -> tuple["Data", ...]:
        """Reverse the introduction of data during a failed or undone insertion.

        Parameters
        ----------
        guids
            Items introduced by the insertion being reversed.

        Returns
        -------
        tuple[Data, ...]
            The items actually removed, in the requested order.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> point = Point(0, 0, 0)
        >>> document = SceneDocument(Scene(), item_store={point.guid: point})
        >>> document._discard_unreferenced_items((point.guid,)) == (point,)
        True
        >>> document.item_store == {}
        True

        """
        candidates = tuple(dict.fromkeys(guids))
        if not candidates:
            return ()
        referenced = {entry.item_guid for entry in chain(self.scene.object_store.values(), self.scene.annotations)}
        return tuple(self._items.pop(guid) for guid in candidates if guid not in referenced and guid in self._items)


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
    ITEMS = auto()
    ANNOTATIONS = auto()
    SAVED_VIEWS = auto()
    SCENE = auto()
    PLACEMENT = auto()
