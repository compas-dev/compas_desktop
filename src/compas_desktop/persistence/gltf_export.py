"""Write Viewer scene primitives through Core's glTF writer."""

from typing import TYPE_CHECKING

import numpy as np

from compas.files import GLTFDocument
from compas.files import write_gltf
from compas.files.gltf.constants import MODE_LINES
from compas.files.gltf.constants import MODE_POINTS
from compas.files.gltf.constants import MODE_TRIANGLES
from compas.files.gltf.data_classes import MaterialData
from compas.files.gltf.data_classes import PBRMetallicRoughnessData
from compas.files.gltf.data_classes import PrimitiveData
from compas.files.gltf.gltf_mesh import GLTFMesh

if TYPE_CHECKING:
    from pathlib import Path

    from compas.scene import SceneObject

    from .scene_export import ExportBatches

_MODES = {1: MODE_POINTS, 2: MODE_LINES, 3: MODE_TRIANGLES}


def write_scene_gltf(path: "Path", name: str, roots: tuple["SceneObject", ...], batches: "ExportBatches") -> None:
    """Write embedded glTF with scene hierarchy, geometry, colors, and opacity.

    Parameters
    ----------
    path
        The destination glTF file.
    name
        The source scene name.
    roots
        The branches to export.
    batches
        World-space triangle, stroke, and marker batches keyed by occurrence GUID.

    Examples
    --------
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as directory:
    ...     path = Path(directory) / "assembly.gltf"
    ...     write_scene_gltf(path, "Assembly", (), {})
    ...     path.is_file()
    True

    """
    document = GLTFDocument()
    result = document.add_scene(name=name)
    document.default_scene_key = result.key
    nodes = {}
    materials = {}
    for root in roots:
        for obj in (root, *root.descendants):
            parent = obj.parent
            owner = result if obj is root or parent is None else nodes[parent.guid]
            node = owner.add_child(obj.name)
            nodes[obj.guid] = node
            primitives = []
            for count, rows, _ in batches.get(obj.guid, ()):
                if obj.opacity not in materials:
                    material = MaterialData(
                        pbr_metallic_roughness=PBRMetallicRoughnessData(base_color_factor=[1.0, 1.0, 1.0, obj.opacity], metallic_factor=0.0, roughness_factor=1.0),
                        alpha_mode="BLEND" if obj.opacity < 1.0 else "OPAQUE",
                        double_sided=True,
                    )
                    materials[obj.opacity] = document.add_material(material)
                # Rotate Z-up Core coordinates to the glTF Y-up coordinate system.
                positions = rows[:, [0, 2, 1]] * np.array([1, 1, -1])
                primitives.append(PrimitiveData({"POSITION": positions.tolist(), "COLOR_0": rows[:, 3:].tolist()}, material=materials[obj.opacity], mode=_MODES[count]))
            if primitives:
                node.mesh_key = GLTFMesh(primitives, document, mesh_name=obj.name).key
    write_gltf(path, document, format="gltf", embed_data=True)
