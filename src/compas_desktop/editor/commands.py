"""Reversible operations on a scene document."""

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import TYPE_CHECKING
from typing import Protocol
from uuid import UUID

from compas.colors import ColorDict
from compas.geometry import Transformation

from ..scene_setting_labels import setting_words
from .scene_document import DocumentChange
from .scene_document import SceneDocument

if TYPE_CHECKING:
    from compas.scene import SceneObject


class EditCommand(Protocol):
    """An edit that can return the operation that reverses it.

    Examples
    --------
    >>> command: EditCommand = RenameObject(UUID(int=1), "North wall")
    >>> command.change is DocumentChange.OBJECT_NAME
    True

    """

    @property
    def change(self) -> DocumentChange:
        """The part of the document affected by this edit.

        Returns
        -------
        DocumentChange
            The part of the document affected by this edit.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas.geometry import Point
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> command: EditCommand = RenameObject(occurrence.guid, "Pier")
        >>> command.change is DocumentChange.OBJECT_NAME
        True

        """
        ...

    def apply(self, document: SceneDocument) -> "EditCommand | None":
        """Apply the edit. Return the inverse, or None when nothing changes.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        EditCommand | None
            The command to reverse the edit, or None if it did not change the document.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas.geometry import Point
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> document = SceneDocument(scene)
        >>> command: EditCommand = RenameObject(occurrence.guid, "Pier")
        >>> inverse = command.apply(document)
        >>> inverse is not None
        True

        """
        ...


@dataclass(frozen=True, slots=True)
class RenameObject:
    """Set the name of an occurrence identified by its scene-object GUID.

    Parameters
    ----------
    object_guid
        The GUID of the occurrence to rename.
    name
        The replacement occurrence name.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> document = SceneDocument(Scene(context="ViewerPrototype"))
    >>> marker = document.scene.add(Point(0, 0, 0), name="Marker")
    >>> inverse = RenameObject(marker.guid, "Survey marker").apply(document)
    >>> marker.name
    'Survey marker'
    >>> _ = inverse.apply(document)
    >>> marker.name
    'Marker'

    """

    object_guid: UUID
    name: str

    @property
    def history_label(self) -> str:
        """Describe the new name in the document history.

        Returns
        -------
        str
            The history label for the rename.

        Examples
        --------
        >>> from uuid import uuid4
        >>> RenameObject(uuid4(), "Pier").history_label
        "Rename to 'Pier'"

        """
        return f"Rename to {self.name!r}"

    @property
    def change(self) -> DocumentChange:
        """A rename changes the object name.

        Returns
        -------
        DocumentChange
            A rename changes the object name.

        Examples
        --------
        >>> from uuid import uuid4
        >>> command = RenameObject(uuid4(), "Pier")
        >>> command.change is DocumentChange.OBJECT_NAME
        True

        """
        return DocumentChange.OBJECT_NAME

    def apply(self, document: SceneDocument) -> "RenameObject | None":
        """Rename the object and capture its previous name.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        RenameObject | None
            The command that restores the previous name, or None if unchanged.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas.geometry import Point
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> document = SceneDocument(scene)
        >>> inverse = RenameObject(occurrence.guid, "Pier").apply(document)
        >>> occurrence.name
        'Pier'

        """
        target = document.scene.object(self.object_guid)
        if target.name == self.name:
            return None
        previous_name = target.name
        target.update_editable_attribute("name", self.name)
        return RenameObject(self.object_guid, previous_name)


@dataclass(frozen=True, slots=True)
class SetObjectAttribute:
    """Set a Core editable attribute or local transformation as one edit.

    Parameters
    ----------
    attribute
        The Core editable attribute or `transformation` to replace.
    values
        Replacement values keyed by occurrence GUID.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> document = SceneDocument(Scene(context="ViewerPrototype"))
    >>> marker = document.scene.add(Point(0, 0, 0))
    >>> _ = SetObjectAttribute("name", {marker.guid: "Control point"}).apply(document)
    >>> marker.name
    'Control point'

    """

    attribute: str
    values: Mapping[UUID, object]

    @property
    def history_label(self) -> str:
        """Describe the updated setting in the document history.

        Returns
        -------
        str
            The history label for the attribute edit.

        Examples
        --------
        >>> from uuid import uuid4
        >>> SetObjectAttribute("pointsize", {uuid4(): 10}).history_label
        'Edit point size'

        """
        return f"Edit {setting_words(self.attribute)}"

    @property
    def change(self) -> DocumentChange:
        """Distinguish placement-only edits from metadata and other scene edits.

        Returns
        -------
        DocumentChange
            Names are metadata. Other editable attributes can affect drawing.

        Examples
        --------
        >>> from uuid import uuid4
        >>> command = SetObjectAttribute("show", {uuid4(): False})
        >>> command.change is DocumentChange.SCENE
        True
        >>> command = SetObjectAttribute("transformation", {uuid4(): None})
        >>> command.change is DocumentChange.PLACEMENT
        True

        """
        if self.attribute == "transformation":
            return DocumentChange.PLACEMENT
        return DocumentChange.OBJECT_NAME if self.attribute == "name" else DocumentChange.SCENE

    def apply(self, document: SceneDocument) -> "SetObjectAttribute | None":
        """Apply changes atomically and record each object's previous value.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        SetObjectAttribute | None
            The command that restores the previous values, or None if unchanged.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas.geometry import Point
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> document = SceneDocument(scene)
        >>> inverse = SetObjectAttribute("show", {occurrence.guid: False}).apply(document)
        >>> occurrence.show
        False

        """
        updates = []
        previous = {}
        for guid, value in self.values.items():
            target = document.scene.object(guid)
            if self.attribute != "transformation" and self.attribute not in target.editable_attributes():
                raise KeyError(f"Scene object attribute is not editable: {self.attribute}.")
            current = getattr(target, self.attribute)
            # Mapping equality ignores the authored color default, including Auto.
            same_default = not isinstance(current, ColorDict) or (
                isinstance(value, ColorDict) and getattr(current, "default_override", current.default) == getattr(value, "default_override", value.default)
            )
            different = current.list != value.list if isinstance(current, Transformation) and isinstance(value, Transformation) else current != value
            if different or not same_default:
                previous[guid] = deepcopy(current)
                updates.append((target, deepcopy(value)))

        if not updates:
            return None

        applied = []
        try:
            for target, value in updates:
                self._set_value(target, value)
                applied.append(target)
        except Exception:
            for target in reversed(applied):
                self._set_value(target, previous[target.guid])
            raise
        return SetObjectAttribute(self.attribute, previous)

    def _set_value(self, target: "SceneObject", value: object) -> None:
        """Set a local placement through Core or use its editable attribute contract.

        Parameters
        ----------
        target
            The scene occurrence to update.
        value
            The new value for this command's attribute.

        Examples
        --------
        >>> from compas.geometry import Point, Translation
        >>> from compas.scene import Scene
        >>> occurrence = Scene().add(Point(0, 0, 0))
        >>> move = Translation.from_vector([1, 0, 0])
        >>> SetObjectAttribute("transformation", {occurrence.guid: move})._set_value(occurrence, move)
        >>> occurrence.transformation == move
        True

        """
        if self.attribute == "transformation":
            if value is not None and not isinstance(value, Transformation):
                raise TypeError("Expected a COMPAS transformation or None.")
            target.transformation = value
        else:
            target.update_editable_attribute(self.attribute, value)
