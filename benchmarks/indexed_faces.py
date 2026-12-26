"""Compare indexed world-space and local-space face buffers in the native Viewer."""

import argparse
import json
from ctypes import c_void_p
from functools import partial
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray
from OpenGL import GL

from compas_desktop.rendering.opengl_renderer import OpenGLRenderer

from .viewport import BenchmarkConfig
from .viewport import benchmark

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from compas.scene import SceneObject
    from compas_desktop.rendering.arrowheads import ProjectedArrowhead
    from compas_desktop.rendering.gaussian_drawing import GaussianDrawing
    from compas_desktop.rendering.scene_drawing import ComponentDrawing
    from compas_desktop.rendering.scene_drawing import FaceVertexKeys
    from compas_desktop.rendering.scene_drawing import SceneDrawing
    from compas_desktop.theme import RGB


def index_faces(vertices: NDArray[np.float32], normals: NDArray[np.float32] | None = None) -> tuple[NDArray[np.intp], NDArray[np.uint32]]:
    """Index face corners with identical position, color, and normal attributes.

    Parameters
    ----------
    vertices
        Packed position and color rows in triangle order.
    normals
        Optional per-corner normal rows.

    Returns
    -------
    tuple[NDArray[np.intp], NDArray[np.uint32]]
        The retained rows in first-use order and the indices that reconstruct the original corners.

    Examples
    --------
    >>> rows = np.array([[0, 0, 0, 1, 0, 0], [0, 0, 0, 0, 0, 1], [0, 0, 0, 1, 0, 0]], dtype=np.float32)
    >>> keep, indices = index_faces(rows)
    >>> keep.tolist(), indices.tolist()
    ([0, 1], [0, 1, 0])
    >>> normals = np.zeros((3, 3), dtype=np.float32)
    >>> normals[2, 2] = 1
    >>> index_faces(rows, normals)[1].tolist()
    [0, 1, 2]

    """
    attributes = np.ascontiguousarray(vertices) if normals is None else np.concatenate((vertices, normals), axis=1)
    records = attributes.view(np.dtype((np.void, attributes.shape[1] * attributes.itemsize))).ravel()
    _, first, inverse = np.unique(records, return_index=True, return_inverse=True)
    order = np.argsort(first)
    remap = np.empty(len(order), dtype=np.uint32)
    remap[order] = np.arange(len(order), dtype=np.uint32)
    return first[order], remap[inverse]


