"""Compare a simulated arch survey with its nominal COMPAS geometry."""

from math import pi

import numpy as np

from compas.geometry import Arc
from compas.geometry import Box
from compas.geometry import Frame
from compas.geometry import GaussianSplats
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import View
from compas_desktop import Viewer
from compas_desktop import ViewerConfig
from compas_desktop import ViewportConfig

radius = 1.5
spring_height = 1.2
angles = np.linspace(0, pi, 150)
deviation = 0.12 * np.sin(4 * angles)
measured_radius = radius + deviation
positions = np.column_stack((measured_radius * np.cos(angles), np.full_like(angles, -0.10), spring_height + measured_radius * np.sin(angles)))
scales = np.tile([0.035, 0.013, 0.02], (len(angles), 1))
half_angle = -(angles + pi / 2) / 2
rotations = np.column_stack((np.cos(half_angle), np.zeros_like(angles), np.sin(half_angle), np.zeros_like(angles)))
weight = (deviation / 0.12 + 1) / 2
colors = (1 - weight[:, None]) * [0.20, 0.57, 0.96] + weight[:, None] * [0.98, 0.44, 0.16]
coefficients = (colors - 0.5)[:, None, :] * (2 * np.sqrt(pi))

scene = Scene("Arch survey comparison")
model = scene.add_group("Nominal model")
frame = Frame([0, 0, spring_height], [1, 0, 0], [0, 0, 1])
model.add(Arc(radius, 0, pi, frame=frame), name="Nominal arch", color="#A3AAB4", stroke_width=2)
pier = Box(0.30, 0.36, spring_height)
for x in (-radius, radius):
    model.add(pier, name="Pier", color="#838D9C", transformation=Translation.from_vector([x, 0, spring_height / 2]))

splats = GaussianSplats(positions, scales, rotations, np.full(len(angles), 0.90), coefficients)
scene.add(splats, name="Simulated survey")
config = ViewerConfig(viewport=ViewportConfig(initial_view=View.FRONT, show_grid=False))
Viewer(SceneDocument(scene), config=config).show()
