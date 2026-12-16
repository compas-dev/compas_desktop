"""Edit the Core data and presentation of a selected annotation or group."""

from dataclasses import replace
from typing import TYPE_CHECKING
from typing import NamedTuple

from PySide6.QtCore import Qt
from PySide6.QtCore import Slot
from PySide6.QtWidgets import QGridLayout
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from compas.colors import Color
from compas.geometry import Point
from compas.geometry import Vector
from compas.scene import ArrowAnnotation
from compas.scene import DistanceDimension
from compas.scene import DistanceDimensionLayout
from compas.scene import TextAnnotation
from compas.scene.exceptions import SceneItemNotBoundError

from ..editor.annotation_commands import SetAnnotationGroups
from ..editor.annotation_commands import SetAnnotationPresentation
from ..editor.annotation_commands import SetAnnotationValue
from .object_setting_field import ObjectSettingField

if TYPE_CHECKING:
    from uuid import UUID

    from ..editor.annotation_commands import AnnotationValueOwner
    from ..viewer import Viewer
    from .object_setting_field import FieldKind


class _Setting(NamedTuple):
    """Describe a setting control and its current value.

    Examples
    --------
    >>> _Setting("show", "Visible", "boolean", True).value
    True

    """

    name: str
    label: str
    kind: "FieldKind"
    value: object
    choices: tuple[str, ...] = ()


