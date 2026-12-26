"""Apply commands and publish committed edits independently of the desktop."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from .commands import EditCommand
from .scene_document import DocumentChange
from .scene_document import SceneDocument


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    """Describe a committed document edit.

    Parameters
    ----------
    label
        The name displayed for the edit.
    change
        The document change published when the edit was made.

    Examples
    --------
    >>> entry = HistoryEntry("Rename object", DocumentChange.OBJECT_NAME)
    >>> entry.label
    'Rename object'

    """

    label: str
    change: DocumentChange


class DocumentEditor:
    """Run edits and keep the undo and redo history for a working document.

    Parameters
    ----------
    document
        The working scene document.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> from compas_desktop.editor import RenameObject
    >>> scene = Scene(context="ViewerPrototype")
    >>> marker = scene.add(Point(0, 0, 0), name="Marker")
    >>> editor = DocumentEditor(SceneDocument(scene))
    >>> editor.execute(RenameObject(marker.guid, "Control point"))
    True
    >>> editor.undo()
    True
    >>> marker.name
    'Marker'

    """

    def __init__(self, document: SceneDocument) -> None:
        """Start an editor and an empty history for a working document.

        Parameters
        ----------
        document
            The working scene document.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> editor.document.scene is scene
        True

        """
        self.document = document
        # Each applied step holds its inverse. Steps after the cursor hold their redo commands.
        self._history: list[tuple[HistoryEntry, EditCommand]] = []
        self._position = 0
        self._saved_position: int | None = 0
        self._listeners: list[Callable[[DocumentChange], None]] = []

    @property
    def history(self) -> tuple[HistoryEntry, ...]:
        """Return committed edits in timeline order, including redoable edits.

        Returns
        -------
        tuple[HistoryEntry, ...]
            The entries following the initial state at position zero.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> editor = DocumentEditor(SceneDocument(Scene()))
        >>> editor.history
        ()

        """
        return tuple(entry for entry, _ in self._history)

    @property
    def history_position(self) -> int:
        """Return the number of currently applied edits.

        Returns
        -------
        int
            The current timeline position, starting at zero.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> editor = DocumentEditor(SceneDocument(Scene()))
        >>> editor.history_position
        0

        """
        return self._position

    @property
    def saved_history_position(self) -> int | None:
        """Return the saved position if it remains on the timeline.

        Returns
        -------
        int | None
            The saved timeline position, or None if that state is outside the current history.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> editor = DocumentEditor(SceneDocument(Scene()))
        >>> editor.mark_saved()
        >>> editor.saved_history_position
        0

        """
        return self._saved_position

    @property
    def is_modified(self) -> bool:
        """Whether the working document differs from the last saved state.

        Returns
        -------
        bool
            Whether the working document differs from the last saved state.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> editor.is_modified
        False

        """
        return self._position != self._saved_position

    def mark_saved(self) -> None:
        """Record the current history position after a successful save.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import RenameObject
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> _ = editor.execute(RenameObject(occurrence.guid, "Pier"))
        >>> editor.mark_saved()  # Call after persisting the current document.
        >>> editor.is_modified
        False

        """
        self._saved_position = self._position

    def subscribe(self, callback: Callable[[DocumentChange], None]) -> Callable[[], None]:
        """Observe changes and return a function to remove the subscription.

        Parameters
        ----------
        callback
            The callable invoked with each document change.

        Returns
        -------
        Callable[[], None]
            A callable that removes the subscription.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> changes = []
        >>> unsubscribe = editor.subscribe(changes.append)
        >>> editor.refresh_scene()
        >>> unsubscribe()
        >>> changes == [DocumentChange.SCENE]
        True

        """
        self._listeners.append(callback)
        return partial(self._listeners.remove, callback)

    def execute(self, command: EditCommand, *, label: str | None = None) -> bool:
        """Apply an edit and record its inverse if it changed the document.

        Parameters
        ----------
        command
            The edit command to run.
        label
            An optional history label supplied by the caller. Otherwise use the command's history label or class name.

        Returns
        -------
        bool
            Whether the command changed the working document.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import RenameObject
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> editor.execute(RenameObject(occurrence.guid, "Pier"), label="Name the pier")
        True
        >>> editor.history[0].label
        'Name the pier'

        """
        entry = HistoryEntry(label or getattr(command, "history_label", type(command).__name__), command.change)
        inverse = command.apply(self.document)
        if inverse is None:
            return False
        if self._saved_position is not None and self._saved_position > self._position:
            self._saved_position = None
        del self._history[self._position :]
        self._history.append((entry, inverse))
        self._position += 1
        self._notify(entry.change)
        return True

    def undo(self) -> bool:
        """Reverse the most recent edit, if one is available.

        Returns
        -------
        bool
            Whether an edit was undone.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import RenameObject
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> _ = editor.execute(RenameObject(occurrence.guid, "Pier"))
        >>> editor.undo()
        True
        >>> occurrence.name
        'Marker'

        """
        return self.seek(max(0, self._position - 1))

    def redo(self) -> bool:
        """Apply the most recently undone edit, if one is available.

        Returns
        -------
        bool
            Whether an edit was reapplied.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import RenameObject
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> _ = editor.execute(RenameObject(occurrence.guid, "Pier"))
        >>> _ = editor.undo()
        >>> editor.redo()
        True
        >>> occurrence.name
        'Pier'

        """
        return self.seek(min(len(self._history), self._position + 1))

    def seek(self, position: int) -> bool:
        """Move to a timeline position and publish the combined document change.

        An active scene change takes priority over edits within a scene.

        Parameters
        ----------
        position
            The number of edits to apply, from zero through the length of the history.

        Returns
        -------
        bool
            Whether any edit was undone or redone.

        Raises
        ------
        IndexError
            If the requested position lies outside the timeline.
        RuntimeError
            If a replay command fails to produce an inverse.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import RenameObject
        >>> scene = Scene()
        >>> group = scene.add_group("Original")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> _ = editor.execute(RenameObject(group.guid, "Draft"))
        >>> _ = editor.execute(RenameObject(group.guid, "Final"))
        >>> editor.seek(0)
        True
        >>> group.name
        'Original'
        >>> editor.seek(2)
        True
        >>> group.name
        'Final'

        """
        if not 0 <= position <= len(self._history):
            raise IndexError(f"Document history has no position {position}.")
        changes = set()
        step = 1 if position > self._position else -1
        # Keep the cursor at the last valid state if a later step fails.
        try:
            while self._position != position:
                index = min(self._position, self._position + step)
                entry, command = self._history[index]
                change = command.change
                inverse = command.apply(self.document)
                if inverse is None:
                    raise RuntimeError(f"Could not replay the history entry {entry.label!r}.")
                self._history[index] = (entry, inverse)
                self._position += step
                changes.add(change)
        finally:
            if changes:
                order = (
                    DocumentChange.ACTIVE_SCENE,
                    DocumentChange.SCENE,
                    DocumentChange.PLACEMENT,
                    DocumentChange.ANNOTATIONS,
                    DocumentChange.ITEMS,
                    DocumentChange.OBJECT_NAME,
                    DocumentChange.SAVED_VIEWS,
                )
                self._notify(next(change for change in order if change in changes))
        return bool(changes)

    def refresh_scene(self) -> None:
        """Publish changes made directly through Core and reset edit history.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> _ = scene.add_group("Assembly")
        >>> editor.refresh_scene()  # Publish changes made directly through Core.
        >>> editor.is_modified
        True

        """
        self._saved_position = None
        self._position = 0
        self._history.clear()
        self._notify(DocumentChange.SCENE)

    def _notify(self, change: DocumentChange) -> None:
        """Notify the currently subscribed document observers.

        Parameters
        ----------
        change
            The part of the working document that changed.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> editor = DocumentEditor(SceneDocument(scene))
        >>> changes = []
        >>> unsubscribe = editor.subscribe(changes.append)
        >>> editor._notify(DocumentChange.SCENE)
        >>> changes == [DocumentChange.SCENE]
        True

        """
        for callback in tuple(self._listeners):
            callback(change)
