"""Controls for the selected scene objects' local transformations."""

from collections.abc import Callable
from json import dumps
from json import loads
from math import degrees
from math import isfinite
from math import radians

from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QGroupBox
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QPushButton

from compas.geometry import Point
from compas.geometry import Transformation
from compas.linalg import compose_matrix
from compas.linalg import decompose_matrix

from .object_setting_field import ObjectSettingField

type _AffineComponents = tuple[tuple[float, float, float], list[float], list[float]]


class TransformationSettings(QGroupBox):
    """Edit local placement components or the full transformation matrix.

    Parameters
    ----------
    apply
        Callback receiving the attribute and one replacement per selected object.
    report_error
        Callback that displays a validation error in the settings panel.

    Examples
    --------
    >>> settings = TransformationSettings(apply_change, show_error)  # doctest: +SKIP

    """

    def __init__(self, apply: Callable[[str, list[object]], None], report_error: Callable[[str], None]) -> None:
        """Create the local placement controls.

        Parameters
        ----------
        apply
            Callback receiving a batch of edited local transformations.
        report_error
            Callback that displays a validation error.

        Examples
        --------
        >>> settings = TransformationSettings(apply_change, show_error)  # doctest: +SKIP

        """
        super().__init__("Transformation")
        self._apply = apply
        self._report_error = report_error
        self._values: list[Transformation | None] = []
        self._components: list[_AffineComponents | None] = []
        self._fields: dict[str, ObjectSettingField] = {}
        self.setToolTip("Placement relative to each object's parent, using world axes at the scene level.")
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for name, label in (("translation", "Translation"), ("rotation", "Rotation (°)"), ("scale", "Scale")):
            field = ObjectSettingField(name, "point", self._edit_components, report_error)
            field.setToolTip("Enter [x, y, z]. Rotation uses fixed X, Y, Z axes in that order.")
            self._fields[name] = field
            form.addRow(label, field)
        self._notice = QLabel("Use Edit Matrix for the full transformation.")
        self._notice.setWordWrap(True)
        form.addRow(self._notice)
        edit_matrix = QPushButton("Edit Matrix…")
        edit_matrix.setObjectName("object.transformation.matrix")
        edit_matrix.clicked.connect(self.edit_matrix)
        reset = QPushButton("Reset")
        reset.setObjectName("object.transformation.reset")
        reset.clicked.connect(self.reset)
        buttons = QHBoxLayout()
        buttons.addWidget(edit_matrix)
        buttons.addWidget(reset)
        buttons.addStretch()
        form.addRow(buttons)

    def set_values(self, values: list[Transformation | None]) -> None:
        """Show the components shared by the selection and mark differences as mixed.

        Parameters
        ----------
        values
            The local transformations of the selected objects, in selection order.

        Examples
        --------
        >>> settings.set_values([None])  # doctest: +SKIP

        """
        self._values = values
        self.setVisible(bool(values))
        if not values:
            return
        transforms = [value if value is not None else Transformation() for value in values]
        self._components = [_components(transform) for transform in transforms]
        decomposable = all(components is not None for components in self._components)
        translations = [Point(transform[0, 3], transform[1, 3], transform[2, 3]) if _is_affine(transform) else None for transform in transforms]
        rotations = [Point(degrees(item[2][0]), degrees(item[2][1]), degrees(item[2][2])) if item is not None else None for item in self._components]
        scales = [Point(*components[0]) if components is not None else None for components in self._components]
        for name, coordinates in (("translation", translations), ("rotation", rotations), ("scale", scales)):
            self._fields[name].setEnabled(all(value is not None for value in coordinates))
            self._fields[name].set_values(list(coordinates))
        self._notice.setVisible(not decomposable)

    def _edit_components(self, name: str, values: list[object]) -> None:
        """Replace one component of each local transform using its own remaining values.

        Parameters
        ----------
        name
            The transformation component edited in the form.
        values
            The entered coordinate triple once per selected object.

        Examples
        --------
        >>> settings._edit_components("translation", [Point(1, 0, 0)])  # doctest: +SKIP

        """
        changes: list[object] = []
        for value, previous, components in zip(values, self._values, self._components, strict=True):
            if not isinstance(value, Point):
                raise TypeError("Enter three coordinates.")
            transform = previous if previous is not None else Transformation()
            if name == "translation":
                matrix = [list(row) for row in transform.matrix]
                for row, coordinate in zip(matrix[:3], value, strict=True):
                    row[3] = coordinate
            else:
                if components is None:
                    raise ValueError("Use Edit Matrix for this transformation.")
                scale, shear, angles = components
                if name == "rotation":
                    angles = list(map(radians, value))
                else:
                    scale = (value.x, value.y, value.z)
                    if 0 in scale:
                        raise ValueError("Scale factors must be nonzero.")
                matrix = compose_matrix(scale, shear, angles, list(transform.translation_vector))
            updated = Transformation(matrix)
            changes.append(previous if updated.list == transform.list else updated)
        self._apply("transformation", changes)

    def edit_matrix(self) -> None:
        """Open an editor for a complete local matrix and apply it to the selection.

        Examples
        --------
        >>> settings.edit_matrix()  # doctest: +SKIP

        """
        matrices = [[list(row) for row in (value if value is not None else Transformation()).matrix] for value in self._values]
        mixed = any(matrix != matrices[0] for matrix in matrices[1:])
        prompt = "Mixed matrices. Enter one 4 × 4 JSON matrix for the selection." if mixed else "Local 4 × 4 matrix (JSON)"
        text = "" if mixed else "[\n" + ",\n".join(f"  {dumps([float(number) for number in row])}" for row in matrices[0]) + "\n]"
        text, accepted = QInputDialog.getMultiLineText(self, "Edit Transformation Matrix", prompt, text)
        if accepted:
            try:
                transform = _matrix_from_text(text)
                values: list[object] = [old if transform.matrix == matrix else transform for old, matrix in zip(self._values, matrices, strict=True)]
                self._apply("transformation", values)
            except (TypeError, ValueError, LookupError) as error:
                self._report_error(f"Transformation — {error}")

    def reset(self) -> None:
        """Clear the selected local transformations.

        Examples
        --------
        >>> settings.reset()  # doctest: +SKIP

        """
        self._apply("transformation", [None] * len(self._values))


