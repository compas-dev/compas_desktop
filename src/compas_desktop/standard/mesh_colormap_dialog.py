"""Choose an attribute, palette, and range for a mesh colormap."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QImage
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QVBoxLayout

from compas.colors import ColorMap
from compas.scene import MeshObject

from ..desktop.theme import button_style
from ..desktop.theme import settings_field_style
from ..desktop.theme import window_palette
from ..mesh_colormap import numeric_vertex_attributes
from ..mesh_colormap import vertex_scalars

if TYPE_CHECKING:
    from compas.colors.colormap import ColorMapName

    from ..viewer import Viewer


_PALETTES: tuple["ColorMapName", ...] = ("viridis", "plasma", "inferno", "magma")


def selected_mesh(viewer: "Viewer") -> MeshObject | None:
    """Find the sole selected mesh occurrence with vertices.

    Parameters
    ----------
    viewer
        The Viewer supplying the active scene and selection.

    Returns
    -------
    MeshObject | None
        A mesh that can receive per-vertex colors, if one is selected.

    Examples
    --------
    >>> selected_mesh(viewer)  # doctest: +SKIP

    """
    selection = viewer.selected_object_guids
    if len(selection) != 1:
        return None
    target = viewer.scene.object(selection[0])
    return target if isinstance(target, MeshObject) and target.mesh.number_of_vertices() else None


def show_mesh_colormap(viewer: "Viewer") -> None:
    """Apply a colormap to vertex data on the selected mesh.

    Parameters
    ----------
    viewer
        The Viewer receiving the color edit.

    Examples
    --------
    Select a mesh in the scene before opening the colormap dialog.

    >>> viewer.run_action("viewer.mesh_colormap")  # doctest: +SKIP

    """
    target = selected_mesh(viewer)
    if target is None:
        return
    mesh = target.mesh
    names = numeric_vertex_attributes(mesh)
    if not names:
        QMessageBox.information(viewer.window, "Mesh Color Map", "This mesh has no finite numeric vertex attributes.")
        return

    theme = viewer.viewport_base_theme
    dialog = QDialog(viewer.window)
    dialog.setObjectName("meshColormapDialog")
    dialog.setWindowTitle("Color Mesh by Vertex Data")
    dialog.setPalette(window_palette(theme))
    dialog.setAutoFillBackground(True)
    dialog.setStyleSheet(settings_field_style(theme) + button_style(theme))
    dialog.resize(400, 0)
    layout = QVBoxLayout(dialog)
    form = QFormLayout()
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    layout.addLayout(form)

    attribute = QComboBox()
    attribute.setObjectName("meshColormap.attribute")
    attribute.addItems(names)
    form.addRow("Vertex attribute", attribute)
    palette = QComboBox()
    palette.setObjectName("meshColormap.palette")
    palette.addItems([name.title() for name in _PALETTES])
    form.addRow("Color map", palette)

    range_mode = QComboBox()
    range_mode.setObjectName("meshColormap.range")
    range_mode.addItems(("Automatic", "Fixed"))
    form.addRow("Range", range_mode)
    minimum, maximum = QLineEdit(), QLineEdit()
    minimum.setObjectName("meshColormap.minimum")
    maximum.setObjectName("meshColormap.maximum")
    form.addRow("Minimum", minimum)
    form.addRow("Maximum", maximum)

    ramp = QLabel()
    ramp.setAccessibleName("Color map gradient from minimum to maximum")
    ramp.setScaledContents(True)
    ramp.setFixedHeight(14)
    form.addRow(ramp)
    coverage = QLabel()
    layout.addWidget(coverage)
    error = QLabel()
    error.setTextFormat(Qt.TextFormat.PlainText)
    error.setWordWrap(True)
    error.hide()
    layout.addWidget(error)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    apply = buttons.addButton("Apply", QDialogButtonBox.ButtonRole.AcceptRole)
    layout.addWidget(buttons)
    manual_bounds = "", ""
    data_bounds: tuple[float, float] | None = None

    def show_range() -> None:
        """Display the selected attribute's range and count of finite values.

        Examples
        --------
        >>> show_range()  # doctest: +SKIP

        """
        nonlocal data_bounds
        values = vertex_scalars(mesh, attribute.currentText()).values()
        data_bounds = (min(values), max(values)) if values else None
        minimum.setPlaceholderText(f"{data_bounds[0]:.8g}" if data_bounds else "")
        maximum.setPlaceholderText(f"{data_bounds[1]:.8g}" if data_bounds else "")
        coverage.setText(f"{len(values):,} of {mesh.number_of_vertices():,} vertices have numeric values")
        apply.setEnabled(bool(values))

    def show_palette() -> None:
        """Draw the palette ramp in the same order used for mapping values.

        Examples
        --------
        >>> show_palette()  # doctest: +SKIP

        """
        colors = ColorMap.from_mpl(_PALETTES[palette.currentIndex()]).colors
        image = QImage(len(colors), 1, QImage.Format.Format_RGB32)
        for index, color in enumerate(colors):
            image.setPixelColor(index, 0, QColor.fromRgbF(*color.rgb))
        ramp.setPixmap(QPixmap.fromImage(image))

    def update_range_mode() -> None:
        """Enable the manual bounds when automatic scaling is off.

        Examples
        --------
        >>> update_range_mode()  # doctest: +SKIP

        """
        nonlocal manual_bounds
        use_data_range = range_mode.currentIndex() == 0
        if use_data_range:
            manual_bounds = minimum.text(), maximum.text()
            minimum.clear()
            maximum.clear()
        else:
            minimum.setText(manual_bounds[0])
            maximum.setText(manual_bounds[1])
        minimum.setReadOnly(use_data_range)
        maximum.setReadOnly(use_data_range)

    def apply_palette() -> None:
        """Apply through the Viewer and keep the dialog open on invalid bounds.

        Examples
        --------
        >>> apply_palette()  # doctest: +SKIP

        """
        try:
            bounds = None
            if range_mode.currentIndex() == 1 and data_bounds is not None:
                try:
                    lower, upper = minimum.text().strip(), maximum.text().strip()
                    bounds = float(lower) if lower else data_bounds[0], float(upper) if upper else data_bounds[1]
                except ValueError as exc:
                    raise ValueError("Enter numeric minimum and maximum values.") from exc
            viewer.color_mesh_vertices(target, attribute.currentText(), colormap=_PALETTES[palette.currentIndex()], value_range=bounds)
        except (ValueError, KeyError) as exc:
            error.setText(str(exc))
            error.show()
            return
        dialog.accept()

    attribute.currentTextChanged.connect(show_range)
    palette.currentIndexChanged.connect(show_palette)
    range_mode.currentIndexChanged.connect(update_range_mode)
    buttons.accepted.connect(apply_palette)
    buttons.rejected.connect(dialog.reject)
    update_range_mode()
    show_range()
    show_palette()
    try:
        dialog.exec()
    finally:
        dialog.deleteLater()
