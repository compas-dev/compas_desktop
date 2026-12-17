"""Prepare Core Gaussian splats for the Desktop viewport."""

import numpy as np
from scipy.spatial.transform import Rotation

from compas.geometry import GaussianSplats
from compas.scene import GeometryObject

from .gaussian_drawing import GaussianDrawing
from .scene_drawing import ObjectDrawing


def draw_gaussian_splats(target: GeometryObject, splats: GaussianSplats) -> ObjectDrawing:
    """Apply the occurrence's placement and opacity to the Gaussian kernels.

    Parameters
    ----------
    target
        The occurrence owning the splats and their placement.
    splats
        The bound COMPAS Gaussian kernels in item coordinates.

    Returns
    -------
    ObjectDrawing
        The world-space Gaussian drawing for the occurrence.

    Examples
    --------
    >>> splats = GaussianSplats([[0, 0, 0]], [[1, 1, 1]], [[1, 0, 0, 0]], [0.5], [[[0, 0, 0]]])
    >>> draw_gaussian_splats(GeometryObject(splats), splats).splats[0].rows.shape
    (1, 17)

    """
    faces = np.empty((0, 6), dtype=np.float32)
    opacity = np.clip(splats.opacities * target.opacity, 0, 1)
    valid = (
        (opacity >= 1 / 255)
        & np.isfinite(splats.positions).all(axis=1)
        & np.isfinite(splats.rotations).all(axis=1)
        & np.any(splats.rotations != 0, axis=1)
        & np.isfinite(splats.scales).all(axis=1)
        & np.all(splats.scales > 0, axis=1)
        & np.isfinite(splats.sh[:, 0]).all(axis=1)
    )
    if not np.any(valid):
        return ObjectDrawing(faces, ())

    world = np.asarray(target.worldtransformation.matrix)
    quaternions = splats.rotations[valid][:, [1, 2, 3, 0]]  # SciPy expects XYZW.
    axes = Rotation.from_quat(quaternions).as_matrix() * splats.scales[valid, None, :]
    rows = np.empty((np.count_nonzero(valid), 17), dtype=np.float32)
    rows[:, :3] = splats.positions[valid] @ world[:3, :3].T + world[:3, 3]
    rows[:, 3:12] = (world[:3, :3] @ axes).transpose(0, 2, 1).reshape(-1, 9)
    rows[:, 12:15] = splats.colors[valid]
    rows[:, 15] = opacity[valid]
    rows[:, 16] = splats.antialiased
    return ObjectDrawing(faces, (), splats=(GaussianDrawing(target.guid, rows),))
