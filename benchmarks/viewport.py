"""Measure COMPAS Desktop in its native Qt window using deterministic scenes."""

import argparse
import json
import platform
import sys
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import asdict
from dataclasses import dataclass
from functools import partial
from functools import wraps
from importlib.metadata import distribution
from math import ceil
from math import sqrt
from pathlib import Path
from subprocess import run
from time import perf_counter
from typing import TYPE_CHECKING
from typing import Any
from unittest.mock import patch

import numpy as np
from OpenGL import GL
from PySide6.QtCore import QPoint
from PySide6.QtCore import Qt
from PySide6.QtCore import qVersion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from compas.datastructures import Mesh
from compas.geometry import Box
from compas.geometry import Transformation
from compas.geometry import Translation
from compas.scene import Scene
from compas.scene import SceneObject
from compas_desktop import SceneDocument
from compas_desktop import View
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig
from compas_desktop import WindowConfig
from compas_desktop.desktop import viewport as viewport_module
from compas_desktop.desktop.viewport import Viewport
from compas_desktop.editor import SetObjectAttribute
from compas_desktop.rendering.opengl_renderer import OpenGLRenderer
from compas_desktop.rendering.scene_drawing import SceneDrawing
from compas_desktop.rendering.scene_renderer import SceneRenderer

if TYPE_CHECKING:
    from numpy.typing import NDArray

_CASES = ("mesh-faces", "shared-faces", "shared-edges", "unique-edges")
_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True, slots=True)
class BenchmarkConfig:
    """Select a workload, native window size, and sample counts.

    Parameters
    ----------
    case
        Mesh or box workload to draw.
    grid_size
        Number of cells along each side of the triangulated mesh.
    boxes
        Number of box occurrences in the collection cases.
    trials
        Number of timed orbit, click, and rectangle-selection actions each.
    edits
        Number of timed single-object moves.
    width, height
        Initial window size in logical pixels.
    msaa
        Requested multisampling count.
    window_fraction
        Half the selection rectangle's size as a fraction of each viewport dimension.
    cached_clip_bounds
        Measure cached camera clipping bounds for the fixed scene's translation edits.

    Examples
    --------
    >>> BenchmarkConfig("mesh-faces").grid_size
    500

    """

    case: str
    grid_size: int = 500
    boxes: int = 5000
    trials: int = 30
    edits: int = 5
    width: int = 1200
    height: int = 800
    msaa: int = 4
    window_fraction: float = 0.1
    cached_clip_bounds: bool = False