def _is_affine(transform: Transformation) -> bool:
    """Check that the matrix uses the standard affine homogeneous row.

    Parameters
    ----------
    transform
        The stored local transformation.

    Returns
    -------
    bool
        Whether the matrix has the standard affine form.

    Examples
    --------
    >>> _is_affine(Transformation())
    True

    """
    return tuple(transform.matrix[3]) == (0, 0, 0, 1)


def _components(transform: Transformation) -> _AffineComponents | None:
    """Read editable affine components when they can reconstruct the matrix.

    A finite translation already has unit scale, zero shear, and zero rotation.

    Parameters
    ----------
    transform
        The stored local transformation.

    Returns
    -------
    _AffineComponents | None
        Scale, shear, and fixed-axis Euler angles, or None for a matrix-only edit.

    Examples
    --------
    >>> from compas.geometry import Scale
    >>> _components(Scale.from_factors([1, 2, 3]))[0]
    (1.0, 2.0, 3.0)
    >>> from compas.geometry import Translation
    >>> _components(Translation.from_vector([3, 2, 1]))
    ((1.0, 1.0, 1.0), [0.0, 0.0, 0.0], [0.0, 0.0, 0.0])

    """
    if not _is_affine(transform):
        return None
    rows = transform.matrix
    linear = (tuple(rows[0][:3]), tuple(rows[1][:3]), tuple(rows[2][:3]))
    if linear == ((1, 0, 0), (0, 1, 0), (0, 0, 1)) and all(isfinite(row[3]) for row in rows[:3]):
        return (1.0, 1.0, 1.0), [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    try:
        scale, shear, angles, translation, _ = decompose_matrix(rows)
        sx, sy, sz = map(float, scale)
        factors = (sx, sy, sz)
        shear = list(map(float, shear))
        matrix = compose_matrix(factors, shear, angles, list(map(float, translation)))
    except (ValueError, ArithmeticError):
        return None
    return (factors, shear, angles) if transform == Transformation(matrix) else None


def _matrix_from_text(text: str) -> Transformation:
    """Parse a JSON matrix with four rows of four finite numbers.

    Parameters
    ----------
    text
        The entered JSON matrix.

    Returns
    -------
    Transformation
        The local COMPAS transformation.

    Examples
    --------
    >>> matrix = dumps([[1, 0, 0, 2], [0, 1, 0, 3], [0, 0, 1, 4], [0, 0, 0, 1]])
    >>> tuple(_matrix_from_text(matrix).translation_vector)
    (2.0, 3.0, 4.0)

    """
    matrix = loads(text)
    message = "Enter a JSON matrix with four rows of four finite numbers."
    if not isinstance(matrix, list) or len(matrix) != 4 or any(not isinstance(row, list) or len(row) != 4 for row in matrix):
        raise ValueError(message)
    if any(type(number) not in (int, float) for row in matrix for number in row):
        raise ValueError(message)
    try:
        numbers = [[float(number) for number in row] for row in matrix]
    except OverflowError as error:
        raise ValueError(message) from error
    if not all(isfinite(number) for row in numbers for number in row):
        raise ValueError(message)
    return Transformation(numbers)
