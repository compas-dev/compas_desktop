"""Register distance, area, and volume measurements in the standard UI."""

from functools import partial
from typing import TYPE_CHECKING
from typing import Literal

from PySide6.QtWidgets import QMessageBox

from ..analysis import object_area
from ..analysis import object_volume
from ..extensions import Action
from ..extensions import ExtensionRegistry

if TYPE_CHECKING:
    from ..viewer import Viewer


def register_analysis_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register the standard measurement commands.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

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
        Action("viewer.measure_area", "Measure Area…", partial(_measure_selected, "Area"), enabled=_single_selection),
        Action("viewer.measure_volume", "Measure Volume…", partial(_measure_selected, "Volume"), enabled=_single_selection),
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


def _measure_selected(kind: Literal["Area", "Volume"], viewer: "Viewer") -> None:
    """Report the requested measurement for the current single selection.

    Parameters
    ----------
    kind
        The quantity to measure.
    viewer
        The Viewer that owns the selection and results dialog.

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
        if kind == "Area":
            area, estimated = object_area(occurrence)
            label = "Estimated area" if estimated else "Area"
            result = f"{label}  {area:.8g} scene units²"
        else:
            volume = object_volume(occurrence)
            result = f"Volume  {volume:.8g} scene units³"
    except (ValueError, RuntimeError, NotImplementedError) as error:
        result = str(error)
    QMessageBox.information(viewer.window, title, result)