class AnnotationSettings(QWidget):
    """Show the editable settings of one selected annotation or group.

    Parameters
    ----------
    viewer
        The Viewer that owns the annotation selection and edit history.

    Examples
    --------
    >>> settings = AnnotationSettings(viewer)  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Initialize the inspector and track selection and document changes.

        Parameters
        ----------
        viewer
            The Viewer that owns the working scene.

        Examples
        --------
        >>> settings = AnnotationSettings(viewer)  # doctest: +SKIP

        """
        super().__init__()
        self.setObjectName("viewerAnnotationSettings")
        self.setAccessibleName("Annotation Settings")
        self._viewer = viewer
        self._fields: dict[str, ObjectSettingField] = {}
        self._entry_guid: UUID | None = None
        self._message = QLabel("Select an annotation to edit its settings.")
        self._message.setWordWrap(True)
        self._error = QLabel()
        self._error.setObjectName("annotationSettingsError")
        self._error.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._message)
        self._section_layout = QVBoxLayout()
        layout.addLayout(self._section_layout)
        layout.addWidget(self._error)
        self._show_error("")
        viewer.annotation_selection_changed.connect(self._selection_changed)
        viewer.scene_refreshed.connect(self.refresh)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Reload the selected settings in their titled groups.

        Each group has two equally stretched columns. Wrapped labels
        determine the height of their rows alongside the controls.

        Examples
        --------
        >>> settings.refresh()  # doctest: +SKIP

        """
        sections = self._sections()
        fields = tuple(field for settings in sections.values() for field in settings)
        if tuple(self._fields) != tuple(field.name for field in fields):
            self._rebuild(sections)
        selection = self._viewer.selected_annotation_guids
        count = len(selection)
        self._entry_guid = selection[0] if count == 1 else None
        self._message.setText(f"{count} selected. Select one row to edit its settings." if count > 1 else "Select an annotation to edit its settings.")
        self._message.setVisible(not fields)
        for field in fields:
            self._fields[field.name].set_values([field.value])

    def _rebuild(self, sections: dict[str, tuple[_Setting, ...]]) -> None:
        """Replace the titled groups and lay out their settings.

        Parameters
        ----------
        sections
            The ordered group titles and the settings shown in each group.

        Examples
        --------
        >>> settings._rebuild({"Info": (_Setting("show", "Visible", "boolean", True),)})  # doctest: +SKIP

        """
        while self._section_layout.count():
            item = self._section_layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._fields = {}
        for title, fields in sections.items():
            group = QGroupBox(title)
            form = QGridLayout(group)
            form.setColumnStretch(0, 1)
            form.setColumnStretch(1, 1)
            for row, field in enumerate(fields):
                control = ObjectSettingField(field.name, field.kind, self._apply, self._show_error, object_prefix="annotation", choices=field.choices)
                label = QLabel(field.label)
                label.setWordWrap(True)
                policy = label.sizePolicy()
                policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
                policy.setHeightForWidth(True)
                label.setSizePolicy(policy)
                label.setBuddy(control)
                form.addWidget(label, row, 0)
                form.addWidget(control, row, 1, Qt.AlignmentFlag.AlignVCenter)
                self._fields[field.name] = control
            self._section_layout.addWidget(group)

    def _sections(self) -> dict[str, tuple[_Setting, ...]]:
        """Read the applicable settings for the selected entry or group.

        Returns
        -------
        dict[str, tuple[_Setting, ...]]
            The ordered settings sections and their current values.

        Examples
        --------
        >>> viewer.select_annotations(())  # doctest: +SKIP
        >>> settings._sections()  # doctest: +SKIP
        {}

        """
        viewer = self._viewer
        if len(viewer.selected_annotation_guids) != 1:
            return {}
        (guid,) = viewer.selected_annotation_guids
        group = next((group for group in getattr(viewer.scene, "annotation_groups", ()) if group.guid == guid), None)
        if group is not None:
            return {"Info": (_Setting("name", "Name", "text", group.name), _Setting("show", "Visible", "boolean", group.show))}
        entry = viewer.scene.annotation(guid)
        common = (_Setting("name", "Name", "text", entry.name), _Setting("show", "Visible", "boolean", entry.show))
        try:
            item = entry.item
        except SceneItemNotBoundError:
            return {"Info": common + (_Setting("type", "Type", "readonly", "Unbound annotation"),)}
        foreground = (_Setting("color", "Color", "color", getattr(entry, "color", None)),) if hasattr(entry, "color") else ()
        if isinstance(item, ArrowAnnotation):
            return {
                "Info": common + (_Setting("type", "Type", "readonly", "Arrow"),),
                **({"Appearance": foreground} if foreground else {}),
                "Alignment": (
                    _Setting("start", "Start [x, y, z]", "point", item.start),
                    _Setting("end", "End [x, y, z]", "point", item.end),
                ),
            }
        color = entry.label_background
        background = (
            _Setting("background_enabled", "Label background", "boolean", color is not None),
            _Setting("label_background", "Background color", "color", color),
            _Setting("background_opacity", "Background opacity", "number", color.a if color is not None else 0.9),
            _Setting("label_background_padding", "Background padding (px)", "number", entry.label_background_padding),
        )
        if isinstance(item, TextAnnotation):
            return {
                "Info": common
                + (
                    _Setting("type", "Type", "readonly", "Text"),
                    _Setting("text", "Text", "text", item.text),
                ),
                "Appearance": (
                    _Setting("height", "Text height", "number", item.height),
                    _Setting("height_mode", "Height mode", "text", item.height_mode, ("screen", "world")),
                )
                + foreground
                + background,
                "Alignment": (
                    _Setting("anchor", "Anchor [x, y, z]", "point", item.anchor),
                    _Setting("horizontal_alignment", "Horizontal alignment", "text", item.horizontal_alignment, ("left", "center", "right")),
                    _Setting("vertical_alignment", "Vertical alignment", "text", item.vertical_alignment, ("top", "center", "bottom")),
                ),
            }
        style = entry.style
        layout = entry.layout
        if style is None or layout is None:
            return {"Info": common}
        normal = layout.plane_normal
        return {
            "Info": common
            + (
                _Setting("type", "Type", "readonly", "Distance dimension"),
                _Setting("label", "Label override", "text", item.label),
            ),
            "Precision": (
                _Setting("unit", "Unit", "text", item.unit),
                _Setting("precision", "Decimal places", "integer", item.precision),
            ),
            "Appearance": (
                _Setting("color", "Color", "color", style.color),
                _Setting("line_width", "Line width (px)", "number", style.line_width),
                _Setting("extension_line_width", "Extension width (px)", "number", style.extension_line_width),
                _Setting("text_size", "Text size (px)", "number", style.text_size),
                _Setting("arrow_size", "Arrowhead width (px)", "number", style.arrow_size),
            )
            + background,
            "Alignment": (
                _Setting("label_offset", "Label offset (px)", "number", style.label_offset),
                _Setting("layout_offset", "Line offset (scene units)", "number", layout.offset),
                _Setting("plane_normal", "Plane normal [x, y, z]", "point", Point(normal.x, normal.y, normal.z) if normal is not None else Point(0, 0, 1)),
            ),
        }

    @Slot()
    def _selection_changed(self) -> None:
        """Clear stale validation messages when the user moves to another entry.

        Examples
        --------
        >>> settings._selection_changed()  # doctest: +SKIP

        """
        self._show_error("")
        self.refresh()

    def _apply(self, name: str, values: list[object]) -> None:
        """Commit the edited setting through Desktop's document editor.

        Parameters
        ----------
        name
            The control that was edited.
        values
            The parsed value for the selected row.

        Examples
        --------
        >>> settings._apply("show", [False])  # doctest: +SKIP

        """
        viewer = self._viewer
        guid = self._entry_guid
        if guid is None or viewer.selected_annotation_guids != (guid,):
            return
        (value,) = values
        groups = getattr(viewer.scene, "annotation_groups", ())
        group = next((group for group in groups if group.guid == guid), None)
        label = f"Annotation Settings · {name.replace('_', ' ').capitalize()}"
        if name == "name":
            value = str(value).strip()
            if not value:
                raise ValueError("Enter a name.")
        if group is not None:
            viewer.editor.execute(SetAnnotationGroups(tuple(replace(record, **{name: value}) if record.guid == guid else record for record in groups)), label=label)
        elif name in {"name", "show"}:
            entry = viewer.scene.annotation(guid)
            viewer.editor.execute(SetAnnotationPresentation(guid, str(value) if name == "name" else entry.name, bool(value) if name == "show" else entry.show), label=label)
        else:
            owner: AnnotationValueOwner = "item"
            if name in {"color", "line_width", "extension_line_width", "text_size", "arrow_size", "label_offset"}:
                owner = "entry" if name == "color" and viewer.scene.annotation(guid).style is None else "style"
            elif name in {"layout_offset", "plane_normal"}:
                layout = viewer.scene.annotation(guid).layout or DistanceDimensionLayout()
                offset = float(value) if name == "layout_offset" and isinstance(value, (float, int)) else layout.offset
                normal = Vector(value.x, value.y, value.z) if isinstance(value, Point) else layout.plane_normal
                if normal is None and offset:
                    normal = Vector(0, 0, 1)
                if normal is not None and not normal.length:
                    raise ValueError("The plane normal must be nonzero.")
                name, value, owner = "layout", DistanceDimensionLayout(offset, normal), "entry"
            elif name in {"background_enabled", "background_opacity", "label_background", "label_background_padding"}:
                owner = "entry"
                if name == "background_enabled":
                    name, value = "label_background", Color(0.1, 0.1, 0.1, 0.9) if value else None
                elif name == "background_opacity" and isinstance(value, (int, float)):
                    if not 0 <= value <= 1:
                        raise ValueError("Enter a value between 0 and 1.")
                    color = viewer.scene.annotation(guid).label_background or Color(0.1, 0.1, 0.1)
                    name, value = "label_background", Color(*color.rgb, value)
            elif name in {"label", "unit"} and isinstance(viewer.scene.annotation(guid).item, DistanceDimension):
                value = str(value).strip() or None
            viewer.editor.execute(SetAnnotationValue(guid, owner, name, value), label=label)
        self._show_error("")
        self.refresh()

    def _show_error(self, message: str) -> None:
        """Show field validation feedback next to the annotation settings.

        Parameters
        ----------
        message
            The validation message, or an empty string after a valid edit.

        Examples
        --------
        >>> settings._show_error("Enter a positive width.")  # doctest: +SKIP

        """
        self._error.setText(message)
        self._error.setVisible(bool(message))
