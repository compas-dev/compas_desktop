"""Geometry forms for creating analytic COMPAS data."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite
from math import radians
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QPlainTextEdit

from compas.geometry import Arc
from compas.geometry import Bezier
from compas.geometry import Box
from compas.geometry import Capsule
from compas.geometry import Circle
from compas.geometry import Cone
from compas.geometry import ConicalSurface
from compas.geometry import Cylinder
from compas.geometry import CylindricalSurface
from compas.geometry import Ellipse
from compas.geometry import Frame
from compas.geometry import Hyperbola
from compas.geometry import Line
from compas.geometry import LineCurve
from compas.geometry import Parabola
from compas.geometry import PlanarRegion
from compas.geometry import PlanarSurface
from compas.geometry import Plane
from compas.geometry import Point
from compas.geometry import Pointcloud
from compas.geometry import Polygon
from compas.geometry import Polyline
from compas.geometry import Sphere
from compas.geometry import SphericalSurface
from compas.geometry import ToroidalSurface
from compas.geometry import Torus
from compas.geometry import Vector

from .dialogs import dialog_buttons

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from compas.data import Data


@dataclass(frozen=True, slots=True)
class GeometryForm:
    """Describe the editable fields and constructor of a geometry type.

    Parameters
    ----------
    key
        The suffix of the registered creation action ID.
    title
        The geometry name displayed in the menu and dialog.
    fields
        Form labels and default values. Defaults spanning several lines use a text area.
    create
        The constructor that reads field values in form order.

    Examples
    --------
    >>> form = GeometryForm("point", "Point", (("Coordinates (X, Y, Z)", "0, 0, 0"),), lambda values: Point(*_xyz(values[0])))
    >>> form.create(("1, 2, 3",))
    Point(x=1.0, y=2.0, z=3.0)

    """

    key: str
    title: str
    fields: tuple[tuple[str, str], ...]
    create: "Callable[[tuple[str, ...]], Data]"


class GeometryDialog(QDialog):
    """Collect a name and editable constructor inputs for one geometry item.

    Parameters
    ----------
    parent
        The window that owns the modal dialog.
    geometry
        The constructor and input fields to display.

    Examples
    --------
    >>> dialog = GeometryDialog(viewer.window, GEOMETRY_MENUS[0][1][0])  # doctest: +SKIP
    >>> dialog.exec()  # doctest: +SKIP

    """

    def __init__(self, parent: "QWidget", geometry: GeometryForm) -> None:
        """Create the form with the geometry type's defaults.

        Parameters
        ----------
        parent
            The window that owns the modal dialog.
        geometry
            The geometry form to show.

        Examples
        --------
        >>> dialog = GeometryDialog(viewer.window, GEOMETRY_MENUS[0][1][0])  # doctest: +SKIP

        """
        super().__init__(parent)
        self.setWindowTitle(f"Add {geometry.title}")
        self.setMinimumWidth(340)
        self._geometry = geometry
        self.item: Data | None = None
        self._name = QLineEdit(geometry.title)
        self._inputs: list[QLineEdit | QPlainTextEdit] = []
        self._error = QLabel()
        self._error.setTextFormat(Qt.TextFormat.PlainText)
        self._error.setWordWrap(True)
        self._error.hide()
        form = QFormLayout(self)
        form.addRow("Name", self._name)
        for label, value in geometry.fields:
            field = QPlainTextEdit(value) if "\n" in value else QLineEdit(value)
            self._inputs.append(field)
            form.addRow(label, field)
        form.addRow(self._error)
        form.addRow(dialog_buttons(self))
        self._name.selectAll()

    def accept(self) -> None:
        """Validate form inputs and close the dialog after constructing the item.

        Examples
        --------
        Press OK to create the item from the current fields.

        >>> dialog.accept()  # doctest: +SKIP

        """
        try:
            item = self._geometry.create(tuple(field.text() if isinstance(field, QLineEdit) else field.toPlainText() for field in self._inputs))
        except (TypeError, ValueError, ArithmeticError) as error:
            self._error.setText(str(error))
            self._error.show()
            return
        item.name = self._name.text().strip() or self._geometry.title
        self.item = item
        super().accept()


def _number(value: str) -> float:
    """Parse a finite numeric input.

    Parameters
    ----------
    value
        The entered number.

    Returns
    -------
    float
        The parsed number.

    Examples
    --------
    >>> _number("2.5")
    2.5

    """
    result = float(value)
    if not isfinite(result):
        raise ValueError("Enter finite numbers.")
    return result


def _length(value: str) -> float:
    """Parse a strictly positive geometry dimension.

    Parameters
    ----------
    value
        The entered dimension.

    Returns
    -------
    float
        The positive dimension.

    Examples
    --------
    >>> _length("0.25")
    0.25

    """
    result = _number(value)
    if result <= 0:
        raise ValueError("Radii, lengths, and sizes must be greater than zero.")
    return result


def _xyz(value: str) -> tuple[float, float, float]:
    """Parse three coordinates separated by commas or spaces.

    Parameters
    ----------
    value
        The coordinate triple.

    Returns
    -------
    tuple[float, float, float]
        The X, Y, and Z values.

    Examples
    --------
    >>> _xyz("1, 2, 3")
    (1.0, 2.0, 3.0)

    """
    coordinates = value.replace(",", " ").split()
    if len(coordinates) != 3:
        raise ValueError("Enter three coordinates (X, Y, Z).")
    x, y, z = coordinates
    return _number(x), _number(y), _number(z)


def _points(value: str, minimum: int) -> list[tuple[float, float, float]]:
    r"""Parse a list of coordinate triples with one point per line.

    Parameters
    ----------
    value
        The lines of coordinates.
    minimum
        The minimum number of points needed by the geometry type.

    Returns
    -------
    list[tuple[float, float, float]]
        The points in input order.

    Examples
    --------
    >>> _points("0 0 0\n1 0 0", 2)
    [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]

    """
    result = [_xyz(line) for line in value.splitlines() if line.strip()]
    if len(result) < minimum:
        raise ValueError(f"Enter at least {minimum} points, one per line.")
    return result


def _xy_frame(value: str) -> Frame:
    """Position a frame parallel to the world XY plane.

    Parameters
    ----------
    value
        The origin coordinates.

    Returns
    -------
    Frame
        A frame with world X and Y axes.

    Examples
    --------
    >>> tuple(_xy_frame("2, 0, 1").point)
    (2.0, 0.0, 1.0)

    """
    return Frame(_xyz(value))


def _frame(values: tuple[str, ...]) -> Frame:
    """Create a frame from an origin and two nonparallel axes.

    Parameters
    ----------
    values
        The origin, X-axis, and Y-axis coordinates.

    Returns
    -------
    Frame
        The orthonormal COMPAS frame.

    Examples
    --------
    >>> tuple(_frame(("0 0 0", "1 0 0", "0 1 0")).zaxis)
    (0.0, 0.0, 1.0)

    """
    xaxis, yaxis = (Vector(*_xyz(value)) for value in values[1:])
    if xaxis.cross(yaxis).length == 0:
        raise ValueError("Enter two nonzero, nonparallel frame axes.")
    return Frame(_xyz(values[0]), xaxis, yaxis)


def _plane(values: tuple[str, ...]) -> Plane:
    """Create a plane from a point and a nonzero normal.

    Parameters
    ----------
    values
        The point and normal coordinates.

    Returns
    -------
    Plane
        The COMPAS plane.

    Examples
    --------
    >>> tuple(_plane(("0 0 1", "0 0 2")).normal)
    (0.0, 0.0, 1.0)

    """
    normal = Vector(*_xyz(values[1]))
    if normal.length == 0:
        raise ValueError("Enter a nonzero plane normal.")
    return Plane(_xyz(values[0]), normal)


_ORIGIN = ("Origin (X, Y, Z)", "0, 0, 0")
_RADIUS = ("Radius", "1")
_HEIGHT = ("Height", "2")
_ENDS = (("Start (X, Y, Z)", "0, 0, 0"), ("End (X, Y, Z)", "2, 0, 0"))
_SIZES = (("X size", "2"), ("Y size", "2"))
_RADII = (("Major radius", "2"), ("Minor radius", "1"))
_TORUS = (("Axis radius", "2"), ("Pipe radius", "0.5"), _ORIGIN)
_OPEN_POINTS = ("Points (one X, Y, Z per line)", "0, 0, 0\n1, 1, 0\n2, 0, 0")
_LOOP_POINTS = ("Boundary (one X, Y, Z per line)", "0, 0, 0\n2, 0, 0\n2, 2, 0\n0, 2, 0")

GEOMETRY_MENUS: tuple[tuple[str, tuple[GeometryForm, ...]], ...] = (
    (
        "Add Primitive",
        (
            GeometryForm("point", "Point", (("Coordinates (X, Y, Z)", "0, 0, 0"),), lambda values: Point(*_xyz(values[0]))),
            GeometryForm("line", "Line", _ENDS, lambda values: Line(_xyz(values[0]), _xyz(values[1]))),
            GeometryForm("plane", "Plane", (_ORIGIN, ("Normal (X, Y, Z)", "0, 0, 1")), _plane),
            GeometryForm("frame", "Frame", (_ORIGIN, ("X axis", "1, 0, 0"), ("Y axis", "0, 1, 0")), _frame),
        ),
    ),
    (
        "Add Curve",
        (
            GeometryForm("line_curve", "Line Curve", _ENDS, lambda values: LineCurve(_xyz(values[0]), _xyz(values[1]))),
            GeometryForm("polyline", "Polyline", (_OPEN_POINTS,), lambda values: Polyline(_points(values[0], 2))),
            GeometryForm("circle", "Circle", (_RADIUS, _ORIGIN), lambda values: Circle(_length(values[0]), frame=_xy_frame(values[1]))),
            GeometryForm(
                "arc",
                "Arc",
                (_RADIUS, ("Start angle (degrees)", "0"), ("End angle (degrees)", "90"), _ORIGIN),
                lambda values: Arc(_length(values[0]), radians(_number(values[1])), radians(_number(values[2])), frame=_xy_frame(values[3])),
            ),
            GeometryForm("ellipse", "Ellipse", (*_RADII, _ORIGIN), lambda values: Ellipse(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2]))),
            GeometryForm("bezier", "Bézier", (_OPEN_POINTS,), lambda values: Bezier(_points(values[0], 2))),
            GeometryForm("parabola", "Parabola", (("Focal length", "1"), _ORIGIN), lambda values: Parabola(_length(values[0]), frame=_xy_frame(values[1]))),
            GeometryForm("hyperbola", "Hyperbola", (*_RADII, _ORIGIN), lambda values: Hyperbola(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2]))),
        ),
    ),
    (
        "Add Surface",
        (
            GeometryForm("planar_surface", "Planar Surface", (*_SIZES, _ORIGIN), lambda values: PlanarSurface(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2]))),
            GeometryForm("cylindrical_surface", "Cylindrical Surface", (_RADIUS, _ORIGIN), lambda values: CylindricalSurface(_length(values[0]), frame=_xy_frame(values[1]))),
            GeometryForm("spherical_surface", "Spherical Surface", (_RADIUS, _ORIGIN), lambda values: SphericalSurface(_length(values[0]), frame=_xy_frame(values[1]))),
            GeometryForm(
                "conical_surface",
                "Conical Surface",
                (_RADIUS, _HEIGHT, _ORIGIN),
                lambda values: ConicalSurface(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2])),
            ),
            GeometryForm("toroidal_surface", "Toroidal Surface", _TORUS, lambda values: ToroidalSurface(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2]))),
        ),
    ),
    (
        "Add Shape",
        (
            GeometryForm(
                "box", "Box", (*_SIZES, ("Z size", "2"), _ORIGIN), lambda values: Box(_length(values[0]), _length(values[1]), _length(values[2]), frame=_xy_frame(values[3]))
            ),
            GeometryForm("sphere", "Sphere", (_RADIUS, _ORIGIN), lambda values: Sphere(_length(values[0]), frame=_xy_frame(values[1]))),
            GeometryForm("cylinder", "Cylinder", (_RADIUS, _HEIGHT, _ORIGIN), lambda values: Cylinder(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2]))),
            GeometryForm("cone", "Cone", (_RADIUS, _HEIGHT, _ORIGIN), lambda values: Cone(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2]))),
            GeometryForm("capsule", "Capsule", (_RADIUS, _HEIGHT, _ORIGIN), lambda values: Capsule(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2]))),
            GeometryForm("torus", "Torus", _TORUS, lambda values: Torus(_length(values[0]), _length(values[1]), frame=_xy_frame(values[2]))),
        ),
    ),
    (
        "Add Other Geometry",
        (
            GeometryForm("polygon", "Polygon", (_LOOP_POINTS,), lambda values: Polygon(_points(values[0], 3))),
            GeometryForm("planar_region", "Planar Region", (_LOOP_POINTS,), lambda values: PlanarRegion(_points(values[0], 3))),
            GeometryForm("point_cloud", "Point Cloud", (_OPEN_POINTS,), lambda values: Pointcloud(_points(values[0], 1))),
        ),
    ),
)
