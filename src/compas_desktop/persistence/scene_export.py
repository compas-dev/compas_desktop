"""Export Core scenes as lossless JSON or graphics exchange files."""

from collections.abc import Iterable
from json import dumps
from json import loads
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from uuid import UUID

import numpy as np

from compas.data import Data
from compas.data import DecoderError
from compas.data import json_dump
from compas.data import json_load
from compas.data import json_loads
from compas.scene import Scene

from ..editor.scene_objects import selected_roots
from ..rendering import SceneRenderer
from .gltf_export import write_scene_gltf
from .scene_file_store import _check_bindings
from .scene_file_store import _migrate_legacy_scene
from .usd_export import write_scene_usd

if TYPE_CHECKING:
    from compas.scene import SceneObject

    from ..rendering.scene_drawing import VertexRows

type ExportBatches = dict[UUID, list[tuple[int, "VertexRows", float]]]


def export_scene(scene: Scene, path: Path, *, selection: Iterable[UUID] | None = None, renderer: SceneRenderer | None = None) -> None:
    """Write all or selected scene branches and their referenced items.

    Parameters
    ----------
    scene
        The source Core scene.
    path
        The destination with a .json, .usda, .usd, or .gltf suffix.
    selection
        Optional occurrence GUIDs. Selecting a group includes its descendants.
    renderer
        Optional renderer registry for graphical exports, including app-owned types.

    Examples
    --------
    >>> scene = Scene()
    >>> _ = scene.add_group("Assembly")
    >>> with TemporaryDirectory() as directory:
    ...     path = Path(directory) / "scene.json"
    ...     export_scene(scene, path)
    ...     reopened = load_scene_json(path)
    >>> reopened.objects[0].name
    'Assembly'

    """
    suffix = path.suffix.lower()
    if suffix not in {".json", ".usda", ".usd", ".gltf"}:
        raise ValueError("Choose a JSON, USD, or glTF file extension.")
    roots = scene.root.children if selection is None else selected_roots(scene, selection)
    if selection is not None and not roots:
        raise ValueError("Select at least one scene object to export.")
    with TemporaryDirectory(dir=path.parent) as directory:
        staged = Path(directory) / path.name
        if suffix == ".json":
            exported = scene if selection is None else _selected_scene(scene, roots)
            referenced = _check_bindings(exported)
            items = [item for guid, item in exported.item_store.items() if guid in referenced]
            json_dump({"scene": exported, "items": items}, staged, pretty=True)
        else:
            included = None if selection is None else frozenset(obj.guid for root in roots for obj in (root, *root.descendants))
            drawing = (renderer or SceneRenderer()).draw(scene, include=included)
            if drawing.splats:
                raise ValueError("Gaussian splats require COMPAS Scene JSON or a COMPAS Scene document for export.")
            batches: ExportBatches = {}
            for guid, span in drawing.ranges.items():
                batches[guid] = [(3, drawing.vertices[span.start : span.stop], 0)]
            for batch in drawing.components:
                if len(batch.rows):
                    batches.setdefault(batch.guid, []).append((int(batch.primitive), batch.rows, batch.size))
            if any(not np.isfinite(rows).all() for parts in batches.values() for _, rows, _ in parts):
                raise ValueError("The scene contains geometry or colors with non-finite values.")
            if suffix == ".gltf":
                write_scene_gltf(staged, scene.name, roots, batches)
            else:
                write_scene_usd(staged, scene.name, roots, batches)
        staged.replace(path)


def load_scene_json(path: Path) -> Scene:
    """Read an exported COMPAS Scene JSON file and restore its bindings.

    Migrate older scene settings before resolving their saved item references.

    Parameters
    ----------
    path
        The JSON file containing a Core scene and associated item data.

    Returns
    -------
    Scene
        The scene with all referenced items bound.

    Examples
    --------
    >>> with TemporaryDirectory() as directory:
    ...     path = Path(directory) / "scene.json"
    ...     export_scene(Scene("Assembly"), path)
    ...     loaded = load_scene_json(path)
    >>> loaded.name
    'Assembly'

    """
    try:
        data = json_load(path)
    except (DecoderError, KeyError, TypeError, ValueError):
        raw = loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise
        items = json_loads(dumps(raw.get("items")))
        if not isinstance(items, list) or not all(isinstance(item, Data) for item in items):
            raise TypeError("Expected a list of bound COMPAS items.")
        item_store = {item.guid: item for item in items}
        if len(item_store) != len(items):
            raise ValueError("Duplicate item GUID in the scene export.")
        migrated = _migrate_legacy_scene(raw.get("scene"), item_store)
        if migrated is None:
            raise
        data = {"scene": migrated, "items": items}
    if not isinstance(data, dict) or not isinstance(data.get("scene"), Scene):
        raise TypeError("Expected an exported COMPAS Scene JSON file.")
    scene = data["scene"]
    items = data.get("items")
    if not isinstance(items, list) or not all(isinstance(item, Data) for item in items):
        raise TypeError("Expected a list of bound COMPAS items.")
    scene.bind_many(items)
    _check_bindings(scene)
    return scene


def _selected_scene(source: Scene, roots: tuple["SceneObject", ...]) -> Scene:
    """Copy selected branches into a standalone scene at their world placements.

    Parameters
    ----------
    source
        The source scene supplying the name and referenced items.
    roots
        The selected roots in scene order.

    Returns
    -------
    Scene
        The selected occurrences and only their referenced items.

    Examples
    --------
    >>> source = Scene("Assembly")
    >>> selected = source.add_group("Detail")
    >>> _selected_scene(source, (selected,)).objects[0].guid == selected.guid
    True

    """
    result = Scene(source.name, _detect_context=False)
    items = {}
    for root in roots:
        for obj in (root, *root.descendants):
            copy = obj.copy(copy_guid=True)
            source_parent = obj.parent
            if obj is root or source_parent is None:
                parent = None
                copy.transformation = obj.worldtransformation
            else:
                parent = result.object(source_parent.guid)
            result.add_object(copy, parent=parent)
            if obj.item_guid is not None:
                items[obj.item_guid] = source.item(obj.item_guid, object_guid=obj.guid)
    result.bind_many(items.values())
    return result
