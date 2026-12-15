"""Collect the inputs for adding annotations from the menu."""

from collections import Counter
from collections.abc import Iterator
from json import JSONDecodeError
from json import dumps
from json import loads
from typing import TYPE_CHECKING
from typing import Literal

from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QMessageBox

from compas.datastructures import Graph
from compas.datastructures import Mesh
from compas.datastructures import VolMesh
from compas.geometry import Line
from compas.geometry import Point
from compas.scene import ArrowAnnotation
from compas.scene import ComponentAnchor
from compas.scene import DimensionStyle
from compas.scene import DistanceDimension
from compas.scene import SceneAnnotation
from compas.scene import TextAnnotation

from .geometry_dialog import GeometryDialog
from .geometry_dialog import GeometryForm
from .geometry_dialog import _xyz

if TYPE_CHECKING:
    from compas.scene import SceneObject
    from compas.scene.annotations import ComponentKey

    from ..viewer import Viewer

type AnchorItem = Point | Line | Graph | Mesh | VolMesh

_FORMS = {
    "text": GeometryForm(
        "text",
        "Text Annotation",
        (("Text", "Annotation"), ("Anchor (X, Y, Z)", "0, 0, 0")),
        lambda values: TextAnnotation(values[0], _xyz(values[1])),
    ),
    "arrow": GeometryForm(
        "arrow",
        "Arrow Annotation",
        (("Start (X, Y, Z)", "0, 0, 0"), ("End (X, Y, Z)", "1, 0, 0")),
        lambda values: ArrowAnnotation(_xyz(values[0]), _xyz(values[1])),
    ),
}


def add_annotation(kind: Literal["text", "arrow"], viewer: "Viewer") -> None:
    """Prompt for a text or arrow annotation and select it on acceptance.

    Parameters
    ----------
    kind
        The annotation type to create.
    viewer
        The Viewer receiving the new annotation.

    Examples
    --------
    >>> viewer.run_action("annotations.add_text")  # doctest: +SKIP

    """
    dialog = GeometryDialog(viewer.window, _FORMS[kind])
    if dialog.exec() and isinstance(dialog.item, (TextAnnotation, ArrowAnnotation)):
        entry = SceneAnnotation(dialog.item)
        viewer.add_annotation(entry)
        viewer.select_annotations((entry.guid,))


def _anchor_objects(viewer: "Viewer") -> "Iterator[tuple[SceneObject, AnchorItem]]":
    """Find scene occurrences that expose stable dimension anchor points.

    Parameters
    ----------
    viewer
        The Viewer supplying the scene occurrences.

    Returns
    -------
    Iterator[tuple[SceneObject, AnchorItem]]
        Occurrences paired with their bound anchor-capable items.

    Examples
    --------
    >>> objects = tuple(_anchor_objects(viewer))  # doctest: +SKIP

    """
    scene = viewer.scene
    items = scene.item_store
    for occurrence in scene.objects:
        item = items.get(occurrence.item_guid) if occurrence.item_guid is not None else None
        if isinstance(item, (Point, Line, Graph, Mesh, VolMesh)):
            yield occurrence, item


def can_add_associative_dimension(viewer: "Viewer") -> bool:
    """Check whether the scene can supply associative dimension anchors.

    Parameters
    ----------
    viewer
        The Viewer supplying the scene.

    Returns
    -------
    bool
        Whether an anchor-capable occurrence is available.

    Examples
    --------
    >>> can_add_associative_dimension(viewer)  # doctest: +SKIP

    """
    return next(_anchor_objects(viewer), None) is not None


def add_associative_dimension(viewer: "Viewer") -> None:
    """Create a distance dimension that follows two scene components.

    Parameters
    ----------
    viewer
        The Viewer receiving the dimension.

    Examples
    --------
    >>> viewer.run_action("annotations.add_associative")  # doctest: +SKIP

    """
    sources = tuple(_anchor_objects(viewer))
    if not sources:
        return
    labels = tuple(f"{occurrence.name} ({type(item).__name__})" for occurrence, item in sources)
    counts = Counter(labels)
    choices = {f"{label} — {occurrence.guid}" if counts[label] > 1 else label: (occurrence, item) for label, (occurrence, item) in zip(labels, sources, strict=True)}
    first = _choose_anchor(viewer, choices, "First anchor", 0)
    if first is None:
        return
    second = _choose_anchor(viewer, choices, "Second anchor", min(1, len(choices) - 1))
    if second is None:
        return
    item = DistanceDimension(first, second)
    entry = SceneAnnotation(item, name="Associative distance dimension", style=DimensionStyle(label_offset=18))
    viewer.add_annotation(entry)
    viewer.select_annotations((entry.guid,))


def _choose_anchor(
    viewer: "Viewer",
    choices: "dict[str, tuple[SceneObject, AnchorItem]]",
    label: str,
    current: int,
) -> ComponentAnchor | None:
    """Collect and validate an occurrence and its point, node, or vertex.

    Parameters
    ----------
    viewer
        The Viewer containing the source occurrences.
    choices
        Display names and their bound scene occurrences.
    label
        The title of the anchor prompt.
    current
        The initially selected occurrence index.

    Returns
    -------
    ComponentAnchor | None
        The resolved semantic anchor, or None after cancellation.

    Examples
    --------
    >>> anchor = _choose_anchor(viewer, choices, "First anchor", 0)  # doctest: +SKIP

    """
    name, accepted = QInputDialog.getItem(viewer.window, label, "Scene object", list(choices), current=current, editable=False)
    if not accepted:
        return None
    occurrence, item = choices[name]
    if isinstance(item, Point):
        return ComponentAnchor(occurrence.guid, "point")
    if isinstance(item, Line):
        parameter, accepted = QInputDialog.getDouble(viewer.window, label, "Line parameter (0 to 1)", 0.0, 0.0, 1.0, 4)
        return ComponentAnchor(occurrence.guid, "line", parameter=parameter) if accepted else None

    if isinstance(item, Graph):
        kind = "node"
        default = next(iter(item.nodes()), None)
    else:
        kind = "vertex"
        default = next(iter(item.vertices()), None)
    if default is None:
        QMessageBox.information(viewer.window, label, f"The selected object has no {kind} keys.")
        return None
    while True:
        key_text, accepted = QInputDialog.getText(viewer.window, label, f"{kind.capitalize()} key (use quotes for text keys)", text=dumps(default))
        if not accepted:
            return None
        try:
            key = _component_key(loads(key_text))
        except (JSONDecodeError, ValueError):
            key = key_text
        for candidate in dict.fromkeys((key, key_text)):
            anchor = ComponentAnchor(occurrence.guid, kind, component=candidate)
            if anchor.resolve(viewer.scene) is not None:
                return anchor
        QMessageBox.warning(viewer.window, label, f"The selected object has no {kind} with that key.")


def _component_key(value: object) -> "ComponentKey":
    """Convert a JSON key to the Core scalar or tuple representation.

    Parameters
    ----------
    value
        The decoded number, text, or array.

    Returns
    -------
    ComponentKey
        The stable key passed to a component anchor.

    Examples
    --------
    >>> _component_key(["row", 2])
    ('row', 2)

    """
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        return value
    if isinstance(value, list):
        return tuple(_component_key(item) for item in value)
    raise ValueError("Enter an integer, text, or an array of key parts.")
