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
    from ..mesh_colormap import MeshColorMap
    from .scene_document import SceneDocument


@dataclass(frozen=True, slots=True)
class SetMeshVertexColors:
    """Replace vertex colors, face interpolation, and the applied map in one edit.

    Parameters
    ----------
    guid
        The mesh occurrence to update.
    colors
        The authored vertex colors and default.
    use_vertex_colors
        Whether mesh faces draw with interpolated vertex colors.
    colormap
        The applied map settings, or None for unmapped vertex colors.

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
    >>> occurrence.use_vertexcolors
    True

    """

    guid: UUID
    colors: ColorDict
    use_vertex_colors: bool
    colormap: "MeshColorMap | None" = None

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
        """Store the mesh colors and map settings and capture their previous state.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        SetMeshVertexColors | None
            The inverse edit when the colors, interpolation, or map changed.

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
        >>> occurrence.use_vertexcolors
        False

        """
        target = document.scene.object(self.guid)
        if not isinstance(target, MeshObject):
            raise TypeError("Vertex colormaps require a mesh scene object.")
        current = cast(ColorDict, target.vertexcolor)
        current_map = document.mesh_colormap(self.guid)
        same_default = current.__data__["default"] == self.colors.__data__["default"]
        same_colors = same_default and current == self.colors
        if same_colors and target.use_vertexcolors == self.use_vertex_colors and current_map == self.colormap:
            return None
        previous = SetMeshVertexColors(self.guid, deepcopy(current), target.use_vertexcolors, current_map)
        if not same_colors:
            target.update_editable_attribute("vertexcolor", deepcopy(self.colors))
        target.use_vertexcolors = self.use_vertex_colors
        key = document.scene.guid, self.guid
        if self.colormap is None:
            document._mesh_colormaps.pop(key, None)
        else:
            document._mesh_colormaps[key] = self.colormap
        return previous
