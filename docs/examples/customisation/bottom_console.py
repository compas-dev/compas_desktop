"""Dock an interactive Python console below the viewport."""

from code import InteractiveConsole
from contextlib import redirect_stderr
from contextlib import redirect_stdout
from io import StringIO

from PySide6.QtCore import QEvent
from PySide6.QtCore import QObject
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QDockWidget
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QPlainTextEdit
from PySide6.QtWidgets import QToolButton
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from compas.geometry import Box
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop.assets import icon_resource
from compas_desktop.desktop.icons import svg_icon


class ConsoleDock(QDockWidget):
    """Keep the console surfaces in sync with the Viewer palette.

    Examples
    --------
    >>> dock = ConsoleDock("Python Console", viewer.window)  # doctest: +SKIP
    >>> viewer.window.installEventFilter(dock)  # doctest: +SKIP

    """

    def __init__(self, title: str, parent: QWidget) -> None:
        """Create a themed title bar with float and close controls.

        Parameters
        ----------
        title
            The dock title shown beside the controls.
        parent
            The Viewer window.

        Examples
        --------
        >>> dock = ConsoleDock("Python Console", viewer.window)  # doctest: +SKIP

        """
        super().__init__(title, parent)
        title_bar = QWidget(self)
        title_bar.setObjectName("consoleTitle")
        title_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        title_row = QHBoxLayout(title_bar)
        title_row.setContentsMargins(8, 3, 8, 3)
        title_row.addWidget(QLabel(title), 1)

        icon_size = QSize(16, 16)
        self._floating_button = QToolButton()
        self._floating_button.setIconSize(icon_size)
        self._floating_button.clicked.connect(lambda: self.setFloating(not self.isFloating()))
        title_row.addWidget(self._floating_button)

        self._close_button = QToolButton()
        self._close_button.setIconSize(icon_size)
        self._close_button.setToolTip("Close Console")
        self._close_button.setAccessibleName("Close Console")
        self._close_button.clicked.connect(self.close)
        title_row.addWidget(self._close_button)

        self.setTitleBarWidget(title_bar)
        self.apply_palette(parent.palette())
        self.topLevelChanged.connect(self._update_floating_button)

    def apply_palette(self, palette: QPalette) -> None:
        """Paint the console using the same palette roles as the window.

        Parameters
        ----------
        palette
            The resolved Viewer window palette.

        Examples
        --------
        >>> dock.apply_palette(viewer.window.palette())  # doctest: +SKIP

        """
        window = palette.color(QPalette.ColorRole.Window).name()
        base = palette.color(QPalette.ColorRole.Base).name()
        foreground = palette.color(QPalette.ColorRole.Text)
        text = foreground.name()
        hint = f"rgba({foreground.red()}, {foreground.green()}, {foreground.blue()}, 184)"
        accent = palette.color(QPalette.ColorRole.Highlight).name()
        self._float_icon = svg_icon(icon_resource("float"), text, size=16)
        self._dock_icon = svg_icon(icon_resource("dock_bottom"), text, size=16)
        self._close_button.setIcon(svg_icon(icon_resource("close"), text, size=16))
        self._update_floating_button(self.isFloating())
        self.setStyleSheet(
            f"""
            QDockWidget, QWidget#consoleTitle {{
                background: {window};
                color: {text};
            }}
            QLabel {{
                color: {text};
            }}
            QToolButton, QPlainTextEdit, QLineEdit {{
                background: {base};
                color: {text};
            }}
            QToolButton {{
                border: 1px solid {base};
                border-radius: 4px;
                padding: 3px 4px;
            }}
            QToolButton:hover, QToolButton:focus {{
                border-color: {accent};
            }}
            QPlainTextEdit {{
                border: 0;
            }}
            QLineEdit {{
                placeholder-text-color: {hint};
                border: 1px solid {base};
                border-top-color: {window};
                padding: 5px 8px;
            }}
            QLineEdit:focus {{
                border-color: {accent};
            }}
            """
        )

    def _update_floating_button(self, floating: bool) -> None:
        """Show the available dock action as an icon and accessible label.

        Parameters
        ----------
        floating
            Whether the console is in a separate window.

        Examples
        --------
        With the console open, undocking it updates the button to Dock Console.

        >>> dock.setFloating(True)  # doctest: +SKIP

        """
        label = "Dock Console" if floating else "Float Console"
        self._floating_button.setIcon(self._dock_icon if floating else self._float_icon)
        self._floating_button.setToolTip(label)
        self._floating_button.setAccessibleName(label)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Update the console when the Viewer changes its window palette.

        Parameters
        ----------
        watched
            The object that received the event.
        event
            The Qt event sent to that object.

        Returns
        -------
        bool
            Whether Qt stops delivering the event.

        Examples
        --------
        With the console installed, switching appearance triggers this filter.

        >>> viewer.set_appearance("light")  # doctest: +SKIP

        """
        if event.type() == QEvent.Type.PaletteChange and isinstance(watched, QWidget):
            self.apply_palette(watched.palette())
        return super().eventFilter(watched, event)


scene = Scene("Console")
scene.add(Box(2, 1, 1), name="Sample box", color="#487DAC")
viewer = Viewer(SceneDocument(scene))

console = InteractiveConsole({"viewer": viewer})
pending = False
output = QPlainTextEdit(readOnly=True)
line = QLineEdit(placeholderText="Try len(viewer.scene.objects)")
line.setAccessibleName("Python input")
line.setMinimumHeight(34)


def execute_line() -> None:
    """Run the entered line and display its output in the dock.

    Examples
    --------
    With the example open, enter a Python expression in the console.

    >>> line.setText("len(viewer.scene.objects)")  # doctest: +SKIP
    >>> execute_line()  # doctest: +SKIP

    """
    global pending
    command = line.text()
    line.clear()
    output.appendPlainText(("... " if pending else ">>> ") + command)
    stream = StringIO()
    with redirect_stdout(stream), redirect_stderr(stream):
        try:
            pending = console.push(command)
        except SystemExit:
            console.resetbuffer()
            pending = False
    if result := stream.getvalue():
        output.appendPlainText(result.rstrip("\n"))


line.returnPressed.connect(execute_line)
panel = QWidget()
layout = QVBoxLayout(panel)
layout.setContentsMargins(0, 0, 0, 0)
layout.setSpacing(0)
layout.addWidget(output)
layout.addWidget(line)
dock = ConsoleDock("Python Console", viewer.window)
dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)
dock.setWidget(panel)

viewer.window.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.LeftDockWidgetArea)
viewer.window.setCorner(Qt.Corner.BottomRightCorner, Qt.DockWidgetArea.RightDockWidgetArea)
viewer.window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
viewer.window.resizeDocks([dock], [160], Qt.Orientation.Vertical)
viewer.window.installEventFilter(dock)
viewer.show()
