"""Choose an attribute, palette, and range for a mesh colormap."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox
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

from ..desktop.mesh_color_scale import color_ramp
from ..desktop.theme import button_style
from ..desktop.theme import settings_field_style
from ..desktop.theme import window_palette
from ..mesh_colormap import PALETTE_NAMES
from ..mesh_colormap import numeric_vertex_attributes
from ..mesh_colormap import vertex_scalars

if TYPE_CHECKING:
    from compas.colors.colormap import ColorMapName

    from ..viewer import Viewer


def selected_mesh(viewer: "Viewer") -> MeshObject | None:
    """Find the selected mesh with vertex data or an existing color map.

    Parameters
    ----------
    viewer
        The Viewer supplying the active scene and selection.

    Returns
    -------
    MeshObject | None
        A mesh whose vertex colors can be edited, if one is selected.

    Examples
    --------
    >>> selected_mesh(viewer)  # doctest: +SKIP

    """
    selection = viewer.selected_object_guids
    if len(selection) != 1:
        return None
    target = viewer.scene.object(selection[0])
    if isinstance(target, MeshObject) and (target.mesh.number_of_vertices() or viewer.editor.document.mesh_colormap(target.guid) is not None):
        return target
    return None


def show_mesh_colormap(viewer: "Viewer") -> None:
    """Edit or remove the selected mesh's colormap and viewport scale.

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
    applied = viewer.editor.document.mesh_colormap(target.guid)
    has_colors = bool(target.vertexcolor) or target.use_vertexcolors
    if not names and applied is None and not has_colors:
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
    for name in names:
        attribute.addItem(name, name)
    if applied is not None:
        if applied.source in names:
            attribute.setCurrentText(applied.source)
        else:
            attribute.addItem(f"{applied.source} (unavailable)" if applied.source else "Computed values")
            attribute.setCurrentIndex(attribute.count() - 1)
    form.addRow("Vertex attribute", attribute)
    palette = QComboBox()
    palette.setObjectName("meshColormap.palette")
    palettes: list["ColorMapName | ColorMap"] = list(PALETTE_NAMES)
    palette.addItems([name.title() for name in PALETTE_NAMES])
    if applied is not None:
        if isinstance(applied.palette, str):
            palette.setCurrentText(applied.palette.title())
        else:
            palettes.append(ColorMap(applied.palette))
            palette.addItem("Custom")
            palette.setCurrentIndex(palette.count() - 1)
    form.addRow("Color map", palette)

    range_mode = QComboBox()
    range_mode.setObjectName("meshColormap.range")
    range_mode.addItems(("Automatic", "Fixed"))
    range_mode.setCurrentIndex(int(applied is not None and applied.fixed))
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
    show_legend = QCheckBox("Show color scale in viewport")
    show_legend.setObjectName("meshColormap.showLegend")
    show_legend.setChecked(applied is not None and applied.show_legend)
    form.addRow(show_legend)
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
    manual_bounds = (str(applied.bounds[0]), str(applied.bounds[1])) if applied is not None and applied.fixed else ("", "")
    data_bounds: tuple[float, float] | None = None
    displayed_bounds: tuple[float, float] | None = None

    def show_range() -> None:
        """Display the selected attribute's range and count of finite values.

        Examples
        --------
        >>> show_range()  # doctest: +SKIP

        """
        nonlocal data_bounds, displayed_bounds
        source = attribute.currentData()
        values = vertex_scalars(mesh, source).values() if isinstance(source, str) else ()
        data_bounds = (min(values), max(values)) if values else None
        displayed_bounds = applied.bounds if applied is not None and (source == applied.source or source is None) else data_bounds
        minimum.setPlaceholderText(f"{displayed_bounds[0]:.8g}" if displayed_bounds else "")
        maximum.setPlaceholderText(f"{displayed_bounds[1]:.8g}" if displayed_bounds else "")
        coverage.setText(f"{len(values):,} of {mesh.number_of_vertices():,} vertices have numeric values" if source is not None else "")
        apply.setEnabled(bool(values) or applied is not None)
        palette.setEnabled(bool(values))
        range_mode.setEnabled(bool(values))
        show_legend.setEnabled(bool(values) or applied is not None)
        minimum.setReadOnly(not values or range_mode.currentIndex() == 0)
        maximum.setReadOnly(minimum.isReadOnly())
        show_palette()

    def show_palette() -> None:
        """Draw the palette ramp in the same order used for mapping values.

        Examples
        --------
        >>> show_palette()  # doctest: +SKIP

        """
        if data_bounds is None and applied is not None:
            colors = applied.colors
        else:
            selected = palettes[palette.currentIndex()]
            colors = ColorMap.from_mpl(selected).colors if isinstance(selected, str) else selected.colors
            if range_mode.currentIndex() == 0 and data_bounds is not None and data_bounds[0] == data_bounds[1]:
                colors = (colors[(len(colors) - 1) // 2],)
        ramp.setPixmap(color_ramp(colors))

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
        minimum.setReadOnly(use_data_range or data_bounds is None)
        maximum.setReadOnly(minimum.isReadOnly())
        show_palette()

    def apply_palette() -> None:
        """Apply through the Viewer and keep the dialog open on invalid bounds.

        Examples
        --------
        >>> apply_palette()  # doctest: +SKIP

        """
        source = attribute.currentData()
        if data_bounds is None or not isinstance(source, str):
            viewer.set_mesh_colormap_legend(target, show_legend.isChecked())
            dialog.accept()
            return
        try:
            bounds = None
            if range_mode.currentIndex() == 1 and displayed_bounds is not None:
                try:
                    lower, upper = minimum.text().strip(), maximum.text().strip()
                    bounds = float(lower) if lower else displayed_bounds[0], float(upper) if upper else displayed_bounds[1]
                except ValueError as exc:
                    raise ValueError("Enter numeric minimum and maximum values.") from exc
            viewer.color_mesh_vertices(target, source, colormap=palettes[palette.currentIndex()], value_range=bounds, show_legend=show_legend.isChecked())
        except (ValueError, KeyError) as exc:
            error.setText(str(exc))
            error.show()
            return
        dialog.accept()

    def remove_palette() -> None:
        """Restore the vertex colors that preceded the map and close the dialog.

        Examples
        --------
        >>> remove_palette()  # doctest: +SKIP

        """
        viewer.remove_mesh_colormap(target)
        dialog.accept()

    if applied is not None or has_colors:
        remove = buttons.addButton("Remove Color Map" if applied is not None else "Clear Vertex Colors", QDialogButtonBox.ButtonRole.DestructiveRole)
        remove.setObjectName("meshColormap.remove")
        remove.clicked.connect(remove_palette)
    attribute.currentTextChanged.connect(show_range)
    palette.currentIndexChanged.connect(show_palette)
    range_mode.currentIndexChanged.connect(update_range_mode)
    buttons.accepted.connect(apply_palette)
    buttons.rejected.connect(dialog.reject)
    update_range_mode()
    show_range()
    try:
        dialog.exec()
    finally:
        dialog.deleteLater()
