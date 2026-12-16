"""Reversible changes to entries in the Core Scene annotation collection."""

from copy import deepcopy
from dataclasses import dataclass
from dataclasses import replace
from typing import TYPE_CHECKING
from typing import ClassVar
from typing import Literal
from typing import Protocol

from compas.scene import DistanceDimension

from .scene_document import DocumentChange

if TYPE_CHECKING:
    from dataclasses import Field
    from uuid import UUID

    from compas.scene import SceneAnnotation

    from .scene_document import SceneDocument


@dataclass(frozen=True, slots=True)
class AddAnnotation:
    """Attach a prepared annotation entry to the document.

    Parameters
    ----------
    entry
        The detached annotation to attach.

    Examples
    --------
    >>> from compas.scene import Scene, SceneAnnotation, TextAnnotation
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene())
    >>> entry = SceneAnnotation(TextAnnotation("North", [0, 0, 0]))
    >>> inverse = AddAnnotation(entry).apply(document)
    >>> document.scene.annotations == (entry,)
    True

    """

    entry: "SceneAnnotation"
    change = DocumentChange.ANNOTATIONS

    def apply(self, document: "SceneDocument") -> "_UndoAddAnnotation":
        """Attach the entry and track any data introduced with it.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        _UndoAddAnnotation
            The operation that removes the entry and its newly introduced data.

        Examples
        --------
        >>> from compas.scene import Scene, SceneAnnotation, TextAnnotation
        >>> from compas_desktop.editor import SceneDocument
        >>> document = SceneDocument(Scene())
        >>> entry = SceneAnnotation(TextAnnotation("North", [0, 0, 0]))
        >>> undo = AddAnnotation(entry).apply(document)
        >>> entry.item_guid in document.item_store
        True

        """
        item = self.entry.item
        introduced = item.guid not in document.item_store
        document.scene.add_annotation_entry(self.entry)
        return _UndoAddAnnotation(self.entry, introduced)


@dataclass(frozen=True, slots=True)
class _UndoAddAnnotation:
    """Remove a newly added entry and discard its item if it was introduced.

    Parameters
    ----------
    entry
        The entry originally added by the command.
    introduced
        Whether the command added the annotation item to the store.

    Examples
    --------
    >>> from compas.scene import Scene, SceneAnnotation, TextAnnotation
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene())
    >>> entry = SceneAnnotation(TextAnnotation("North", [0, 0, 0]))
    >>> redo = AddAnnotation(entry).apply(document).apply(document)
    >>> document.scene.annotations
    ()

    """

    entry: "SceneAnnotation"
    introduced: bool
    change = DocumentChange.ANNOTATIONS

    def apply(self, document: "SceneDocument") -> AddAnnotation:
        """Undo insertion while retaining the entry for redo.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        AddAnnotation
            The operation that restores the original entry.

        Examples
        --------
        >>> from compas.scene import Scene, SceneAnnotation, TextAnnotation
        >>> from compas_desktop.editor import SceneDocument
        >>> document = SceneDocument(Scene())
        >>> entry = SceneAnnotation(TextAnnotation("North", [0, 0, 0]))
        >>> undo = AddAnnotation(entry).apply(document)
        >>> redo = undo.apply(document)
        >>> entry.item_guid in document.item_store
        False

        """
        document.scene.remove_annotation(self.entry)
        if self.introduced:
            document._discard_unreferenced_items((self.entry.item_guid,))
        return AddAnnotation(self.entry)


@dataclass(frozen=True, slots=True)
class SetAnnotationPresentation:
    """Edit an annotation entry's name and visibility in one step.

    Parameters
    ----------
    guid
        The stable GUID of the annotation entry.
    name
        The name shown in the Annotations panel.
    show
        Whether to display the annotation in the viewport.

    Examples
    --------
    >>> from compas.scene import Scene, TextAnnotation
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene())
    >>> entry = document.scene.add_annotation(TextAnnotation("North", [0, 0, 0]))
    >>> undo = SetAnnotationPresentation(entry.guid, "North facade", False).apply(document)
    >>> entry.name, entry.show
    ('North facade', False)

    """

    guid: "UUID"
    name: str
    show: bool
    change = DocumentChange.ANNOTATIONS

    def apply(self, document: "SceneDocument") -> "SetAnnotationPresentation | None":
        """Update the entry and remember its previous name and visibility.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        SetAnnotationPresentation | None
            The inverse edit, or None when both values match.

        Examples
        --------
        >>> from compas.scene import Scene, TextAnnotation
        >>> from compas_desktop.editor import SceneDocument
        >>> document = SceneDocument(Scene())
        >>> entry = document.scene.add_annotation(TextAnnotation("North", [0, 0, 0]), name="North")
        >>> SetAnnotationPresentation(entry.guid, "North", True).apply(document) is None
        True

        """
        entry = document.scene.annotation(self.guid)
        if (entry.name, entry.show) == (self.name, self.show):
            return None
        previous = SetAnnotationPresentation(self.guid, entry.name, entry.show)
        entry.show = self.show
        entry.name = self.name
        return previous


