"""Stock actions for the camera, viewport guides, appearance, and sidebars."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING
from typing import ClassVar
from typing import Literal

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox
from PySide6.QtWidgets import QColorDialog
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDoubleSpinBox
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QSpinBox

from ..assets import icon_resource
from ..config import GridSettings
from ..config import RenderMode
from ..extensions import Action
from ..extensions import ExtensionRegistry
from ..interaction import CameraSettings
from ..interaction import View
from ..interaction.shortcuts import FIT_SCENE_SHORTCUT
from ..interaction.shortcuts import VIEW_SHORTCUTS
from ..theme import Appearance
from ..theme import ViewportColors
from .dialogs import color_swatch
from .dialogs import dialog_buttons

if TYPE_CHECKING:
    from ..viewer import Viewer


def register_view_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register the navigation actions shared by the stock menus and toolbar.

    Parameters
    ----------
    registry
        The registry that receives the navigation actions.

    Returns
    -------
    tuple[str, ...]
        The action IDs for view presets, Fit Scene, and Toggle Grid.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> toolbar = register_view_actions(registry)
    >>> "viewer.fit" in toolbar
    True
    >>> registry.actions["viewer.fit"].shortcut
    'H'

    """
    actions = tuple(
        Action(
            f"viewer.{view.name.lower()}",
            view.value,
            lambda viewer, view=view: viewer.set_view(view),
            icon_resource(view.name.lower()),
            shortcut=VIEW_SHORTCUTS[view],
        )
        for view in View
    ) + (
        Action("viewer.fit", "Fit Scene", lambda viewer: viewer.fit_scene(), icon_resource("fit"), shortcut=FIT_SCENE_SHORTCUT),
        Action("viewer.grid", "Toggle Grid", lambda viewer: viewer.toggle_grid(), icon_resource("grid")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def register_render_mode_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register the mutually exclusive rendering mode choices.

    Parameters
    ----------
    registry
        The registry that receives the viewport actions.

    Returns
    -------
    tuple[str, ...]
        The rendering action IDs in menu order.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> rendering_actions = register_render_mode_actions(registry)
    >>> "viewer.render_wireframe" in rendering_actions
    True

    """
    actions = tuple(
        Action(
            f"viewer.render_{mode.name.lower()}",
            mode.value,
            lambda viewer, mode=mode: viewer.set_render_mode(mode),
            checked=lambda viewer, mode=mode: viewer.render_mode is mode,
        )
        for mode in RenderMode
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def register_viewport_settings_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register the viewport settings dialogs shared by window layouts.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    tuple[str, ...]
        The action IDs for the Viewer settings dialogs.

    Examples
    --------
    >>> registry = ExtensionRegistry()
    >>> settings_actions = register_viewport_settings_actions(registry)
    >>> "viewer.camera_settings" in settings_actions
    True

    """
    actions = (
        Action("viewer.camera_settings", "Camera Settings…", _camera_settings, icon_resource("camera")),
        Action("viewer.grid_settings", "Grid Settings…", _grid_settings, icon_resource("grid")),
        Action("viewer.theme", "Theme…", _theme, icon_resource("palette")),
        Action("viewer.colors", "Viewport Colors…", _viewport_colors, icon_resource("palette")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def register_sidebar_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register actions to toggle the sidebars mounted by the layout.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    tuple[str, ...]
        The IDs for the left and right sidebar toggles.

    Examples
    --------
    >>> from compas_desktop.extensions import Menu
    >>> registry = ExtensionRegistry()
    >>> sidebar_menu = Menu("Sidebars", register_sidebar_actions(registry))
    >>> next(sidebar_menu.action_ids())
    'viewer.toggle_left_sidebar'

    """
    actions = (
        Action(
            "viewer.toggle_left_sidebar",
            "Toggle Left Sidebar",
            lambda viewer: viewer.toggle_sidebar("left"),
            icon_resource("sidebar_left"),
            enabled=lambda viewer: viewer.has_sidebar("left"),
        ),
        Action(
            "viewer.toggle_right_sidebar",
            "Toggle Right Sidebar",
            lambda viewer: viewer.toggle_sidebar("right"),
            icon_resource("sidebar_right"),
            enabled=lambda viewer: viewer.has_sidebar("right"),
        ),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _camera_settings(viewer: "Viewer") -> None:
    """Present editable camera settings and apply accepted changes.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.camera_settings")  # doctest: +SKIP

    """
    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Camera Settings")
    form = QFormLayout(dialog)
    current = viewer.camera_settings
    originals: dict[QDoubleSpinBox, tuple[float, float]] = {}

    def number(name: str, initial: float, low: float, high: float, *, angle: bool = False) -> QDoubleSpinBox:
        """Create a camera input while retaining its original numeric precision.

        Parameters
        ----------
        name
            The name to use.
        initial
            The initial value to display.
        low
            The lowest value accepted by the control.
        high
            The highest value accepted by the control.
        angle
            Whether to display the value in degrees.

        Returns
        -------
        QDoubleSpinBox
            The configured spin box for one camera value.

        Examples
        --------
        >>> field = number("yaw", -55.0, -360.0, 360.0, angle=True)  # doctest: +SKIP

        """
        field = QDoubleSpinBox()
        field.setObjectName(f"camera.{name}")
        field.setDecimals(4 if angle else 9)
        field.setRange(low, high)
        if angle:
            field.setSuffix("°")
        field.setValue(initial)
        originals[field] = (initial, field.value())
        return field

    def value(field: QDoubleSpinBox) -> float:
        """Read the edited number or preserve its original precision if unchanged.

        Parameters
        ----------
        field
            The control to read.

        Returns
        -------
        float
            The accepted value at its original precision when unchanged.

        Examples
        --------
        >>> yaw = value(field)  # doctest: +SKIP

        """
        initial, displayed = originals[field]
        edited = field.value()
        return initial if edited == displayed else edited

    view = QComboBox()
    view.addItems([preset.value for preset in View])
    view.setCurrentText(current.view.value)
    form.addRow("View", view)

    target = QGroupBox("Target (scene units)")
    target_row = QHBoxLayout(target)
    coordinates = []
    for axis, coordinate in zip("XYZ", current.target, strict=True):
        limit = max(1e12, abs(coordinate))
        field = number(f"target_{axis.lower()}", coordinate, -limit, limit)
        field.setPrefix(f"{axis} ")
        field.setAccessibleName(f"Target {axis}")
        target_row.addWidget(field)
        coordinates.append(field)
    form.addRow(target)

    distance = number("distance", current.distance, 1e-9, max(1e12, current.distance))
    distance.setToolTip("Camera-to-target distance in Perspective. Increase this value to zoom out in any view.")
    form.addRow("Zoom distance (scene units)", distance)

    perspective = current if current.view == View.PERSPECTIVE else current.with_view(View.PERSPECTIVE)
    orientation = QGroupBox("Perspective")
    perspective_form = QFormLayout(orientation)
    yaw_limit = max(360.0, abs(perspective.yaw))
    yaw = number("yaw", perspective.yaw, -yaw_limit, yaw_limit, angle=True)
    pitch = number("pitch", perspective.pitch, -90, 90, angle=True)
    field_of_view = number("field_of_view", perspective.field_of_view, 1, 179, angle=True)
    perspective_form.addRow("Yaw", yaw)
    perspective_form.addRow("Pitch", pitch)
    perspective_form.addRow("Field of view", field_of_view)
    orientation.setEnabled(current.view == View.PERSPECTIVE)
    view.currentTextChanged.connect(lambda name: orientation.setEnabled(name == View.PERSPECTIVE.value))
    form.addRow(orientation)
    form.addRow(dialog_buttons(dialog))

    if dialog.exec() == QDialog.DialogCode.Accepted:
        x, y, z = coordinates
        settings = CameraSettings(
            view=View(view.currentText()),
            target=(value(x), value(y), value(z)),
            distance=value(distance),
            yaw=value(yaw),
            pitch=value(pitch),
            field_of_view=value(field_of_view),
        )
        if settings.view != View.PERSPECTIVE:
            settings = settings.with_view(settings.view)
        if settings != current:
            viewer.set_camera_settings(settings)


def _grid_settings(viewer: "Viewer") -> None:
    """Edit grid visibility, spacing, and extent in a dialog.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.grid_settings")  # doctest: +SKIP

    """
    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Grid Settings")
    form = QFormLayout(dialog)

    current = viewer.grid_settings
    visible = QCheckBox()
    visible.setChecked(current.visible)
    spacing = QDoubleSpinBox()
    spacing.setDecimals(9)
    spacing.setRange(1e-9, max(current.spacing, 1e9))
    spacing.setValue(current.spacing)
    original_display_value = spacing.value()
    steps = QSpinBox()
    steps.setRange(1, max(current.steps, 2_000))
    steps.setValue(current.steps)
    form.addRow("Show grid and axes", visible)
    form.addRow("Spacing (scene units)", spacing)
    form.addRow("Intervals per side", steps)
    form.addRow(dialog_buttons(dialog))

    if dialog.exec() == QDialog.DialogCode.Accepted:
        value = spacing.value()
        if value == original_display_value:
            value = current.spacing
        viewer.set_grid_settings(GridSettings(visible.isChecked(), value, steps.value()))


def _theme(viewer: "Viewer") -> None:
    """Let the user choose the window appearance mode.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.theme")  # doctest: +SKIP

    """
    choices: dict[str, Appearance] = {"System": "system", "Light": "light", "Dark": "dark"}
    names = list(choices)
    current = next(name for name, mode in choices.items() if mode == viewer.appearance)
    choice, accepted = QInputDialog.getItem(viewer.window, "Theme", "Appearance", names, names.index(current), False)
    if accepted:
        viewer.set_appearance(choices[choice])


def _viewport_colors(viewer: "Viewer") -> None:
    """Open the dialog for editing viewport color overrides.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> viewer.run_action("viewer.colors")  # doctest: +SKIP

    """
    dialog = _ViewportColorsDialog(viewer)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        viewer.set_viewport_colors(dialog.colors)


type _ColorRole = Literal["background", "grid", "x_axis", "y_axis", "selection"]


class _ViewportColorsDialog(QDialog):
    """Edit independent color overrides before applying them to the viewer.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> _ViewportColorsDialog.roles["grid"]
    'Grid lines'

    """

    roles: ClassVar[dict[_ColorRole, str]] = {
        "background": "Background",
        "grid": "Grid lines",
        "x_axis": "X axis",
        "y_axis": "Y axis",
        "selection": "Selection highlight",
    }

    def __init__(self, viewer: "Viewer") -> None:
        """Create controls for the current viewport palette.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.

        Examples
        --------
        >>> dialog = _ViewportColorsDialog(viewer)  # doctest: +SKIP

        """
        super().__init__(viewer.window)
        self.setWindowTitle("Viewport Colors")
        self.colors: ViewportColors = viewer.viewport_colors
        self._theme_colors = viewer.viewport_base_theme
        form = QFormLayout(self)
        self._controls: dict[_ColorRole, tuple[QPushButton, QPushButton]] = {}
        for role, title in self.roles.items():
            choose = QPushButton()
            choose.setAccessibleName(f"Choose {title.lower()} color")
            reset = QPushButton("Use Theme")
            reset.setAccessibleName(f"Use theme color for {title.lower()}")
            self._controls[role] = choose, reset
            choose.clicked.connect(partial(self._choose, role))
            reset.clicked.connect(partial(self._reset, role))
            row = QHBoxLayout()
            row.addWidget(choose)
            row.addWidget(reset)
            form.addRow(title, row)
        for role in self.roles:
            self._refresh(role)
        form.addRow(dialog_buttons(self))

    def _color(self, role: _ColorRole) -> QColor:
        """Resolve one current override or fall back to the theme.

        Parameters
        ----------
        role
            The viewport color name.

        Returns
        -------
        QColor
            The QColor currently displayed for this role.

        Examples
        --------
        >>> background = dialog._color("background")  # doctest: +SKIP

        """
        override = getattr(self.colors, role)
        return QColor.fromRgbF(*(override if override is not None else getattr(self._theme_colors, role)))

    def _choose(self, role: _ColorRole) -> None:
        """Choose and apply an override for one color role.

        Parameters
        ----------
        role
            The viewport color name.

        Examples
        --------
        >>> dialog._choose("grid")  # doctest: +SKIP

        """
        color = QColorDialog.getColor(self._color(role), self, self.roles[role])
        if color.isValid():
            self.colors = replace(self.colors, **{role: (color.redF(), color.greenF(), color.blueF())})
            self._refresh(role)

    def _reset(self, role: _ColorRole) -> None:
        """Restore the default color for one role.

        Parameters
        ----------
        role
            The viewport color name.

        Examples
        --------
        >>> dialog._reset("background")  # doctest: +SKIP

        """
        self.colors = replace(self.colors, **{role: None})
        self._refresh(role)

    def _refresh(self, role: _ColorRole) -> None:
        """Refresh the swatch and reset availability for the given role.

        Parameters
        ----------
        role
            The viewport color name.

        Examples
        --------
        >>> dialog._refresh("selection")  # doctest: +SKIP

        """
        choose, reset = self._controls[role]
        color = self._color(role)
        choose.setIcon(color_swatch(color))
        choose.setText(color.name().upper())
        reset.setEnabled(getattr(self.colors, role) is not None)
