"""Shared fixtures for testing runnable documentation examples."""

from pathlib import Path
from runpy import run_path
from unittest.mock import create_autospec

import pytest

import compas_desktop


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
def masonry_example(example_viewer_call):
    """Capture the layout and document supplied by the masonry example."""
    return example_viewer_call("masonry_viewer")


@pytest.fixture
def masonry_document(masonry_example):
    """Provide a fresh copy of the masonry example's document."""
    return masonry_example.args[0]
