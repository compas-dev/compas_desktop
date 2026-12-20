"""Qt controls for the value types used by editable Core scene attributes."""

from collections.abc import Callable
from copy import deepcopy
from json import dumps
from json import loads
from math import isfinite
from typing import Literal

from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox
from PySide6.QtWidgets import QColorDialog
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QToolButton
from PySide6.QtWidgets import QWidget

from compas.colors import Color
from compas.colors import ColorDict
from compas.colors.color import ColorError
from compas.geometry import Point

from ..scene_setting_labels import setting_words
from .dialogs import color_swatch

FieldKind = Literal["boolean", "components", "keys", "color", "color_dict", "integer", "number", "point", "text", "readonly"]


def field_kind(value: object, declared: type[object] | tuple[type[object], ...]) -> FieldKind:
    """Choose a control using Core's declared types and current value.

    Parameters
    ----------
    value
        The input value.
    declared
        The supported type or types declared by Core for the attribute.

    Returns
    -------
    FieldKind
        The control type for the supplied Core setting.

    Examples
    --------
    >>> field_kind(True, bool)
    'boolean'

    """
    accepted = declared if isinstance(declared, tuple) else (declared,)
    if bool in accepted and list in accepted:
        return "components"
    if isinstance(value, list) and list in accepted:
        return "keys"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, ColorDict):
        return "color_dict"
    if isinstance(value, Color) or (value is None and Color in accepted):
        return "color"
    if isinstance(value, (int, float)):
        return "number" if float in accepted or isinstance(value, float) else "integer"
    if isinstance(value, Point):
        return "point"
    if isinstance(value, str):
        return "text"
    return "readonly"


def _label(name: str) -> str:
    """Turn a Core attribute name into a human-readable caption.

    Parameters
    ----------
    name
        The Python attribute name declared by Core.

    Returns
    -------
    str
        The user-facing setting label.

    Examples
    --------
    >>> _label("show_edges")
    'Show edges'
    >>> _label("pointsize")
    'Point size'
    >>> _label("uresolution")
    'U resolution'

    """
    if name == "show":
        return "Visible"
    if name == "color":
        return "Base color"
    return setting_words(name).capitalize()


def _component_keys(value: str) -> list[object]:
    """Parse component keys and normalize edge pairs to tuples.

    Parameters
    ----------
    value
        A JSON list of component keys or edge endpoint pairs.

    Returns
    -------
    list[object]
        The keys as integers, strings, or endpoint tuples.

    Examples
    --------
    >>> _component_keys("[[1, 3], [3, 5]]")
    [(1, 3), (3, 5)]

    """
    keys = loads(value)
    if not isinstance(keys, list):
        raise TypeError("Enter a list of component keys.")
    result = []
    for key in keys:
        if type(key) in (int, str):
            result.append(key)
        elif isinstance(key, list) and all(type(part) in (int, str) for part in key):
            result.append(tuple(key))
        else:
            raise ValueError("Use integers, strings, or pairs such as [1, 2] as component keys.")
    return result


