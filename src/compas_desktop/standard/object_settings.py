"""Build Object Settings from the editable attributes declared by Core."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from compas.geometry import GaussianSplats
from compas.scene import SceneObject

from ..editor import SetObjectAttribute
from .mesh_colormap_dialog import selected_mesh
from .mesh_colormap_dialog import show_mesh_colormap
from .object_setting_field import FieldKind
from .object_setting_field import ObjectSettingField
from .object_setting_field import field_kind
from .transformation_settings import TransformationSettings

if TYPE_CHECKING:
    from ..viewer import Viewer


class ObjectSettings(QWidget):
    """Edit the Core attributes shared by the current selection.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> panel = ObjectSettings(viewer)  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Create the settings panel and subscribe to Viewer changes.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.

        Examples
        --------
        >>> panel = ObjectSettings(viewer)  # doctest: +SKIP

        """
        super().__init__()
        self.setObjectName("viewerObjectSettings")
        self.setAccessibleName("Object Settings")
        self._viewer = viewer
        self._selected: tuple[SceneObject, ...] = ()
        self._fields: dict[str, ObjectSettingField] = {}
        self._empty = QLabel("Select objects to edit their settings.")
        self._info = QLabel()
        self._info.setWordWrap(True)
        self._error = QLabel()
        self._error.setObjectName("objectSettingsError")
        self._error.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._empty)
        self._groups: dict[str, tuple[QGroupBox, QFormLayout]] = {}
        for title in ("Info", "Visibility", "Color", "Display"):
            group = QGroupBox(title)
            form = QFormLayout(group)
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            self._groups[title] = group, form
            layout.addWidget(group)
        self._transformations = TransformationSettings(self._apply, self._show_error)
        layout.insertWidget(2, self._transformations)
        self._groups["Info"][1].addRow("Type", self._info)
        self._colormap = QPushButton("Color Map…")
        self._colormap.setObjectName("object.meshColormap")
        self._colormap.clicked.connect(lambda: show_mesh_colormap(self._viewer))
        self._groups["Color"][1].addRow(self._colormap)
        layout.addWidget(self._error)
        layout.addStretch()
        viewer.selection_changed.connect(self.refresh)
        viewer.scene_refreshed.connect(self.refresh)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Resolve common display fields and refresh the mesh colormap control.

        Read editable field declarations once per occurrence class.

        Examples
        --------
        >>> panel.refresh()  # doctest: +SKIP

        """
        objects = tuple(self._viewer.scene.object(guid) for guid in self._viewer.selected_object_guids)
        if objects != self._selected:
            self._show_error("")
        self._selected = objects
        object_types = tuple(type(obj) for obj in objects)
        classes = dict.fromkeys(object_types)
        editable = {cls: cls.editable_attributes() for cls in classes}
        has_splats = any(isinstance(obj.item, GaussianSplats) for obj in objects)
        excluded = {"transformation", "color"} if has_splats else {"transformation"}
        state_types = {cls: {field.attribute: field.value_type for fields in cls.scene_state_fields().values() for field in fields} for cls in classes}
        schema: dict[str, FieldKind] = {}
        values: dict[str, list[object]] = {}
        for name in next(iter(editable.values()), ()):
            if name not in excluded and all(name in attributes for attributes in editable.values()):
                values[name] = [getattr(obj, name) for obj in objects]
                kinds: set[FieldKind] = {field_kind(value, state_types[cls].get(name, object)) for value, cls in zip(values[name], object_types, strict=True)}
                schema[name] = kinds.pop() if len(kinds) == 1 else "readonly"
        if schema != {name: field.kind for name, field in self._fields.items()}:
            self._rebuild_fields(schema)
        automatic_color = [getattr(obj, "automatic_color", None) for obj in objects]
        for name, field in self._fields.items():
            automatic_colors = [resolve(name) if resolve is not None else None for resolve in automatic_color] if field.kind in {"color", "color_dict"} else None
            field.set_values(values[name], automatic_colors=automatic_colors)
        self._transformations.set_values([obj.transformation for obj in objects])
        self._empty.setVisible(not objects)
        show_colormap = selected_mesh(self._viewer) is not None
        self._colormap.setVisible(show_colormap)
        self._info.setText(", ".join(dict.fromkeys("GaussianSplats" if isinstance(obj.item, GaussianSplats) else type(obj).__name__ for obj in objects)))
        for title, (group, form) in self._groups.items():
            hidden_rows = int(title == "Color" and not show_colormap)
            group.setVisible(bool(objects) and form.rowCount() > hidden_rows)

    def _rebuild_fields(self, schema: dict[str, FieldKind]) -> None:
        """Rebuild controls for the shared editable schema.

        Parameters
        ----------
        schema
            The shared setting names and their resolved editor control types.

        Examples
        --------
        >>> panel._rebuild_fields({"show": "boolean"})  # doctest: +SKIP

        """
        for name, field in self._fields.items():
            self._groups[_section(name, field.kind)][1].removeRow(field)
        self._fields = {}
        for name in sorted(schema, key=lambda name: name == "opacity"):
            kind = schema[name]
            field = ObjectSettingField(name, kind, self._apply, self._show_error)
            self._fields[name] = field
            section = _section(name, kind)
            _, form = self._groups[section]
            if section == "Info":
                form.insertRow(0, field.label, field)
            else:
                form.addRow(field.label, field)

    def _apply(self, name: str, values: list[object]) -> None:
        """Submit one undoable attribute edit for the selection.

        Parameters
        ----------
        name
            The shared attribute to change on the selection.
        values
            One value per selected scene occurrence, in selection order.

        Examples
        --------
        One value for the single selected object.

        >>> panel._apply("show", [False])  # doctest: +SKIP

        """
        changes = {obj.guid: value for obj, value in zip(self._selected, values, strict=True)}
        label = "Transformation" if name == "transformation" else self._fields[name].label
        self._viewer.editor.execute(SetObjectAttribute(name, changes), label=f"Object Settings · {label}")
        self._show_error("")
        self.refresh()

    def _show_error(self, message: str) -> None:
        """Display a validation error beside the settings.

        Parameters
        ----------
        message
            The error text to show, or an empty string to clear it.

        Examples
        --------
        >>> panel._show_error("Enter a valid number.")  # doctest: +SKIP

        """
        self._error.setText(message)
        self._error.setVisible(bool(message))


def _section(name: str, kind: FieldKind) -> str:
    """Choose the group for a field in Object Settings.

    Parameters
    ----------
    name
        The name to use.
    kind
        The editor control type inferred from the Core attribute.

    Returns
    -------
    str
        The title of the settings group containing this control.

    Examples
    --------
    >>> _section("face_color", "color_dict")
    'Color'

    """
    if name == "name":
        return "Info"
    if name == "show" or name.startswith(("show_", "hide_")) or kind in {"components", "keys"}:
        return "Visibility"
    if name == "opacity" or kind in {"color", "color_dict"}:
        return "Color"
    return "Display"
