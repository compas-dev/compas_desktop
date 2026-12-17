"""Collect the inputs for adding annotations from the menu."""

from typing import TYPE_CHECKING
from typing import Literal

from compas.scene import ArrowAnnotation
from compas.scene import SceneAnnotation
from compas.scene import TextAnnotation

from .geometry_dialog import GeometryDialog
from .geometry_dialog import GeometryForm
from .geometry_dialog import _xyz

if TYPE_CHECKING:
    from ..viewer import Viewer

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