def make_scene(config: BenchmarkConfig) -> tuple[Scene, SceneObject]:
    """Build a deterministic scene and choose the occurrence to move.

    Parameters
    ----------
    config
        Workload and geometry counts.

    Returns
    -------
    tuple[Scene, SceneObject]
        A populated scene and a centrally placed occurrence for interaction.

    Examples
    --------
    >>> scene, target = make_scene(BenchmarkConfig("shared-edges", boxes=4))
    >>> len(scene.objects), len(scene.item_store)
    (4, 1)

    """
    scene = Scene("Viewport benchmark")
    if config.case == "mesh-faces":
        n = config.grid_size
        axis = np.linspace(-10, 10, n + 1)
        x, y = np.meshgrid(axis, axis)
        z = 0.1 * np.sin(x / 2) * np.cos(y / 2)
        vertices = np.column_stack((x.ravel(), y.ravel(), z.ravel()))
        grid = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
        a, b, c, d = (grid[:-1, :-1].ravel(), grid[:-1, 1:].ravel(), grid[1:, 1:].ravel(), grid[1:, :-1].ravel())
        faces = np.column_stack((a, b, c, a, c, d)).reshape(-1, 3)
        mesh = Mesh.from_vertices_and_faces(vertices.tolist(), faces.tolist())
        return scene, scene.add(mesh, name="Triangulated grid", show_edges=False, show_vertices=False)

    across = ceil(sqrt(config.boxes))
    axis_offset = (across - 1) / 2
    rows = ceil(config.boxes / across)
    center = min((rows // 2) * across + across // 2, config.boxes - 1)
    shared = Box(0.72, 0.72, 0.5)
    occurrences = []
    for index in range(config.boxes):
        part = Box(0.65 + 0.12 * index / config.boxes, 0.72, 0.5) if config.case == "unique-edges" else shared
        position = (index % across - axis_offset, index // across - (rows - 1) / 2, 0.0)
        occurrences.append(
            scene.add(part, name=f"Box {index + 1}", transformation=Translation.from_vector(position), show_edges=config.case.endswith("edges"), show_vertices=False)
        )
    return scene, occurrences[center]


def timed[**P, T](method: Callable[P, T], samples: list[float]) -> Callable[P, T]:
    """Record wall-clock milliseconds from calls to an existing method.

    Parameters
    ----------
    method
        The implementation invoked by the benchmark.
    samples
        Destination for the timings.

    Returns
    -------
    Callable[P, T]
        A wrapper preserving the method's arguments and result.

    Examples
    --------
    >>> samples = []
    >>> timed(len, samples)([1, 2])
    2
    >>> len(samples)
    1

    """

    @wraps(method)
    def record(*args: P.args, **kwargs: P.kwargs) -> T:
        """Call the method and record its elapsed time.

        Parameters
        ----------
        args, kwargs
            Arguments forwarded to the measured method.

        Returns
        -------
        T
            The measured method's result.

        Examples
        --------
        >>> timed(len, [])([1])
        1

        """
        start = perf_counter()
        result = method(*args, **kwargs)
        samples.append((perf_counter() - start) * 1000)
        return result

    return record


def summarize(samples: list[float]) -> dict[str, int | float | list[float]]:
    """Report percentiles, sample count, and raw observations in milliseconds.

    Parameters
    ----------
    samples
        Measured wall-clock durations.

    Returns
    -------
    dict[str, int | float | list[float]]
        Percentiles and the samples used to calculate them.

    Examples
    --------
    >>> summarize([10, 20, 30])["p50_ms"]
    20.0

    """
    p50, p95 = np.percentile(samples, (50, 95))
    return {"n": len(samples), "p50_ms": round(float(p50), 3), "p95_ms": round(float(p95), 3), "samples_ms": [round(value, 3) for value in samples]}


def cached_clip_update(target: SceneObject) -> Callable[[Viewport], None]:
    """Create a camera bounds update for a fixed scene with one translated occurrence.

    Parameters
    ----------
    target
        The occurrence translated by the benchmark.

    Returns
    -------
    Callable[[Viewport], None]
        The camera bounds update using cached bounds for the target and the rest of the scene.

    Examples
    --------
    With the workload mounted in a native viewport, update the camera.

    >>> cached_clip_update(target)(viewport)  # doctest: +SKIP

    """
    local_bounds: NDArray[np.float64] | None = None
    fixed_min = np.full(3, np.inf, dtype=np.float32)
    fixed_max = np.full(3, -np.inf, dtype=np.float32)
    outward = np.array([[-np.inf], [np.inf]], dtype=np.float32)

    def update(viewport: Viewport) -> None:
        """Set the camera depth bounds from the translated box, annotations, and guides.

        Parameters
        ----------
        viewport
            The native viewport drawing the fixed workload.

        Examples
        --------
        >>> update(viewport)  # doctest: +SKIP

        """
        nonlocal local_bounds, fixed_min, fixed_max
        translation = np.asarray(target.worldtransformation.matrix, dtype=np.float64)[:3, 3]
        if local_bounds is None:
            drawing = viewport._drawing
            moved = drawing.positions(frozenset({target.guid}))
            bounds = np.stack((moved.min(axis=0), moved.max(axis=0)))
            local_bounds = np.nextafter(bounds, outward).astype(np.float64) - translation
            fixed = drawing.positions(drawing.object_guids - {target.guid})
            if len(fixed):
                fixed_min, fixed_max = fixed.min(axis=0), fixed.max(axis=0)

        moved_bounds = np.nextafter((local_bounds + translation).astype(np.float32), outward)
        scene_bounds = np.stack((np.minimum(moved_bounds[0], fixed_min), np.maximum(moved_bounds[1], fixed_max)))
        points = [scene_bounds, viewport._annotation_overlay.positions]
        if viewport._guides is not None:
            points.append(viewport._guides[:, :3])
        viewport._camera.set_clip_bounds(*points)

    return update


def benchmark(
    config: BenchmarkConfig,
    *,
    renderer_type: type[OpenGLRenderer] = OpenGLRenderer,
    renderer_factory: Callable[[SceneObject], OpenGLRenderer] | None = None,
) -> dict[str, Any]:
    """Measure the stock Viewer with its sidebar visible in a native Qt window.

    Parameters
    ----------
    config
        Workload, sample counts, and window settings.
    renderer_type
        Renderer whose uploads and placement updates will be measured.
    renderer_factory
        Optional prototype constructor that receives the workload's target occurrence.

    Returns
    -------
    dict[str, Any]
        Workload, rendering environment, and measured startup and interaction times.

    Examples
    --------
    In a desktop session, run a small version of the boxes workload.

    >>> benchmark(BenchmarkConfig("shared-edges", boxes=16, trials=3, edits=2))  # doctest: +SKIP

    """
    start = perf_counter()
    scene, target = make_scene(config)
    scene_ms = (perf_counter() - start) * 1000
    timings: dict[str, list[float]] = {
        key: [] for key in ("prepare", "upload", "click_query", "rectangle_query", "orbit_frame_cpu", "click", "rectangle", "move", "move_frame_cpu", "clip_bounds")
    }
    frame_timings: list[float] = []
    clip_bounds_timings: list[float] = []
    buffer_uploads: list[int] = []
    original_buffer_data = GL.glBufferData
    original_buffer_sub_data = GL.glBufferSubData

    def buffer_data(target_buffer: int, size: int, data: object, usage: int) -> object:
        """Count bytes submitted by each OpenGL buffer upload.

        Parameters
        ----------
        target_buffer, size, data, usage
            Arguments passed to OpenGL's buffer upload.

        Returns
        -------
        object
            The result of the original OpenGL call.

        Examples
        --------
        With a current graphics context and bound buffer, upload a row.

        >>> buffer_data(GL.GL_ARRAY_BUFFER, row.nbytes, row, GL.GL_STATIC_DRAW)  # doctest: +SKIP

        """
        if data is not None:
            buffer_uploads.append(int(size))
        return original_buffer_data(target_buffer, size, data, usage)

    def buffer_sub_data(target_buffer: int, offset: int, size: int, data: object) -> object:
        """Count a transfer to an existing OpenGL buffer.

        Parameters
        ----------
        target_buffer, offset, size, data
            Arguments passed to the OpenGL subrange upload.

        Returns
        -------
        object
            The result of the original OpenGL call.

        Examples
        --------
        With a current context and allocated buffer, replace its first row.

        >>> buffer_sub_data(GL.GL_ARRAY_BUFFER, 0, row.nbytes, row)  # doctest: +SKIP

        """
        buffer_uploads.append(int(size))
        return original_buffer_sub_data(target_buffer, offset, size, data)

    update_placements = getattr(renderer_type, "update_placements", None)
    clip_update = cached_clip_update(target) if config.cached_clip_bounds else Viewport._update_clip_bounds
    with (
        patch.object(viewport_module, "OpenGLRenderer", partial(renderer_factory, target)) if renderer_factory is not None else nullcontext(),
        patch.object(Viewport, "_update_clip_bounds", timed(clip_update, clip_bounds_timings)),
        patch.object(SceneRenderer, "draw", timed(SceneRenderer.draw, timings["prepare"])),
        patch.object(renderer_type, "upload", timed(renderer_type.upload, timings["upload"])),
        patch.object(renderer_type, "update_placements", timed(update_placements, timings["upload"])) if update_placements is not None else nullcontext(),
        patch.object(SceneDrawing, "pick", timed(SceneDrawing.pick, timings["click_query"])),
        patch.object(SceneDrawing, "pick_window", timed(SceneDrawing.pick_window, timings["rectangle_query"])),
        patch.object(Viewport, "paintGL", timed(Viewport.paintGL, frame_timings)),
        patch.object(GL, "glBufferData", buffer_data),
        patch.object(GL, "glBufferSubData", buffer_sub_data),
    ):
        settings = ViewerConfig(window=WindowConfig(config.width, config.height), viewport=ViewportConfig(show_grid=False, samples=config.msaa))
        start = perf_counter()
        viewer = Viewer(SceneDocument(scene), config=settings)
        construct_ms = (perf_counter() - start) * 1000
        window = viewer.window
        viewport = window.centralWidget()
        if not isinstance(viewport, Viewport):
            raise RuntimeError("The stock Viewer did not mount its native viewport.")
        if QApplication.platformName() not in {"cocoa", "xcb", "windows", "wayland"}:
            raise RuntimeError("Run the benchmark in a native desktop session.")

        def measure_frame() -> float:
            """Render into the viewport framebuffer and measure CPU submission.

            Returns
            -------
            float
                Time spent inside `paintGL` in milliseconds.

            Examples
            --------
            Once the benchmark window is exposed, measure one frame.

            >>> elapsed = measure_frame()  # doctest: +SKIP

            """
            count = len(frame_timings)
            image = viewport.grabFramebuffer()
            if image.isNull() or len(frame_timings) != count + 1:
                raise RuntimeError("The benchmark did not render exactly one viewport frame.")
            return frame_timings[-1]

        try:
            start = perf_counter()
            window.show()
            if not QTest.qWaitForWindowExposed(window, 5_000):
                raise RuntimeError("The benchmark window did not become exposed.")
            measure_frame()
            first_frame_ms = (perf_counter() - start) * 1000
            startup_upload_bytes = sum(buffer_uploads)
            startup_prepare_ms = sum(timings["prepare"])
            startup_upload_ms = sum(timings["upload"])
            timings["prepare"].clear()
            timings["upload"].clear()

            viewport.makeCurrent()
            try:
                renderer_name = GL.glGetString(GL.GL_RENDERER)
                if renderer_name is None:
                    raise RuntimeError("The benchmark viewport has no current OpenGL renderer.")
                gpu = renderer_name.decode()
                msaa = int(GL.glGetIntegerv(GL.GL_SAMPLES))
            finally:
                viewport.doneCurrent()
            width, height = viewport.width(), viewport.height()
            pos = viewport.rect().center()
            point = pos
            left_button, right_button = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
            QTest.mousePress(viewport, right_button, pos=pos)
            try:
                orbit_upload_start = len(buffer_uploads)
                for index in range(config.trials + 3):
                    point = pos + QPoint(8 if index % 2 == 0 else 0, 0)
                    before = viewport._camera.matrix(width, height)
                    QTest.mouseMove(viewport, point)
                    if np.array_equal(before, viewport._camera.matrix(width, height)):
                        raise RuntimeError("The benchmark orbit did not move the camera.")
                    elapsed = measure_frame()
                    if index >= 3:
                        timings["orbit_frame_cpu"].append(elapsed)
                orbit_upload_bytes = sum(buffer_uploads[orbit_upload_start:])
            finally:
                QTest.mouseRelease(viewport, right_button, pos=point)

            viewer.set_view(View.TOP)
            drawing = viewport._drawing
            ratio = viewport.devicePixelRatioF()
            with patch.object(GL, "glDrawArrays", wraps=GL.glDrawArrays) as array_draws, patch.object(GL, "glDrawElements", wraps=GL.glDrawElements) as indexed_draws:
                measure_frame()
            draw_calls = array_draws.call_count + indexed_draws.call_count

            placement = target.transformation or Transformation()
            edit_upload_bytes = []
            move = timed(viewer.editor.execute, timings["move"])
            for index in range(config.edits):
                transform = Translation.from_vector([0.05 if index % 2 == 0 else 0.0, 0.0, 0.0]) * placement
                start_upload = len(buffer_uploads)
                start_bounds = len(clip_bounds_timings)
                if not move(SetObjectAttribute("transformation", {target.guid: transform})):
                    raise RuntimeError("The benchmark placement edit did not move its target.")
                timings["clip_bounds"].append(sum(clip_bounds_timings[start_bounds:]))
                timings["move_frame_cpu"].append(measure_frame())
                edit_upload_bytes.append(sum(buffer_uploads[start_upload:]))

            # The benchmark scenes have a known source point inside the target occurrence.
            matrix = viewport._camera.matrix(width, height)
            world = np.asarray(target.worldtransformation.matrix)[:, 3]
            clip = matrix @ world
            x, y = clip[:2] / clip[3]
            click = QPoint(round((x + 1) * width / 2), round((1 - y) * height / 2))
            offset = QPoint(max(1, int(width * config.window_fraction)), max(1, int(height * config.window_fraction)))
            lower = QPoint(max(0, click.x() - offset.x()), max(0, click.y() - offset.y()))
            upper = QPoint(min(width - 1, click.x() + offset.x()), min(height - 1, click.y() + offset.y()))
            if (upper - lower).manhattanLength() < QApplication.startDragDistance():
                raise ValueError("The rectangle is too small for Qt to recognize a drag. Increase the window fraction.")
            timed_click = timed(lambda: QTest.mouseClick(viewport, left_button, pos=click), timings["click"])
            timed_release = timed(lambda: QTest.mouseRelease(viewport, left_button, pos=lower), timings["rectangle"])
            for _ in range(config.trials):
                timed_click()
                if viewer.selected_object_guids != (target.guid,):
                    raise RuntimeError("The benchmark's click missed its target.")
                QApplication.processEvents()
                viewer.select_objects(())
                QApplication.processEvents()
            rectangle_counts = []
            for _ in range(config.trials):
                QTest.mousePress(viewport, left_button, pos=upper)
                QTest.mouseMove(viewport, lower)
                QApplication.processEvents()
                timed_release()
                if target.guid not in viewer.selected_object_guids:
                    raise RuntimeError("The benchmark's crossing window missed its target.")
                rectangle_counts.append(len(viewer.selected_object_guids))
                QApplication.processEvents()
                viewer.select_objects(())
                QApplication.processEvents()

            measurements = {key: summarize(samples) for key, samples in timings.items() if samples}
        finally:
            window.close()

    commit = run(["git", "rev-parse", "HEAD"], cwd=_ROOT, capture_output=True, text=True, check=False)
    dirty = run(["git", "status", "--porcelain"], cwd=_ROOT, capture_output=True, text=True, check=False)
    core = json.loads(distribution("compas").read_text("direct_url.json") or "{}").get("vcs_info", {}).get("commit_id")
    peak_rss_bytes = None
    if platform.system() in ("Darwin", "Linux"):
        from resource import RUSAGE_SELF
        from resource import getrusage

        peak_rss_bytes = int(getrusage(RUSAGE_SELF).ru_maxrss) * (1 if platform.system() == "Darwin" else 1024)
    return {
        "config": asdict(config),
        "environment": {
            "desktop_commit": commit.stdout.strip() or None,
            "desktop_dirty": bool(dirty.stdout),
            "core_commit": core,
            "core_version": distribution("compas").version,
            "python": platform.python_version(),
            "qt": qVersion(),
            "platform": platform.platform(),
            "gpu": gpu,
            "logical_viewport": [width, height],
            "framebuffer": [round(width * ratio), round(height * ratio)],
            "actual_msaa": msaa,
        },
        "scene": {"objects": len(scene.objects), "items": len(scene.item_store), "triangles": len(drawing.vertices) // 3, "component_batches": len(drawing.components)},
        "startup_ms": {
            "make_scene": round(scene_ms, 3),
            "construct_viewer": round(construct_ms, 3),
            "show_to_framebuffer": round(first_frame_ms, 3),
            "prepare_in_constructor": round(startup_prepare_ms, 3),
            "upload_cpu": round(startup_upload_ms, 3),
        },
        "timings_ms": measurements,
        "rectangle_selected_objects": rectangle_counts,
        "draw_calls_per_frame": draw_calls,
        "buffer_upload_bytes": {"startup": startup_upload_bytes, "during_orbit": orbit_upload_bytes, "per_move": edit_upload_bytes},
        "peak_process_rss_bytes": peak_rss_bytes,
    }


def main() -> None:
    """Parse benchmark options and write the measured report as JSON.

    Examples
    --------
    Run from the repository root in a native desktop session.

    ```sh
    uv run python benchmarks/viewport.py shared-edges
    ```
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=_CASES)
    parser.add_argument("--grid-size", type=int, default=500)
    parser.add_argument("--boxes", type=int, default=5000)
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument("--edits", type=int, default=5)
    parser.add_argument("--width", type=int, default=1200)
    parser.add_argument("--height", type=int, default=800)
    parser.add_argument("--msaa", type=int, choices=(0, 2, 4, 8), default=4)
    parser.add_argument("--window-fraction", type=float, default=0.1, help="Half the rectangle size relative to each viewport dimension.")
    parser.add_argument("--cached-clip-bounds", action="store_true", help="Update camera bounds from the translated occurrence's cached box.")
    args = parser.parse_args()
    if min(args.grid_size, args.boxes, args.trials, args.edits, args.width, args.height) < 1:
        parser.error("Geometry counts, sample counts, and window dimensions must be positive.")
    if not 0 < args.window_fraction <= 0.5:
        parser.error("The window fraction must be greater than zero and at most 0.5.")
    print(json.dumps(benchmark(BenchmarkConfig(**vars(args))), indent=2))


if __name__ == "__main__":
    sys.exit(main())