class ObjectSettingField(QWidget):
    """Bind one generated control to a common Core attribute.

    Parameters
    ----------
    name
        The editable Core attribute name.
    kind
        The editor control type inferred from the Core attribute.
    apply
        Callback receiving the attribute name and one edited value per selected object.
    report_error
        The callback that displays a validation error in the settings panel.
    object_prefix
        The object-name prefix for controls in the containing inspector.
    choices
        Optional allowed values for a text setting.

    Examples
    --------
    >>> field = ObjectSettingField("show_edges", "boolean", apply_change, show_error)  # doctest: +SKIP

    """

    def __init__(
        self,
        name: str,
        kind: FieldKind,
        apply: Callable[[str, list[object]], None],
        report_error: Callable[[str], None],
        *,
        object_prefix: str = "object",
        choices: tuple[str, ...] = (),
    ) -> None:
        """Build and connect the widget for a declared setting.

        Parameters
        ----------
        name
            The editable Core attribute name.
        kind
            The editor control type inferred from the Core attribute.
        apply
            Callback receiving the attribute name and one edited value per selected object.
        report_error
            The callback that displays a validation error in the settings panel.
        object_prefix
            The object-name prefix for controls in the containing inspector.
        choices
            Optional allowed values for a text setting.

        Examples
        --------
        >>> field = ObjectSettingField("show_edges", "boolean", apply_change, show_error)  # doctest: +SKIP

        """
        super().__init__()
        self.kind: FieldKind = kind
        self.label = _label(name)
        self._name = name
        self._apply = apply
        self._report_error = report_error
        self._values: list[object] = []
        self._automatic_colors: list[Color | None] = []
        self._choices = choices
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        if choices:
            self._combo = QComboBox()
            self._combo.addItems(choices)
            self._combo.textActivated.connect(self._submit)
            control = self._combo
        elif kind == "boolean":
            self._check = QCheckBox()
            self._check.clicked.connect(self._submit)
            control = self._check
        elif kind == "readonly":
            self._summary = QLabel()
            self._summary.setWordWrap(True)
            control = self._summary
        elif kind in {"color", "color_dict"}:
            self._swatch = QToolButton()
            self._swatch.setFixedSize(24, 24)
            self._swatch.setIconSize(QSize(16, 16))
            self._swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            self._swatch.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self._swatch.clicked.connect(self._choose_color)
            control = self._swatch
        else:
            self._text = QLineEdit()
            self._text.editingFinished.connect(self._submit_text)
            control = self._text
            if kind == "components":
                self._combo = QComboBox()
                self._combo.setEditable(True)
                self._combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
                self._combo.addItems(["All", "None"])
                self._combo.setLineEdit(self._text)
                self._combo.textActivated.connect(self._submit)
                self._text.setToolTip("Show all, show none, or enter a list of component keys.")
                control = self._combo
            if kind == "keys":
                self._text.setToolTip("Enter All, component keys such as [1, 2], or edge pairs such as [[1, 2]].")
        control.setObjectName(f"{object_prefix}.{name}")
        control.setAccessibleName(self.label)
        self.setFocusProxy(control)
        layout.addWidget(control, 0 if kind in {"color", "color_dict"} else 1)
        if kind == "color_dict":
            self._overrides = QLabel()
            layout.addWidget(self._overrides)
        if kind in {"color", "color_dict"}:
            self._auto = QToolButton()
            self._auto.setText("Auto")
            self._auto.setObjectName(f"{object_prefix}.{name}.auto")
            self._auto.setAccessibleName(f"Use automatic {self.label.lower()}")
            self._auto.setToolTip("Use the color derived from the base color.")
            self._auto.clicked.connect(lambda: self._submit(None))
            self._auto.hide()
            layout.addWidget(self._auto)
            layout.addStretch()

    def set_values(self, values: list[object], *, automatic_colors: list[Color | None] | None = None) -> None:
        """Display current or mixed values without submitting an edit.

        Parameters
        ----------
        values
            One value per selected scene occurrence, in selection order.
        automatic_colors
            The Core fallback of each color channel, when available.

        Examples
        --------
        >>> field.set_values([True, False])  # doctest: +SKIP

        """
        self._values = values
        self._automatic_colors = automatic_colors if automatic_colors is not None else [None] * len(values)
        if self.kind in {"color", "color_dict"}:
            self._refresh_swatch()
            return
        if self.kind == "boolean":
            mixed = any(value != values[0] for value in values[1:])
            with QSignalBlocker(self._check):
                self._check.setTristate(mixed)
                self._check.setCheckState(Qt.CheckState.PartiallyChecked if mixed else (Qt.CheckState.Checked if values[0] else Qt.CheckState.Unchecked))
            return
        texts = [self._display(value) for value in values]
        mixed = any(text != texts[0] for text in texts[1:])
        if self.kind == "readonly":
            self._summary.setText("Mixed" if mixed else texts[0])
            return
        if self._choices:
            with QSignalBlocker(self._combo):
                self._combo.setCurrentIndex(-1 if mixed else self._combo.findText(texts[0]))
            return
        with QSignalBlocker(self._text):
            if self.kind == "components":
                with QSignalBlocker(self._combo):
                    self._combo.setCurrentIndex(-1 if mixed else self._combo.findText(texts[0]))
            self._text.setPlaceholderText("Mixed" if mixed else "")
            self._text.setText("" if mixed else texts[0])
            self._text.setModified(False)

    def _refresh_swatch(self) -> None:
        """Display the common color or a split swatch for mixed colors.

        Examples
        --------
        Refresh a color field.

        >>> field.set_values([Color.red(), Color.blue()])  # doctest: +SKIP

        """
        names = tuple(dict.fromkeys(self._display(value if value is not None else automatic) for value, automatic in zip(self._values, self._automatic_colors, strict=True)))
        colors = [QColor(name or "gray") for name in names[:2]]
        self._swatch.setIcon(color_swatch(*colors))
        value = "Mixed colors" if len(names) > 1 else next(iter(names), "") or "No color set"
        self._swatch.setAccessibleDescription(value)
        tooltip = f"{self.label} ({value})"
        can_inherit = bool(self._automatic_colors) and all(color is not None for color in self._automatic_colors)
        self._auto.setVisible(can_inherit)
        if can_inherit:
            inherited = [getattr(previous, "default_override", previous) is None for previous in self._values]
            self._auto.setEnabled(not all(inherited))
            tooltip += "\nAutomatic color" if all(inherited) else "\nMixed automatic and authored colors" if any(inherited) else "\nAuthored color"
        if self.kind == "color_dict":
            counts = {len(previous) for previous in self._values if isinstance(previous, ColorDict)}
            count = next(iter(counts)) if len(counts) == 1 else None
            self._overrides.setText("Mixed overrides" if count is None else f"{count} overrides" if count else "")
            tooltip += "\nClick to edit the default color. Per-component colors are preserved."
        self._swatch.setToolTip(tooltip)

    def _display(self, value: object) -> str:
        """Convert a stored setting to the text shown in its control.

        Parameters
        ----------
        value
            The input value.

        Returns
        -------
        str
            The human-readable representation of the stored value.

        Examples
        --------
        >>> label = field._display(Color.red())  # doctest: +SKIP

        """
        if isinstance(value, ColorDict):
            return value.default.hex
        if isinstance(value, Color):
            return value.hex
        if isinstance(value, Point):
            return dumps(list(value))
        if self.kind == "keys":
            return dumps(value) if value else "All"
        if self.kind == "components":
            return ("All" if value else "None") if isinstance(value, bool) else dumps(value)
        return "" if value is None else str(value)

    def _submit_text(self) -> None:
        """Apply an edit when the user changed the text field.

        Examples
        --------
        The editingFinished slot uses the modified text.

        >>> field._submit_text()  # doctest: +SKIP

        """
        if self._text.isModified():
            self._submit(self._text.text())

    def _choose_color(self) -> None:
        """Open the picker for the current swatch and apply the accepted color.

        Examples
        --------
        Open the picker for a color field.

        >>> field._choose_color()  # doctest: +SKIP

        """
        previous = self._values[0] if self._values[0] is not None else self._automatic_colors[0]
        color = QColorDialog.getColor(QColor(self._display(previous)), self, self.label)
        if color.isValid():
            self._submit(color)

    def _submit(self, value: str | bool | QColor | None) -> None:
        """Convert a control edit and apply it across the selection.

        Parameters
        ----------
        value
            The input value, or None to restore automatic color.

        Examples
        --------
        Submit a checked value for a boolean field.

        >>> field._submit(True)  # doctest: +SKIP

        """
        try:
            values: list[object]
            if value is None:
                values = []
                for previous in self._values:
                    if isinstance(previous, ColorDict):
                        inherited = deepcopy(previous)
                        inherited.default = None
                        values.append(inherited)
                    else:
                        values.append(None)
            elif isinstance(value, (str, bool)):
                parsed = self._parse(value)
                values = [parsed] * len(self._values)
            else:
                rgb = Color.from_rgb255(value.red(), value.green(), value.blue()).rgb
                values = [
                    self._replace_color(previous if previous is not None else automatic, rgb) for previous, automatic in zip(self._values, self._automatic_colors, strict=True)
                ]
            self._apply(self._name, values)
        except (ColorError, ValueError, TypeError, LookupError) as error:
            self.set_values(self._values, automatic_colors=self._automatic_colors)
            self._report_error(f"{self.label} — {error}")

    def _parse(self, value: str | bool) -> object:
        """Parse text or a checkbox state for this field kind.

        Parameters
        ----------
        value
            The input value.

        Returns
        -------
        object
            The editable value parsed for the control's field kind.

        Examples
        --------
        Parse a number field.

        >>> width = field._parse("2.5")  # doctest: +SKIP

        """
        if self.kind == "keys" and str(value).strip().casefold() == "all":
            return []
        if self.kind == "components":
            mode = str(value).strip().casefold()
            if mode in {"all", "none"}:
                return mode == "all"
        if self.kind in {"components", "keys"}:
            return _component_keys(str(value).strip())
        if self.kind == "point":
            coordinates = loads(str(value))
            error_message = "Enter three finite coordinates as [x, y, z]."
            if not isinstance(coordinates, list) or len(coordinates) != 3 or any(type(coordinate) not in (int, float) for coordinate in coordinates):
                raise ValueError(error_message)
            try:
                point = Point(*coordinates)
            except OverflowError as error:
                raise ValueError(error_message) from error
            if not all(isfinite(coordinate) for coordinate in point):
                raise ValueError(error_message)
            return point
        if self.kind == "integer":
            return int(value)
        if self.kind == "number":
            number = float(value)
            if not isfinite(number):
                raise ValueError("Enter a finite number.")
            if self._name == "opacity" and not 0 <= number <= 1:
                raise ValueError("Enter a value between 0 and 1.")
            return number
        return value

    @staticmethod
    def _replace_color(previous: object, rgb: tuple[float, float, float]) -> Color | ColorDict:
        """Replace the visible default color while retaining alpha and component overrides.

        Parameters
        ----------
        previous
            The previous value of the edited Core color attribute.
        rgb
            The new color as normalized red, green, and blue components.

        Returns
        -------
        Color | ColorDict
            The replacement color value, including any existing per-component overrides.

        Examples
        --------
        >>> updated = ObjectSettingField._replace_color(Color.red(), (0.0, 0.0, 1.0))
        >>> updated == Color.blue()
        True

        """
        if isinstance(previous, ColorDict):
            result = deepcopy(previous)
            result.default = Color(*rgb, previous.default.a)
            return result
        return Color(*rgb, previous.a if isinstance(previous, Color) else 1.0)
