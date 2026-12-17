"""Display a synthetic ring of oriented Gaussian splats."""

import numpy as np

from compas.geometry import GaussianSplats
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer

angles = np.linspace(0, 2 * np.pi, 180, endpoint=False)
positions = np.column_stack((3 * np.cos(angles), 3 * np.sin(angles), 0.6 * np.sin(3 * angles)))
scales = np.tile([0.16, 0.075, 0.075], (len(angles), 1))
half_yaw = (angles + np.pi / 2) / 2
rotations = np.column_stack((np.cos(half_yaw), np.zeros((len(angles), 2)), np.sin(half_yaw)))
colors = np.column_stack((0.54 + 0.34 * np.cos(angles), 0.59 + 0.32 * np.sin(angles), np.full(len(angles), 0.92)))
coefficients = (colors - 0.5)[:, None, :] * (2 * np.sqrt(np.pi))
splats = GaussianSplats(positions, scales, rotations, np.full(len(angles), 0.82), coefficients)

scene = Scene("Gaussian Splats")
scene.add(splats, name="Splat ring")
Viewer(SceneDocument(scene)).show()