class IndexedFaceRenderer(OpenGLRenderer):
    """Run the opaque, single-mesh benchmark with compact GPU face buffers.

    The CPU scene drawing is still available to the stock Viewer for selection and snapping.
    The measured workload moves the mesh by translation.

    Parameters
    ----------
    target
        The benchmark's one mesh occurrence.
    local
        Use a GPU translation relative to the most recent full upload.

    Examples
    --------
    With a current OpenGL context, construct the experimental renderer.

    >>> renderer = IndexedFaceRenderer(target, local=True)  # doctest: +SKIP

    """

    def __init__(self, target: "SceneObject", *, local: bool) -> None:
        """Allocate the stock buffers and retain the occurrence whose placement is measured.

        Parameters
        ----------
        target
            The benchmark mesh occurrence.
        local
            Whether placement edits update the draw transform.

        Examples
        --------
        >>> renderer = IndexedFaceRenderer(target, local=False)  # doctest: +SKIP

        """
        super().__init__()
        self._target = target
        self._local = local
        self._source_rows = np.empty(0, dtype=np.intp)
        self._index_count = 0
        self._upload_translation = np.zeros(3, dtype=np.float32)
        self._translation = np.zeros(3, dtype=np.float32)

    def upload(
        self,
        vertices: NDArray[np.float32],
        guides: NDArray[np.float32] | None = None,
        components: tuple["ComponentDrawing", ...] = (),
        *,
        ranges: "Mapping[UUID, range] | None" = None,
        normals: NDArray[np.float32] | None = None,
        face_vertex_keys: "Mapping[UUID, FaceVertexKeys] | None" = None,
        splats: tuple["GaussianDrawing", ...] = (),
    ) -> None:
        """Compact the face rows and upload indices in their original triangle order.

        Parameters
        ----------
        vertices, normals
            Face attributes from the stock scene drawing.
        guides, components, face_vertex_keys, splats
            Additional channels. The single-mesh benchmark has no additional channels.
        ranges
            Ownership range of the mesh's triangle corners.

        Examples
        --------
        >>> renderer.upload(drawing.vertices, ranges=drawing.ranges)  # doctest: +SKIP

        """
        if (guides is not None and len(guides)) or components or face_vertex_keys or splats or ranges != {self._target.guid: range(len(vertices))}:
            raise ValueError("The indexed benchmark requires one mesh with faces alone.")
        self._source_rows, indices = index_faces(vertices, normals)
        self._index_count = len(indices)
        self._upload_translation = np.asarray(self._target.worldtransformation.translation_vector, dtype=np.float32)
        self._translation.fill(0)
        super().upload(vertices[self._source_rows], normals=normals[self._source_rows] if normals is not None else None)
        GL.glBindVertexArray(self._array)
        try:
            GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, self._indices)
            GL.glBufferData(GL.GL_ELEMENT_ARRAY_BUFFER, indices.nbytes, indices, GL.GL_STATIC_DRAW)
        finally:
            GL.glBindVertexArray(0)

    def update_placements(self, drawing: "SceneDrawing", changed: set["UUID"]) -> None:
        """Submit the compact world-space rows or update the translation for the draw.

        Parameters
        ----------
        drawing
            The updated CPU drawing with its existing face layout.
        changed
            The occurrences with a new placement.

        Examples
        --------
        >>> renderer.update_placements(drawing, {target.guid})  # doctest: +SKIP

        """
        if self._target.guid not in changed:
            return
        if self._local:
            translation = np.asarray(self._target.worldtransformation.translation_vector, dtype=np.float32)
            self._translation = translation - self._upload_translation
            return
        try:
            rows = drawing.vertices[self._source_rows]
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._buffer)
            GL.glBufferSubData(GL.GL_ARRAY_BUFFER, 0, rows.nbytes, rows)
            if drawing.normals is not None:
                rows = drawing.normals[self._source_rows]
                GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._normal_buffer)
                GL.glBufferSubData(GL.GL_ARRAY_BUFFER, 0, rows.nbytes, rows)
        finally:
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)

    def draw(
        self,
        matrix: NDArray[np.float32],
        width: int,
        height: int,
        background: "RGB",
        *,
        highlight: "tuple[tuple[range, ...], RGB] | None" = None,
        selected: frozenset["UUID"] = frozenset(),
        pixel_ratio: float = 1.0,
        lit: bool = True,
        opacity: float = 1.0,
        arrowheads: tuple["ProjectedArrowhead", ...] = (),
    ) -> None:
        """Render the benchmark's opaque faces through the stock viewport paint path.

        Parameters
        ----------
        matrix, width, height, background
            Camera transform, physical framebuffer dimensions, and background.
        highlight, selected
            Face ranges and occurrence IDs selected in the Viewer.
        pixel_ratio, lit, opacity, arrowheads
            The stock draw settings. The benchmark uses opaque faces without arrowheads.

        Examples
        --------
        >>> renderer.draw(np.eye(4, dtype=np.float32), 800, 600, (0.1, 0.2, 0.3))  # doctest: +SKIP

        """
        if opacity != 1.0 or arrowheads:
            raise ValueError("The indexed benchmark draws opaque faces only.")
        if self._local:
            matrix = matrix.copy()
            matrix[:, 3] += matrix[:, :3] @ self._translation
        super().draw(matrix, width, height, background, highlight=highlight, selected=selected, pixel_ratio=pixel_ratio, lit=lit)

    def _draw_opaque(self, spans: tuple[range, ...], selected: frozenset["UUID"], pixel_ratio: float) -> None:
        """Draw the single mesh with its resident element buffer.

        Parameters
        ----------
        spans, selected
            Selection ranges and occurrence IDs supplied by the viewport.
        pixel_ratio
            Physical pixels per logical pixel.

        Examples
        --------
        >>> renderer._draw_opaque((), frozenset(), 1.0)  # doctest: +SKIP

        """
        GL.glUniform1i(self._round_points, False)
        GL.glUniform1i(self._selected_uniform, bool(spans))
        GL.glDrawElements(GL.GL_TRIANGLES, self._index_count, GL.GL_UNSIGNED_INT, c_void_p(0))


def main() -> None:
    """Run one indexed variant and print the same metrics as the stock benchmark.

    Examples
    --------
    Run from the checkout in a native desktop session.

    ```sh
    uv run python -m benchmarks.indexed_faces local --trials 12 --edits 5
    ```
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("placement", choices=("world", "local"))
    parser.add_argument("--grid-size", type=int, default=500)
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument("--edits", type=int, default=5)
    args = parser.parse_args()
    if min(args.grid_size, args.trials, args.edits) < 1:
        parser.error("Geometry and sample counts must be positive.")
    config = BenchmarkConfig("mesh-faces", grid_size=args.grid_size, trials=args.trials, edits=args.edits)
    report = benchmark(config, renderer_type=IndexedFaceRenderer, renderer_factory=partial(IndexedFaceRenderer, local=args.placement == "local"))
    report["face_buffer"] = args.placement
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