class AnnotationGroup(Protocol):
    """Describe the immutable group records supplied by a Core Scene.

    The published Core revision can open scenes with a flat annotation list.
    Desktop uses this interface for the group records from newer Core revisions.

    Examples
    --------
    >>> groups: tuple[AnnotationGroup, ...] = getattr(document.scene, "annotation_groups", ())  # doctest: +SKIP

    """

    __dataclass_fields__: ClassVar[dict[str, "Field[object]"]]
    guid: "UUID"
    name: str
    members: "tuple[UUID, ...]"
    show: bool


@dataclass(frozen=True, slots=True)
class SetAnnotationGroups:
    """Replace the named groups and their membership in one undoable edit.

    Parameters
    ----------
    groups
        The ordered, immutable records for the new groups.

    Examples
    --------
    With a Core checkout supporting annotation groups, a new group can be
    added through the document editor.

    >>> from compas.scene import AnnotationGroup  # doctest: +SKIP
    >>> command = SetAnnotationGroups((AnnotationGroup("Section A–A"),))  # doctest: +SKIP
    >>> viewer.editor.execute(command)  # doctest: +SKIP
    True

    """

    groups: "tuple[AnnotationGroup, ...]"
    change = DocumentChange.ANNOTATIONS

    def apply(self, document: "SceneDocument") -> "SetAnnotationGroups | None":
        """Install the new records and retain the previous group state for undo.

        Parameters
        ----------
        document
            The working document.

        Returns
        -------
        SetAnnotationGroups | None
            The inverse edit, or None when the groups already match.

        Examples
        --------
        >>> before = viewer.scene.annotation_groups  # doctest: +SKIP
        >>> inverse = SetAnnotationGroups(()).apply(viewer.editor.document)  # doctest: +SKIP
        >>> inverse.groups == before  # doctest: +SKIP
        True

        """
        previous = getattr(document.scene, "annotation_groups", None)
        if previous is None:
            raise ValueError("The Core scene does not support annotation groups.")
        if previous == self.groups:
            return None
        setattr(document.scene, "annotation_groups", self.groups)
        return SetAnnotationGroups(previous)


AnnotationValueOwner = Literal["entry", "item", "style"]


@dataclass(frozen=True, slots=True)
class SetAnnotationValue:
    """Apply one undoable setting to an annotation entry or its bound item.

    Parameters
    ----------
    guid
        The annotation entry to edit.
    owner
        The source of the setting within the annotation.
    name
        The editable attribute.
    value
        The proposed value, validated against the Core data type.

    Examples
    --------
    >>> from compas.scene import Scene, TextAnnotation
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene())
    >>> entry = document.scene.add_annotation(TextAnnotation("Old", (0, 0, 0)))
    >>> undo = SetAnnotationValue(entry.guid, "item", "text", "New").apply(document)
    >>> entry.item.text
    'New'

    """

    guid: "UUID"
    owner: AnnotationValueOwner
    name: str
    value: object
    change = DocumentChange.ANNOTATIONS

    def apply(self, document: "SceneDocument") -> "SetAnnotationValue | None":
        """Validate and apply the setting before recording its inverse.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        SetAnnotationValue | None
            An inverse edit, or None for an identical value.

        Examples
        --------
        >>> from compas.scene import Scene, TextAnnotation
        >>> from compas_desktop.editor import SceneDocument
        >>> document = SceneDocument(Scene())
        >>> entry = document.scene.add_annotation(TextAnnotation("North", (0, 0, 0)))
        >>> SetAnnotationValue(entry.guid, "item", "height", 12).apply(document) is None
        True

        """
        entry = document.scene.annotation(self.guid)
        if self.owner == "entry":
            if self.name not in {"color", "label_background", "label_background_padding", "layout"}:
                raise ValueError("Unsupported annotation presentation setting.")
            previous = getattr(entry, self.name)
            if previous == self.value:
                return None
            setattr(entry, self.name, deepcopy(self.value))
        else:
            target = entry.item if self.owner == "item" else entry.style
            if target is None or self.name == "version" or self.name not in target.__data__:
                raise ValueError("Unsupported annotation setting.")
            if isinstance(target, DistanceDimension) and self.name in {"start", "end"}:
                raise ValueError("Dimension anchors are set when the dimension is created.")
            previous = getattr(target, self.name)
            if previous == self.value:
                return None
            data = {**target.__data__, self.name: deepcopy(self.value)}
            candidate = target.__from_data__(data)
            if self.owner == "style":
                replacement = target.copy(copy_guid=True)
                setattr(replacement, self.name, getattr(candidate, self.name))
                setattr(entry, "style", replacement)
            else:
                setattr(target, self.name, getattr(candidate, self.name))
        return SetAnnotationValue(self.guid, self.owner, self.name, deepcopy(previous))


