"""Maintain the CPU render data for a displayed document."""

from collections.abc import Iterable
from dataclasses import replace
from math import isfinite
from typing import TYPE_CHECKING
from uuid import UUID

from compas.geometry import Plane
from compas.scene import Group

from ..config import CutMode
from ..editor import DocumentChange
from ..editor import SceneDocument
from .scene_drawing import SceneDrawing
from .scene_renderer import SceneRenderer

if TYPE_CHECKING:
    from ..config import CuttingPlane


class ScenePresenter:
    """Keep draw data synchronized with the scene, viewport isolation, and cutting plane.

    Parameters
    ----------
    document
        The working scene document.
    renderer
        The renderer that prepares scene drawing data.
    wireframe
        Whether to prepare face outlines instead of filled triangles.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> document = SceneDocument(Scene(context="ViewerPrototype"))
    >>> presenter = ScenePresenter(document, SceneRenderer())
    >>> presenter.drawing.vertices.shape
    (0, 6)
    >>> presenter.refresh(DocumentChange.OBJECT_NAME)
    False

    """

    def __init__(self, document: SceneDocument, renderer: SceneRenderer, *, wireframe: bool = False) -> None:
        """Prepare the initial drawing and retain the document and renderer.

        Parameters
        ----------
        document
            The working scene document.
        renderer
            The renderer that prepares scene drawing data.
        wireframe
            Whether to show face outlines in the initial drawing.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> document = SceneDocument(scene)
        >>> presenter = ScenePresenter(document, SceneRenderer())
        >>> presenter.is_isolated
        False

        """
        self._document = document
        self._renderer = renderer
        self._isolated_selection: tuple[UUID, ...] = ()
        self._wireframe = wireframe
        self.cutting_planes: tuple[CuttingPlane, ...] = ()
        self._drawing = self._draw((), wireframe=wireframe, planes=self.cutting_planes)

    @property
    def drawing(self) -> SceneDrawing:
        """The most recently prepared scene geometry.

        Returns
        -------
        SceneDrawing
            The most recently prepared scene geometry.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> presenter.drawing.vertices.shape
        (0, 6)

        """
        return self._drawing

    @property
    def is_isolated(self) -> bool:
        """Whether the drawing is limited to an isolated selection.

        Returns
        -------
        bool
            Whether the drawing is limited to an isolated selection.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> presenter.is_isolated
        False

        """
        return bool(self._isolated_selection)

    def isolate(self, selection: tuple[UUID, ...]) -> bool:
        """Isolate the drawable selection, or restore the full drawing for an empty selection.

        Parameters
        ----------
        selection
            The selected scene occurrence identifiers.

        Returns
        -------
        bool
            Whether isolation required a new drawing.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> occurrence = scene.add(Point(0, 0, 0), name="Marker")
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> presenter.isolate((occurrence.guid,))
        True

        """
        drawing = self._draw(selection, wireframe=self._wireframe, planes=self.cutting_planes)
        if selection and not drawing.object_guids:
            return False
        self._isolated_selection = selection
        self._drawing = drawing
        return True

    def set_wireframe(self, wireframe: bool) -> bool:
        """Change how faces are represented in the current drawing.

        Parameters
        ----------
        wireframe
            Whether to represent faces with their outlines.

        Returns
        -------
        bool
            Whether a new drawing was prepared.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> presenter.set_wireframe(True)
        True

        """
        if self._wireframe == wireframe:
            return False
        self._drawing = self._draw(self._isolated_selection, wireframe=wireframe, planes=self.cutting_planes)
        self._wireframe = wireframe
        return True

    def set_cutting_planes(self, planes: Iterable["CuttingPlane"]) -> None:
        """Copy the plane list and prepare the drawing before replacing it.

        Parameters
        ----------
        planes
            The ordered viewport entries, including disabled planes.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> from compas_desktop import CuttingPlane
        >>> scene = Scene(context="ViewerPrototype")
        >>> _ = scene.add(Point(0, 0, 1))
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> presenter.set_cutting_planes([CuttingPlane(Plane.worldXY(), CutMode.CLIP, "Level cut")])
        >>> presenter.drawing.object_guids
        frozenset()

        """
        copies = []
        guids = set()
        for entry in planes:
            plane = entry.plane
            if entry.guid in guids:
                raise ValueError("Cutting planes must have unique identifiers.")
            if not all(isfinite(value) for value in (*plane.point, *plane.normal)) or not any(plane.normal):
                raise ValueError("The cutting plane needs a finite point and a finite nonzero normal.")
            guids.add(entry.guid)
            copies.append(replace(entry, plane=Plane(plane.point, plane.normal), mode=CutMode(entry.mode)))
        self._drawing = self._draw(self._isolated_selection, wireframe=self._wireframe, planes=copies)
        self.cutting_planes = tuple(copies)

    def drawing_for_cut(self, plane: "CuttingPlane") -> SceneDrawing:
        """Prepare a single cut for export with the current visibility and isolation.

        Parameters
        ----------
        plane
            The plane to export. Disabled planes can also be exported.

        Returns
        -------
        SceneDrawing
            The section outlines or the clipped drawing for the requested plane.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> from compas.scene import Scene
        >>> from compas_desktop import CuttingPlane
        >>> scene = Scene(context="ViewerPrototype")
        >>> box = scene.add(Box(2, 2, 2))
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> plane = CuttingPlane(Plane.worldXY(), CutMode.SECTION, "Level", enabled=False)
        >>> presenter.drawing_for_cut(plane).object_guids == {box.guid}
        True

        """
        return self._draw(self._isolated_selection, wireframe=self._wireframe, planes=(replace(plane, enabled=True),))

    def refresh(self, change: DocumentChange) -> bool:
        """Return whether the viewport needs new drawing data.

        Parameters
        ----------
        change
            The part of the working document that changed.

        Returns
        -------
        bool
            Whether the viewport must upload a new drawing.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> presenter.refresh(DocumentChange.SCENE)
        True

        """
        if change is not DocumentChange.SCENE:
            return False
        objects = self._document.scene.object_store
        self._isolated_selection = tuple(guid for guid in self._isolated_selection if guid in objects)
        self._drawing = self._draw(self._isolated_selection, wireframe=self._wireframe, planes=self.cutting_planes)
        return True

    def highlighted_objects(self, selection: Iterable[UUID]) -> tuple[UUID, ...]:
        """Resolve selected objects and selected groups to drawable occurrence GUIDs.

        Parameters
        ----------
        selection
            The selected scene occurrence identifiers.

        Returns
        -------
        tuple[UUID, ...]
            The drawable occurrence GUIDs, ordered by the expanded selection.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> group = scene.add_group("Assembly")
        >>> occurrence = group.add(Point(0, 0, 0))
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> highlighted = presenter.highlighted_objects((group.guid,))
        >>> highlighted == (occurrence.guid,)
        True

        """
        drawn = self._drawing.object_guids
        return tuple(guid for guid in self._expanded_selection(selection) if guid in drawn)

    def _draw(self, selection: tuple[UUID, ...], *, wireframe: bool, planes: Iterable["CuttingPlane"]) -> SceneDrawing:
        """Draw the scene with the requested isolation and viewport cuts.

        Parameters
        ----------
        selection
            The selected scene occurrence identifiers.
        wireframe
            Whether to prepare face outlines instead of filled triangles.
        planes
            The stored planes and their display settings.

        Returns
        -------
        SceneDrawing
            The prepared drawing using the current visibility and isolation filter.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> group = scene.add_group("Assembly")
        >>> occurrence = group.add(Point(0, 0, 0))
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> drawing = presenter._draw((group.guid,), wireframe=True, planes=())
        >>> drawing.object_guids == frozenset({occurrence.guid})
        True

        """
        include = frozenset(self._expanded_selection(selection)) if selection else None
        cuts = tuple(entry for entry in planes if entry.enabled)
        return self._renderer.draw(self._document.scene, include=include, wireframe=wireframe, cuts=cuts)

    def _expanded_selection(self, selection: Iterable[UUID]) -> tuple[UUID, ...]:
        """Expand selected groups to occurrences in scene order.

        Parameters
        ----------
        selection
            The selected scene occurrence identifiers.

        Returns
        -------
        tuple[UUID, ...]
            The unique occurrence GUIDs for the selection and its descendants.

        Examples
        --------
        >>> from compas.geometry import Point
        >>> from compas.scene import Scene
        >>> scene = Scene(context="ViewerPrototype")
        >>> group = scene.add_group("Assembly")
        >>> occurrence = group.add(Point(0, 0, 0))
        >>> presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())
        >>> occurrence_ids = presenter._expanded_selection((group.guid,))
        >>> occurrence.guid in occurrence_ids
        True

        """
        scene = self._document.scene
        result = {}
        for guid in selection:
            obj = scene.object(guid)
            if isinstance(obj, Group):
                for child in obj.descendants:
                    result[child.guid] = None
            else:
                result[guid] = None
        return tuple(result)
