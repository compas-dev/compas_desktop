"""Open a capped cylinder and a trimmed face using Open CASCADE."""

from math import sqrt

from compas.geometry import Brep
from compas.geometry import Circle
from compas.geometry import Cylinder
from compas.geometry import Frame
from compas.geometry import Plane
from compas.geometry import Translation
from compas.scene import Scene
from compas_viewer_prototype import SceneDocument
from compas_viewer_prototype import Viewer
from compas_viewer_prototype.persistence import SceneFileStore


def brep_scene() -> Scene:
    """Build a sample scene in millimetres with an OCC solid and trimmed face.

    Returns
    -------
    Scene
        The two BRep occurrences with independent display settings.

    Examples
    --------
    With COMPAS OCC installed, build the scene before starting the Viewer.

    >>> scene = brep_scene()  # doctest: +SKIP
    >>> len(scene.objects)  # doctest: +SKIP
    2

    """
    from compas_occ import brep  # pyright: ignore[reportMissingImports]

    diagonal = sqrt(0.5)
    frame = Frame([0, 0, 0], [diagonal, 0, diagonal], [0, 1, 0])
    solid = Brep.from_cylinder(Cylinder(1.25, 3.6, frame=frame))
    solid.units = "mm"
    outer = brep.OCCBrepLoop.from_edges([brep.OCCBrepEdge.from_circle(Circle(1.75))])
    inner = brep.OCCBrepLoop.from_edges([brep.OCCBrepEdge.from_circle(Circle(0.65))])
    face = brep.OCCBrepFace.from_plane(Plane.worldXY(), boundary=outer, holes=[inner])
    trimmed = Brep(face.native_face, units="mm")

    scene = Scene("Boundary representations")
    scene.add(solid, name="Capped cylinder", transformation=Translation.from_vector([-3, 0, 0]), color="D78C5F", edge_color="F2BA98", edge_width=2)
    scene.add(
        trimmed,
        name="Trimmed face with a hole",
        transformation=Translation.from_vector([3, 0, 0]),
        color="419E93",
        edge_color="9ADFD6",
        edge_width=3,
        vertex_color="FFCC80",
        vertex_size=9,
    )
    return scene


if __name__ == "__main__":
    Viewer(SceneDocument(brep_scene()), store=SceneFileStore(brep_backend="occ")).show()
