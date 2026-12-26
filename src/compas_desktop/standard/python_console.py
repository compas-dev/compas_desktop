"""Provide an interactive Python console in the Viewer process."""

from code import InteractiveConsole
from contextlib import redirect_stderr
from contextlib import redirect_stdout
from io import StringIO
from typing import TYPE_CHECKING

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QPlainTextEdit
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from ..extensions import Action
from ..extensions import Panel

if TYPE_CHECKING:
    from ..extensions import ExtensionRegistry
    from ..viewer import Viewer


_PANEL_ID = "viewer.console"
_ACTION_ID = "viewer.toggle_console"


def register_console(registry: "ExtensionRegistry") -> tuple[str, str]:
    """Register the Python console panel and its checkable visibility action.

    Parameters
    ----------
    registry
        The Viewer registry receiving the contributions.

    Returns
    -------
    tuple[str, str]
        The panel ID and the toggle action ID.

    Examples
    --------
    >>> from compas_desktop.extensions import ExtensionRegistry
    >>> registry = ExtensionRegistry()
    >>> register_console(registry)
    ('viewer.console', 'viewer.toggle_console')

    """
    registry.add_panel(Panel(_PANEL_ID, "Python Console", PythonConsole))
    registry.add_action(
        Action(
            _ACTION_ID,
            "Python Console",
            lambda viewer: viewer.toggle_panel(_PANEL_ID),
            enabled=lambda viewer: viewer.has_panel(_PANEL_ID),
            checked=lambda viewer: viewer.is_panel_visible(_PANEL_ID),
        )
    )
    return _PANEL_ID, _ACTION_ID


class PythonConsole(QWidget):
    """Run Python in a persistent namespace containing the active Viewer.

    Parameters
    ----------
    viewer
        The Viewer made available to expressions as `viewer`.

    Examples
    --------
    Open the installed console from the View menu in a running Viewer.

    >>> viewer.run_action("viewer.toggle_console")  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Create a transcript and a command input for the Viewer.

        Parameters
        ----------
        viewer
            The Viewer supplied to the console namespace.

        Examples
        --------
        >>> console = PythonConsole(viewer)  # doctest: +SKIP

        """
        super().__init__()
        self._interpreter = InteractiveConsole({"viewer": viewer})
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self._output = QPlainTextEdit(readOnly=True)
        self._output.setObjectName("pythonConsole.output")
        self._output.setAccessibleName("Python console output")
        self._output.setFont(font)
        self._output.setFrameShape(QFrame.Shape.NoFrame)
        self._prompt = QLabel(">>>")
        self._prompt.setFont(font)
        self._input = QLineEdit(placeholderText="Try len(viewer.scene.objects)")
        self._input.setObjectName("pythonConsole.input")
        self._input.setAccessibleName("Python input")
        self._input.setFont(font)
        self._input.setMinimumHeight(36)
        self._input.returnPressed.connect(self._execute)
        self.setFocusProxy(self._input)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._output)
        command = QHBoxLayout()
        command.setContentsMargins(4, 0, 0, 0)
        command.addWidget(self._prompt)
        command.addWidget(self._input, 1)
        layout.addLayout(command)

    def _execute(self) -> None:
        """Run the entered line and display its output in the console.

        Examples
        --------
        Type an expression and press Enter in the running Viewer.

        >>> console._input.setText("len(viewer.scene.objects)")  # doctest: +SKIP
        >>> console._execute()  # doctest: +SKIP

        """
        line = self._input.text()
        self._input.clear()
        self._output.appendPlainText(f"{self._prompt.text()} {line}")
        stream = StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                pending = self._interpreter.push(line)
            except SystemExit:
                self._interpreter.resetbuffer()
                self._interpreter.showtraceback()
                pending = False
        if output := stream.getvalue():
            self._output.appendPlainText(output.rstrip("\n"))
        self._prompt.setText("..." if pending else ">>>")
