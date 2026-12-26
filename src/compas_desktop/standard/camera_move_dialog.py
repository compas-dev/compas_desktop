"""Preview and export camera moves between saved views."""

from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox
from PySide6.QtWidgets import QDoubleSpinBox
from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QHBoxLayout
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QPushButton
from PySide6.QtWidgets import QSlider
from PySide6.QtWidgets import QSpinBox

from ..extensions import Action
from ..interaction import CameraMove

if TYPE_CHECKING:
    from ..extensions import ExtensionRegistry
    from ..viewer import Viewer


def register_camera_move_action(registry: "ExtensionRegistry") -> str:
    """Register preview and export of saved-view camera moves.

    Parameters
    ----------
    registry
        The registry for the Viewer layout.

    Returns
    -------
    str
        The ID of the registered action.

    Examples
    --------
    >>> from compas_desktop.extensions import ExtensionRegistry
    >>> register_camera_move_action(ExtensionRegistry())
    'viewer.camera_move'

    """
    action = Action("viewer.camera_move", "Camera Move…", _show_camera_move, enabled=lambda viewer: len(viewer.saved_views) >= 2)
    registry.add_action(action)
    return action.id


def _show_camera_move(viewer: "Viewer") -> None:
    """Preview a camera move in a dialog and restore the camera on close.

    Parameters
    ----------
    viewer
        The Viewer supplying the current document and bookmarks.

    Examples
    --------
    Open the dialog after saving at least two views.

    >>> viewer.run_action("viewer.camera_move")  # doctest: +SKIP

    """
    document, scene = viewer.editor.document, viewer.scene
    original = viewer.camera_settings
    views = viewer.saved_views
    move = None
    clock_start = 0.0

    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Camera Move")
    form = QFormLayout(dialog)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    start, end = QComboBox(), QComboBox()
    start.setObjectName("cameraMove.start")
    end.setObjectName("cameraMove.end")
    start.addItems(list(views))
    end.addItems(list(views))
    end.setCurrentIndex(1)
    duration = QDoubleSpinBox()
    duration.setObjectName("cameraMove.duration")
    duration.setRange(0.01, 3600)
    duration.setValue(2)
    duration.setSuffix(" s")
    fps = QSpinBox()
    fps.setObjectName("cameraMove.fps")
    fps.setRange(1, 120)
    fps.setValue(24)
    position = QSlider(Qt.Orientation.Horizontal)
    position.setObjectName("cameraMove.position")
    position.setRange(0, 1000)
    elapsed = QLabel()
    notice = QLabel()
    notice.setWordWrap(True)
    output = QLineEdit()
    output.setObjectName("cameraMove.exportPath")
    output.setAccessibleName("Export destination")
    output.setReadOnly(True)
    form.addRow("From", start)
    form.addRow("To", end)
    form.addRow("Duration", duration)
    form.addRow("Export FPS", fps)
    form.addRow("Position", position)
    form.addRow(elapsed)

    export_buttons = QHBoxLayout()
    export_png = QPushButton("Export PNG Sequence…")
    export_png.setObjectName("cameraMove.export")
    export_png.setAutoDefault(False)
    export_mp4 = QPushButton("Export MP4…")
    export_mp4.setObjectName("cameraMove.exportVideo")
    export_mp4.setAutoDefault(False)
    export_buttons.addWidget(export_png)
    export_buttons.addWidget(export_mp4)
    form.addRow(export_buttons)
    form.addRow(notice)
    form.addRow(output)
    output.hide()

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    play = buttons.addButton("Play", QDialogButtonBox.ButtonRole.ActionRole)
    play.setObjectName("cameraMove.play")
    play.setDefault(True)
    buttons.rejected.connect(dialog.reject)
    form.addRow(buttons)

    timer = QTimer(dialog)
    timer.setTimerType(Qt.TimerType.PreciseTimer)
    timer.setInterval(16)

    def pause() -> None:
        """Pause playback at the displayed time.

        Examples
        --------
        >>> pause()  # doctest: +SKIP

        """
        timer.stop()
        play.setText("Play")

    def scrub() -> None:
        """Update the preview camera at the slider's current time.

        Examples
        --------
        >>> position.setValue(500)  # doctest: +SKIP

        """
        if move is not None:
            time = position.value() * move.duration / position.maximum()
            viewer.set_camera_settings(move.sample(time))
            elapsed.setText(f"{time:.2f} / {move.duration:.2f} s")

    def configure() -> None:
        """Start a new preview when the bookmarks or duration change.

        Examples
        --------
        >>> duration.setValue(3)  # doctest: +SKIP

        """
        nonlocal move
        pause()
        output.clear()
        output.hide()
        try:
            move = CameraMove(views[start.currentText()], views[end.currentText()], duration.value())
        except (KeyError, ValueError) as error:
            move = None
            viewer.set_camera_settings(original)
            elapsed.clear()
            notice.setText(str(error))
        else:
            notice.clear()
            position.setValue(0)
            scrub()
        position.setEnabled(move is not None)
        play.setEnabled(move is not None)
        export_png.setEnabled(move is not None)
        export_mp4.setEnabled(move is not None)
        if dialog.isVisible():
            dialog.resize(dialog.width(), form.totalHeightForWidth(dialog.width()))

    def tick() -> None:
        """Sync the preview with elapsed monotonic time.

        Examples
        --------
        >>> timer.timeout.connect(tick)  # doctest: +SKIP

        """
        if move is None:
            return
        fraction = min(1.0, (monotonic() - clock_start) / move.duration)
        position.setValue(round(position.maximum() * fraction))
        if fraction == 1:
            pause()

    def toggle_playback() -> None:
        """Pause, resume, or restart the move from the slider.

        Examples
        --------
        >>> play.click()  # doctest: +SKIP

        """
        nonlocal clock_start
        if timer.isActive() or move is None:
            pause()
            return
        if position.value() == position.maximum():
            position.setValue(0)
        clock_start = monotonic() - position.value() * move.duration / position.maximum()
        timer.start()
        play.setText("Pause")

    def export_move(video: bool) -> None:
        """Choose a destination and export the configured move.

        Parameters
        ----------
        video
            Export an MP4 file when true and a PNG sequence otherwise.

        Examples
        --------
        >>> export_mp4.click()  # doctest: +SKIP

        """
        pause()
        if move is None:
            return
        if video:
            chooser = QFileDialog(dialog, "Export Camera Move", "", "MP4 Video (*.mp4)")
            chooser.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            chooser.setDefaultSuffix("mp4")
            chooser.selectFile("camera-move.mp4")
            try:
                if not chooser.exec():
                    return
                (destination,) = chooser.selectedFiles()
            finally:
                chooser.deleteLater()
        else:
            destination, _ = QFileDialog.getSaveFileName(dialog, "Export to a New Frame Folder", "camera-frames")
        if not destination:
            return

        path = Path(destination)
        try:
            if video:
                path = viewer.export_camera_move_video(move, path, fps=fps.value())
            else:
                viewer.export_camera_move(move, path, fps=fps.value())
        except (OSError, RuntimeError, ValueError) as error:
            QMessageBox.critical(dialog, "Could not export camera move", str(error))
        else:
            notice.setText("MP4 video saved." if video else "PNG frames saved.")
            output.setText(str(path))
            output.show()
            dialog.resize(dialog.width(), form.totalHeightForWidth(dialog.width()))

    def check_scene() -> None:
        """Close the preview if the document or scene changes.

        Examples
        --------
        >>> viewer.scene_refreshed.connect(check_scene)  # doctest: +SKIP

        """
        if document is not viewer.editor.document or scene is not viewer.scene:
            dialog.reject()

    for field in (start, end):
        field.currentIndexChanged.connect(configure)
    duration.valueChanged.connect(configure)
    position.sliderPressed.connect(pause)
    position.actionTriggered.connect(pause)
    position.valueChanged.connect(scrub)
    timer.timeout.connect(tick)
    play.clicked.connect(toggle_playback)
    export_png.clicked.connect(lambda: export_move(video=False))
    export_mp4.clicked.connect(lambda: export_move(video=True))
    viewer.scene_refreshed.connect(check_scene)
    try:
        configure()
        dialog.adjustSize()
        window = viewer.window.geometry()
        dialog.move(window.right() - dialog.width() - 12, window.top() + 40)
        dialog.exec()
    finally:
        pause()
        viewer.scene_refreshed.disconnect(check_scene)
        dialog.deleteLater()
        if document is viewer.editor.document and scene is viewer.scene:
            viewer.set_camera_settings(original)
