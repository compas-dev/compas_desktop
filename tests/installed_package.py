"""Type-check and smoke-test an installed Viewer distribution with pinned Core."""

from importlib.metadata import distribution
from pathlib import Path
from typing import assert_type

import compas_desktop
from compas.geometry import Box
from compas.geometry import Brep
from compas.scene import BoxObject
from compas.scene import Scene
from compas_desktop import SceneDocument
from compas_desktop import Viewer
from compas_desktop.assets import icon_resource
from compas_desktop.assets import shader_source


def verify_installation() -> None:
    """Check the installed package metadata, resources, and public API.

    Run in the artifact's environment with Qt set to the offscreen platform.

    Examples
    --------
    >>> verify_installation()  # doctest: +SKIP

    """
    package = distribution("compas-desktop")
    assert any(plugin.group == "compas.plugins" and plugin.value == "compas_desktop.plugins" for plugin in package.entry_points)
    assert package.metadata["Requires-Python"] == ">=3.12"
    installed = package.locate_file("compas_desktop/__init__.py")
    assert Path(compas_desktop.__file__).resolve() == Path(str(installed)).resolve()
    assert Path(str(package.locate_file("compas_desktop/py.typed"))).is_file()
    assert icon_resource("focus").is_file()
    assert "void main" in shader_source("mesh.vert")
    assert "void main" in shader_source("mesh.frag")
    assert "void main" in shader_source("mesh_edge.geom")

    brep = Brep.from_box(Box())
    assert type(brep.native_brep).__module__.split(".")[0] == "compas_occt"
    assert abs(brep.volume - 1.0) < 1e-12
    assert len(brep.to_tessellation().triangles) == 12

    scene = Scene()
    occurrence = scene.add(Box(), show_vertices=True)
    assert isinstance(occurrence, BoxObject) and occurrence.show_vertices
    document = assert_type(SceneDocument(scene), SceneDocument)
    viewer = assert_type(Viewer(document), Viewer)
    try:
        assert assert_type(viewer.scene, Scene) is scene
        viewer.select_object(occurrence.guid)
        assert viewer.selected_object_guids == (occurrence.guid,)
    finally:
        viewer.window.close()


if __name__ == "__main__":
    verify_installation()
