"""Edit the settings of one viewport cutting plane."""

from dataclasses import replace

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractSpinBox
from PySide6.QtWidgets import QColorDialog
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QDoubleSpinBox
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from compas.geometry import Plane
from compas.geometry import Vector

from ..config import CutMode
from ..config import CuttingPlane
from ..theme import RGB
from .dialogs import color_swatch


class CutPlaneSettings(QWidget):
    """Provide the same mode and plane controls in the sidebar and dialog.

    Examples
    --------
    >>> settings = CutPlaneSettings()  # doctest: +SKIP
    >>> settings.load(entry)  # doctest: +SKIP

    """

    edited = Signal()

    def __init__(self) -> None:
        """Create the fields for plane geometry, outline style, and optional fill.

        Examples
        --------
        >>> settings = CutPlaneSettings()  # doctest: +SKIP

        """
        super().__init__()
        self._entry: CuttingPlane | None = None
        self._initial_geometry: tuple[float, ...] = ()
        self._initial_weight = 0.0
        self._line_color = QColor()
        self._fill_color: QColor | None = None
        self.setObjectName("viewerCutPlaneSettings")
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self._name = QLineEdit()
        self._name.setObjectName("cuttingPlane.name")
        self._name.textChanged.connect(self.edited)
        form.addRow("Name", self._name)

        self._mode = QComboBox()
        self._mode.setObjectName("cuttingPlane.mode")
        self._mode.addItems([mode.value for mode in CutMode])
        self._mode.setToolTip("Section draws the cut. Clip also keeps the geometry opposite the normal.")
        self._mode.currentIndexChanged.connect(self.edited)
        form.addRow("Type", self._mode)

        direction = QWidget()
        normal_row = QHBoxLayout(direction)
        normal_row.setContentsMargins(0, 0, 0, 0)
        self._normal_fields: list[QDoubleSpinBox] = []
        for axis in "XYZ":
            field = QDoubleSpinBox()
            field.setObjectName(f"cuttingPlane.normal{axis}")
            field.setAccessibleName(f"Normal {axis}")
            field.setDecimals(6)
            field.setRange(-1.0, 1.0)
            field.setSingleStep(0.1)
            field.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            field.setMinimumWidth(max(64, field.fontMetrics().horizontalAdvance("-1.000000") + 8))
            field.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            field.valueChanged.connect(self.edited)
            axis_layout = QVBoxLayout()
            axis_layout.setSpacing(2)
            label = QLabel(axis)
            label.setBuddy(field)
            axis_layout.addWidget(label)
            axis_layout.addWidget(field)
            normal_row.addLayout(axis_layout)
            self._normal_fields.append(field)
        form.addRow("Normal", direction)

        self._offset = QDoubleSpinBox()
        self._offset.setObjectName("cuttingPlane.offset")
        self._offset.setDecimals(6)
        self._offset.setRange(-1e15, 1e15)
        self._offset.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self._offset.setToolTip("Signed distance from the world origin along the unit normal, in scene units.")
        self._offset.valueChanged.connect(self.edited)
        form.addRow("Offset", self._offset)

        flip = QPushButton("Reverse Normal")
        flip.clicked.connect(self.reverse_normal)
        form.addRow("", flip)

        self._line_weight = QDoubleSpinBox()
        self._line_weight.setObjectName("cuttingPlane.lineWeight")
        self._line_weight.setDecimals(3)
        self._line_weight.setRange(0.001, 1000.0)
        self._line_weight.setSingleStep(0.5)
        self._line_weight.setSuffix(" px")
        self._line_weight.valueChanged.connect(self.edited)
        form.addRow("Line Weight", self._line_weight)

        self._line_swatch = QPushButton()
        self._line_swatch.setObjectName("cuttingPlane.lineColor")
        self._line_swatch.setAccessibleName("Section line color")
        self._line_swatch.clicked.connect(lambda: self._choose_color(fill=False))
        form.addRow("Line Color", self._line_swatch)

        fill = QWidget()
        fill_row = QHBoxLayout(fill)
        fill_row.setContentsMargins(0, 0, 0, 0)
        self._fill_swatch = QPushButton()
        self._fill_swatch.setObjectName("cuttingPlane.fillColor")
        self._fill_swatch.setAccessibleName("Closed section fill color")
        self._fill_swatch.clicked.connect(lambda: self._choose_color(fill=True))
        self._clear_fill = QPushButton("Clear")
        self._clear_fill.setAccessibleName("Clear section fill color")
        self._clear_fill.clicked.connect(self._remove_fill)
        fill_row.addWidget(self._fill_swatch, stretch=1)
        fill_row.addWidget(self._clear_fill)
        form.addRow("Fill Color", fill)

    @property
    def value(self) -> CuttingPlane | None:
        """The edited plane entry, or None while required fields are invalid.

        Examples
        --------
        >>> settings.load(entry)  # doctest: +SKIP
        >>> settings.value.name == entry.name  # doctest: +SKIP
        True

        """
        entry = self._entry
        name = self._name.text().strip()
        x, y, z = (field.value() for field in self._normal_fields)
        offset = self._offset.value()
        if entry is None or not name or not any((x, y, z)):
            return None
        plane = entry.plane
        if (x, y, z, offset) != self._initial_geometry:
            normal = Vector(x, y, z).unitized()
            plane = Plane(normal * offset, normal)
        weight = self._line_weight.value()
        line = self._line_color
        fill = self._fill_color
        line_color: RGB = entry.line_color if line == QColor.fromRgbF(*entry.line_color) else (line.redF(), line.greenF(), line.blueF())
        fill_color: RGB | None = None
        if fill is not None:
            fill_color = entry.fill_color if entry.fill_color is not None and fill == QColor.fromRgbF(*entry.fill_color) else (fill.redF(), fill.greenF(), fill.blueF())
        return replace(
            entry,
            name=name,
            mode=CutMode(self._mode.currentText()),
            plane=plane,
            line_weight=entry.line_weight if weight == self._initial_weight else weight,
            line_color=line_color,
            fill_color=fill_color,
        )

    def load(self, entry: CuttingPlane) -> None:
        """Load the selected entry's geometry and section style into the editor.

        Parameters
        ----------
        entry
            The named viewport plane being edited.

        Examples
        --------
        >>> settings.load(entry)  # doctest: +SKIP

        """
        self._entry = entry
        self._line_color = QColor.fromRgbF(*entry.line_color)
        self._fill_color = QColor.fromRgbF(*entry.fill_color) if entry.fill_color is not None else None
        self._refresh_swatches()
        self._line_weight.setValue(entry.line_weight)
        self._initial_weight = self._line_weight.value()
        self._name.setText(entry.name)
        self._mode.setCurrentText(entry.mode.value)
        for field, value in zip(self._normal_fields, entry.plane.normal):
            field.setValue(value)
        self._offset.setValue(-entry.plane.d)
        self._initial_geometry = (*(field.value() for field in self._normal_fields), self._offset.value())
        self.edited.emit()

    def reverse_normal(self) -> None:
        """Reverse the normal and offset so the plane stays in place.

        Examples
        --------
        >>> settings.reverse_normal()  # doctest: +SKIP

        """
        for field in self._normal_fields:
            field.setValue(-field.value())
        self._offset.setValue(-self._offset.value())

    def _choose_color(self, *, fill: bool) -> None:
        """Open the picker for either the line or the filled area.

        Parameters
        ----------
        fill
            Whether the picker edits the optional fill color.

        Examples
        --------
        >>> settings._choose_color(fill=True)  # doctest: +SKIP

        """
        initial = (self._fill_color or QColor("#cad7e7")) if fill else self._line_color
        color = QColorDialog.getColor(initial, self, "Section Fill Color" if fill else "Section Line Color")
        if color.isValid():
            if fill:
                self._fill_color = color
            else:
                self._line_color = color
            self._refresh_swatches()
            self.edited.emit()

    def _remove_fill(self) -> None:
        """Turn off the fill for the current draft.

        Examples
        --------
        >>> settings._remove_fill()  # doctest: +SKIP

        """
        self._fill_color = None
        self._refresh_swatches()
        self.edited.emit()

    def _refresh_swatches(self) -> None:
        """Show the draft colors and whether the optional fill can be cleared.

        Examples
        --------
        >>> settings._refresh_swatches()  # doctest: +SKIP

        """
        self._line_swatch.setText(self._line_color.name().upper())
        self._line_swatch.setIcon(color_swatch(self._line_color))
        fill = self._fill_color
        self._fill_swatch.setText(fill.name().upper() if fill is not None else "None")
        self._fill_swatch.setIcon(color_swatch(fill if fill is not None else QColor(0, 0, 0, 0)))
        self._clear_fill.setEnabled(fill is not None)
