"""Register distance, area, and volume measurements in the standard UI."""

from functools import partial
from typing import TYPE_CHECKING
from typing import Literal

from PySide6.QtWidgets import QMessageBox

from ..analysis import geometry_area
from ..analysis import geometry_volume
from ..extensions import Action
from ..extensions import ExtensionRegistry
from ..extensions import Menu

if TYPE_CHECKING:
    from collections.abc import Callable

    from compas.data import Data
    from compas.geometry import Transformation
    from compas.scene import SceneObject

    from ..viewer import Viewer


ANALYSIS_MENU = Menu("Analysis", ("viewer.measure_distance", "viewer.add_fixed_distance_dimension", "viewer.measure_area", "viewer.measure_volume"))
"""The standard menu for viewport and geometry measurements."""


def register_analysis_actions(
    registry: ExtensionRegistry,
    *,
    measurement_geometry: "Callable[[SceneObject], tuple[Data | None, Transformation]] | None" = None,
) -> tuple[str, ...]:
    """Register the standard measurement commands.

    Parameters
    ----------
    registry
        The registry for the current Viewer.
    measurement_geometry
        Optional resolver for the selected occurrence's geometry and its
        transformation to scene coordinates. Defaults to the bound item.

    Returns
    -------
    tuple[str, ...]
        The menu action IDs in display order.

    Examples
    --------
    >>> register_analysis_actions(ExtensionRegistry())
    ('viewer.measure_distance', 'viewer.add_fixed_distance_dimension', 'viewer.measure_area', 'viewer.measure_volume')

    """
    actions = (
        Action("viewer.measure_distance", "Measure Distance", lambda viewer: viewer.measure_distance(), checked=lambda viewer: viewer.is_measuring_distance),
        Action("viewer.add_fixed_distance_dimension", "Add Fixed Distance Dimension", lambda viewer: viewer.add_fixed_distance_dimension()),
        Action("viewer.measure_area", "Measure Area…", partial(_measure_selected, "Area", measurement_geometry=measurement_geometry), enabled=_single_selection),
        Action("viewer.measure_volume", "Measure Volume…", partial(_measure_selected, "Volume", measurement_geometry=measurement_geometry), enabled=_single_selection),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _single_selection(viewer: "Viewer") -> bool:
    """Check whether the Viewer has selected exactly one scene occurrence.

    Parameters
    ----------
    viewer
        The Viewer that owns the selection.

    Returns
    -------
    bool
        Whether exactly one occurrence is selected.

    Examples
    --------
    >>> viewer.select_object(object_guid)  # doctest: +SKIP
    >>> _single_selection(viewer)  # doctest: +SKIP
    True

    """
    return len(viewer.selected_object_guids) == 1


def _measure_selected(
    kind: Literal["Area", "Volume"],
    viewer: "Viewer",
    *,
    measurement_geometry: "Callable[[SceneObject], tuple[Data | None, Transformation]] | None",
) -> None:
    """Report the requested measurement for the current single selection.

    Parameters
    ----------
    kind
        The quantity to measure.
    viewer
        The Viewer that owns the selection and results dialog.
    measurement_geometry
        Resolve application-specific geometry and placement when supplied.

    Examples
    --------
    Select a solid in the Viewer and choose Measure Volume.

    >>> viewer.run_action("viewer.measure_volume")  # doctest: +SKIP

    """
    if not _single_selection(viewer):
        return
    occurrence = viewer.scene.object_store[viewer.selected_object_guids[0]]
    title = f"Measure {kind}"
    try:
        item, transform = measurement_geometry(occurrence) if measurement_geometry is not None else (occurrence.item, occurrence.worldtransformation)
        if kind == "Area":
            area, estimated = geometry_area(item, transform)
            label = "Estimated area" if estimated else "Area"
            result = f"{label}  {area:.8g} scene units²"
        else:
            volume = geometry_volume(item, transform)
            result = f"Volume  {volume:.8g} scene units³"
    except (ValueError, RuntimeError, NotImplementedError) as error:
        result = str(error)
    QMessageBox.information(viewer.window, title, result)
