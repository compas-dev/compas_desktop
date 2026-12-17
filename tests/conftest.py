"""Shared fixtures for testing runnable documentation examples."""

from pathlib import Path
from runpy import run_path
from unittest.mock import create_autospec

import pytest

import compas_desktop
from compas.geometry import Box
from compas.geometry import Translation
from compas.scene import Scene
from compas_desktop import SceneDocument


@pytest.fixture
def example_viewer_call(monkeypatch):
    """Run an example and capture the arguments of its Viewer launch."""

    def run_example(name):
        script = Path(__file__).resolve().parents[1] / "docs" / "examples" / f"{name}.py"
        constructor = create_autospec(compas_desktop.Viewer)
        with monkeypatch.context() as patch:
            patch.setattr(compas_desktop, "Viewer", constructor)
            run_path(str(script))
        constructor.assert_called_once()
        constructor.return_value.show.assert_called_once_with()
        return constructor.call_args

    return run_example


@pytest.fixture
def inspection_example(example_viewer_call):
    """Capture the launch configuration from the customisation guide."""
    return example_viewer_call("customisation/inspection_viewer")


@pytest.fixture
def masonry_document():
    """Build a wall with independent placements of shared mesh geometry."""
    scene = Scene(context="ViewerPrototype")
    mesh = Box(0.96, 0.42, 0.44).to_polygonal_surface().to_mesh()
    colors = ("#B87960", "#9E5945", "#C19067")
    for row in range(3):
        for column in range(4):
            scene.add(
                mesh,
                name=f"Block {row * 4 + column + 1}",
                color=colors[(row + column) % len(colors)],
                transformation=Translation.from_vector([column + 0.5 * (row % 2), 0, row * 0.48]),
            )
    return SceneDocument(scene)
