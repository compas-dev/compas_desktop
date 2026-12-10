"""Undoable changes to the document's data inventory."""

from dataclasses import dataclass
from dataclasses import field
from typing import TYPE_CHECKING
from typing import ClassVar

from .scene_document import DocumentChange

if TYPE_CHECKING:
    from uuid import UUID

    from compas.data import Data

    from .scene_document import SceneDocument


@dataclass(frozen=True, slots=True)
class InsertData:
    """Add unplaced items to the working document.

    Parameters
    ----------
    items
        The items to insert together.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> from compas_viewer_prototype.editor import DocumentEditor, SceneDocument
    >>> editor = DocumentEditor(SceneDocument(Scene()))
    >>> editor.execute(InsertData((Point(1, 2, 3),)))
    True
    >>> editor.document.scene.objects
    []

    """

    items: tuple["Data", ...]
    change: DocumentChange = field(default=DocumentChange.ITEMS, init=False, repr=False)
    history_label: ClassVar[str] = "Add data"

    def apply(self, document: "SceneDocument") -> "_RemoveData | None":
        """Insert the items and record the GUIDs introduced by the edit.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        _RemoveData | None
            The inverse edit when any items were added.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> from compas_viewer_prototype.editor import SceneDocument
        >>> point = Point(0, 0, 0)
        >>> InsertData((point,)).apply(SceneDocument(Scene())).guids == (point.guid,)
        True

        """
        inserted = document._insert_items(self.items)
        return _RemoveData(tuple(item.guid for item in inserted)) if inserted else None


@dataclass(frozen=True, slots=True)
class _RemoveData:
    """Undo an insertion of items that have no scene references.

    Parameters
    ----------
    guids
        GUIDs of the inserted document items.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> from compas_viewer_prototype.editor import SceneDocument
    >>> point = Point(0, 0, 0)
    >>> document = SceneDocument(Scene(), item_store={point.guid: point})
    >>> _RemoveData((point.guid,)).apply(document).items == (point,)
    True

    """

    guids: tuple["UUID", ...]
    change: DocumentChange = field(default=DocumentChange.ITEMS, init=False, repr=False)
    history_label: ClassVar[str] = "Remove data"

    def apply(self, document: "SceneDocument") -> InsertData | None:
        """Discard unplaced items and keep them for redo.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        InsertData | None
            The inverse edit when any items were removed.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_viewer_prototype.editor import SceneDocument
        >>> _RemoveData(()).apply(SceneDocument(Scene())) is None
        True

        """
        removed = document._discard_unreferenced_items(self.guids)
        return InsertData(removed) if removed else None
