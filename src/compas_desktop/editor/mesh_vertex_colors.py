"""Undoable edits of a mesh occurrence's vertex color channel."""

from copy import deepcopy
from dataclasses import dataclass
from typing import TYPE_CHECKING
from typing import cast
from uuid import UUID

from compas.colors import ColorDict
from compas.scene import MeshObject

from .scene_document import DocumentChange

if TYPE_CHECKING:
    from .scene_document import SceneDocument


@dataclass(frozen=True, slots=True)
class SetMeshVertexColors:
    """Replace per-vertex colors and the face interpolation setting in one edit.

    Parameters
    ----------
    guid
        The mesh occurrence to update.
    colors
        The authored vertex colors and default.
    use_vertex_colors
        Whether mesh faces draw with interpolated vertex colors.

    Examples
    --------
    >>> from compas.colors import Color, ColorDict
    >>> from compas.datastructures import Mesh
    >>> from compas.scene import Scene
    >>> from compas_desktop.editor import SceneDocument
    >>> scene = Scene()
    >>> occurrence = scene.add(Mesh())
    >>> edit = SetMeshVertexColors(occurrence.guid, ColorDict(Color.red()), True)
    >>> _ = edit.apply(SceneDocument(scene))
    >>> occurrence.use_vertex_colors
    True

    """

    guid: UUID
    colors: ColorDict
    use_vertex_colors: bool

    @property
    def change(self) -> DocumentChange:
        """Request new drawing batches for the changed mesh colors.

        Returns
        -------
        DocumentChange
            The scene drawing change category.

        Examples
        --------
        >>> from compas.colors import ColorDict
        >>> SetMeshVertexColors(UUID(int=1), ColorDict(), True).change is DocumentChange.SCENE
        True

        """
        return DocumentChange.SCENE

    def apply(self, document: "SceneDocument") -> "SetMeshVertexColors | None":
        """Store the mesh colors and capture the previous channel for Undo.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        SetMeshVertexColors | None
            The inverse edit, if the colors or interpolation setting changed.

        Examples
        --------
        >>> from compas.colors import Color, ColorDict
        >>> from compas.datastructures import Mesh
        >>> from compas.scene import Scene
        >>> from compas_desktop.editor import SceneDocument
        >>> scene = Scene()
        >>> occurrence = scene.add(Mesh())
        >>> document = SceneDocument(scene)
        >>> undo = SetMeshVertexColors(occurrence.guid, ColorDict(Color.red()), True).apply(document)
        >>> _ = undo.apply(document)
        >>> occurrence.use_vertex_colors
        False

        """
        target = document.scene.object(self.guid)
        if not isinstance(target, MeshObject):
            raise TypeError("Vertex colormaps require a mesh scene object.")
        current = cast(ColorDict, target.vertex_color)
        same_default = current.__data__["default"] == self.colors.__data__["default"]
        if target.use_vertex_colors == self.use_vertex_colors and same_default and current == self.colors:
            return None
        previous = SetMeshVertexColors(self.guid, deepcopy(current), target.use_vertex_colors)
        target.update_editable_attribute("vertex_color", deepcopy(self.colors))
        target.use_vertex_colors = self.use_vertex_colors
        return previous