@dataclass(frozen=True, slots=True)
class SetAnnotationVisibility:
    """Set the visibility of annotation rows in a single history entry.

    Parameters
    ----------
    changes
        Annotation entry or group GUIDs and their requested visibility.

    Examples
    --------
    >>> from compas.scene import Scene, TextAnnotation
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene())
    >>> note = document.scene.add_annotation(TextAnnotation("North", (0, 0, 0)))
    >>> undo = SetAnnotationVisibility(((note.guid, False),)).apply(document)
    >>> note.show
    False

    """

    changes: "tuple[tuple[UUID, bool], ...]"
    change = DocumentChange.ANNOTATIONS

    def apply(self, document: "SceneDocument") -> "SetAnnotationVisibility | None":
        """Apply visibility and store each affected row's prior checkbox value.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        SetAnnotationVisibility | None
            The inverse edit, or None if the values already match.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import SceneDocument
        >>> SetAnnotationVisibility(()).apply(SceneDocument(Scene())) is None
        True

        """
        scene = document.scene
        changes = dict(self.changes)
        groups: tuple[AnnotationGroup, ...] = getattr(scene, "annotation_groups", ())
        group_ids = {group.guid for group in groups}
        entries = [scene.annotation(guid) for guid in changes if guid not in group_ids]
        previous = [(entry.guid, entry.show) for entry in entries if entry.show != changes[entry.guid]]
        previous_groups = [(group.guid, group.show) for group in groups if group.guid in changes and group.show != changes[group.guid]]
        if not previous and not previous_groups:
            return None
        if previous_groups:
            setattr(scene, "annotation_groups", tuple(replace(group, show=changes[group.guid]) if group.guid in changes else group for group in groups))
        for entry in entries:
            entry.show = changes[entry.guid]
        return SetAnnotationVisibility(tuple(previous + previous_groups))


@dataclass(frozen=True, slots=True)
class DeleteAnnotations:
    """Remove selected scene annotation entries as one undoable edit.

    Parameters
    ----------
    guids
        The identifiers of the entries to remove.

    Examples
    --------
    >>> from compas.scene import Scene, TextAnnotation
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene())
    >>> note = document.scene.add_annotation(TextAnnotation("North", (0, 0, 0)))
    >>> restore = DeleteAnnotations((note.guid,)).apply(document)
    >>> document.scene.annotations
    ()

    """

    guids: "tuple[UUID, ...]"
    change = DocumentChange.ANNOTATIONS

    def apply(self, document: "SceneDocument") -> "_RestoreAnnotations | None":
        """Remove the entries and retain the order and membership for Undo.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        _RestoreAnnotations | None
            The inverse operation, or None when no selection applies.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import SceneDocument
        >>> DeleteAnnotations(()).apply(SceneDocument(Scene())) is None
        True

        """
        scene = document.scene
        selected = set(self.guids)
        entries = scene.annotations
        first = next((index for index, entry in enumerate(entries) if entry.guid in selected), None)
        if first is None:
            return None
        groups = getattr(scene, "annotation_groups", None)
        for entry in entries[first:]:
            if entry.guid in selected:
                scene.remove_annotation(entry)
        return _RestoreAnnotations(entries[first:], groups, self)


@dataclass(frozen=True, slots=True)
class _RestoreAnnotations:
    """Restore deleted annotations and their original positions.

    Parameters
    ----------
    tail
        The original ordered suffix beginning with the first deleted entry.
    groups
        The group records before deletion, if the scene supports groups.
    deletion
        The deletion command for redo.

    Examples
    --------
    >>> from compas.scene import Scene, TextAnnotation
    >>> from compas_desktop.editor import SceneDocument
    >>> document = SceneDocument(Scene())
    >>> note = document.scene.add_annotation(TextAnnotation("North", (0, 0, 0)))
    >>> restore = DeleteAnnotations((note.guid,)).apply(document)
    >>> redo = restore.apply(document)
    >>> document.scene.annotations == (note,)
    True

    """

    tail: "tuple[SceneAnnotation, ...]"
    groups: "tuple[AnnotationGroup, ...] | None"
    deletion: DeleteAnnotations
    change = DocumentChange.ANNOTATIONS

    def apply(self, document: "SceneDocument") -> DeleteAnnotations:
        """Reattach the original suffix and restore its group memberships.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        DeleteAnnotations
            The deletion command for redo.

        Examples
        --------
        >>> from compas.scene import Scene, TextAnnotation
        >>> from compas_desktop.editor import SceneDocument
        >>> document = SceneDocument(Scene())
        >>> note = document.scene.add_annotation(TextAnnotation("North", (0, 0, 0)))
        >>> restore = DeleteAnnotations((note.guid,)).apply(document)
        >>> restore.apply(document).guids == (note.guid,)
        True

        """
        scene = document.scene
        # Core attaches entries at the end. Reattaching the suffix preserves
        # the original order and the entry identities in the working document.
        for entry in self.tail:
            if entry.scene is scene:
                scene.remove_annotation(entry)
            scene.add_annotation_entry(entry)
        if self.groups is not None:
            setattr(scene, "annotation_groups", self.groups)
        return self.deletion
