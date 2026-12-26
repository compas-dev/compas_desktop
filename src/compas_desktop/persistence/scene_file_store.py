"""Store a document's Core scenes and shared bindings in one file."""

from contextlib import nullcontext
from dataclasses import asdict
from itertools import chain
from json import dumps
from json import loads
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID
from zipfile import ZIP_DEFLATED
from zipfile import BadZipFile
from zipfile import ZipFile

from compas.colors import Color
from compas.colors import ColorDict
from compas.data import Data
from compas.data import DecoderError
from compas.data import json_dumps
from compas.data import json_loads
from compas.data.encoders import cls_from_dtype
from compas.geometry import GaussianSplats
from compas.geometry import brep_json_context
from compas.scene import MeshObject
from compas.scene import Scene

from ..editor import SceneDocument
from ..interaction import Camera
from ..interaction import CameraSettings
from ..interaction import View
from ..mesh_colormap import PALETTE_NAMES
from ..mesh_colormap import MeshColorMap


class SceneFileStore:
    """Read and write .compasscene archives.

    Parameters
    ----------
    brep_backend
        Receiving BRep codec key for JSON loads. Defaults to the installed Open CASCADE codec.
        Pass `None` to inherit the active Core JSON context.

    Examples
    --------
    >>> document = SceneDocument(Scene(name="Wall", context="ViewerPrototype"))
    >>> store = SceneFileStore()
    >>> with TemporaryDirectory() as directory:
    ...     path = Path(directory) / "wall.compasscene"
    ...     store.save(document, path)
    ...     reopened = store.load(path)
    >>> reopened.scene.name
    'Wall'

    """

    suffix = ".compasscene"

    def __init__(self, *, brep_backend: str | None = "occ") -> None:
        """Configure the receiving backend for BRep items in archives.

        Parameters
        ----------
        brep_backend
            Receiving codec registered with Core. Pass `None` to inherit the active Core JSON context.

        Examples
        --------
        >>> store = SceneFileStore()

        """
        self._brep_backend = brep_backend

    def load(self, path: Path) -> SceneDocument:
        """Load the scenes, item store, saved camera views, and mesh color maps.

        Migrate older scene settings before resolving their saved item references.

        Parameters
        ----------
        path
            The filesystem path used by the operation.

        Returns
        -------
        SceneDocument
            The loaded document with all referenced items bound.

        Examples
        --------
        >>> document = SceneDocument(Scene(name="Survey", context="ViewerPrototype"))
        >>> store = SceneFileStore()
        >>> with TemporaryDirectory() as directory:
        ...     path = Path(directory) / "survey.compasscene"
        ...     store.save(document, path)
        ...     reopened = store.load(path)
        >>> reopened.scene.name
        'Survey'

        """
        active_guid = None
        try:
            with ZipFile(path) as archive:
                names = archive.namelist()
                if "scenes.json" in names:
                    collection = loads(archive.read("scenes.json"))
                    if not isinstance(collection, dict) or set(collection) != {"active_scene_guid", "scenes"}:
                        raise ValueError("Invalid scene collection in the document archive.")
                    records = collection["scenes"]
                    if not isinstance(records, list) or not records or not isinstance(collection["active_scene_guid"], str):
                        raise ValueError("A scene collection needs an active scene GUID and at least one scene.")
                    active_guid = UUID(collection["active_scene_guid"])
                    payloads = [dumps(record) for record in records]
                else:
                    payloads = [archive.read("scene.json").decode("utf-8")]
                items = self._decode_data(archive.read("items.json").decode("utf-8"))
                views = _decode_saved_views(archive.read("views.json")) if "views.json" in names else {}
                colormaps = _decode_mesh_colormaps(archive.read("colormaps.json")) if "colormaps.json" in names else {}
            if not isinstance(items, list) or not all(isinstance(item, Data) for item in items):
                raise TypeError("The archive member items.json must contain a list of COMPAS Data objects.")
            item_store = {item.guid: item for item in items}
            if len(item_store) != len(items):
                raise ValueError("Duplicate item GUID in the scene archive.")
            scenes = [_decode_scene(payload, item_store) for payload in payloads]
        except (BadZipFile, KeyError) as error:
            raise ValueError(f"Invalid COMPAS scene archive: {path.name}.") from error
        except DecoderError as error:
            raise ValueError(f"Could not decode {path.name}: {error}") from error
        document = SceneDocument(scenes[0], item_store=item_store, saved_views=views)
        for scene in scenes[1:]:
            document._add_scene(scene)
        if active_guid is not None:
            document._activate_scene(active_guid)
        for scene in scenes:
            _check_bindings(scene)
        for (scene_guid, guid), colormap in colormaps.items():
            if scene_guid not in document.scenes or not isinstance(document.scenes[scene_guid].object_store.get(guid), MeshObject):
                raise ValueError(f"Mesh color map refers to a missing mesh occurrence in {path.name}.")
            document._mesh_colormaps[scene_guid, guid] = colormap
        return document

    def load_data(self, path: Path) -> list[Data]:
        """Read COMPAS JSON data or a Gaussian splat PLY or SPZ file.

        Parameters
        ----------
        path
            The JSON, Gaussian splat PLY, or SPZ file to read.

        Returns
        -------
        list[Data]
            The decoded items, in file order.

        Examples
        --------
        >>> from compas.data import json_dump
        >>> from compas.geometry import Point
        >>> with TemporaryDirectory() as directory:
        ...     path = Path(directory) / "point.json"
        ...     json_dump(Point(1, 2, 3), path)
        ...     items = SceneFileStore().load_data(path)
        >>> tuple(items[0])
        (1.0, 2.0, 3.0)

        """
        read_splats = {".ply": GaussianSplats.from_ply, ".spz": GaussianSplats.from_spz}.get(path.suffix.lower())
        if read_splats is not None:
            splats = read_splats(path)
            splats.name = path.stem
            return [splats]
        items = self._decode_data(path.read_text(encoding="utf-8"))
        if isinstance(items, Data):
            return [items]
        if isinstance(items, list) and all(isinstance(item, Data) for item in items):
            return items
        raise TypeError("Choose a COMPAS JSON file containing one data item or a list of data items.")

    def _decode_data(self, payload: str) -> object:
        """Decode the given item data in the configured COMPAS JSON context.

        Parameters
        ----------
        payload
            The serialized COMPAS JSON.

        Returns
        -------
        object
            The decoded value, before validation by the caller.

        Examples
        --------
        >>> SceneFileStore()._decode_data("[]")
        []

        """
        codec = nullcontext() if self._brep_backend is None else brep_json_context(backend=self._brep_backend)
        with codec:
            return json_loads(payload)

    def save(self, document: SceneDocument, path: Path) -> None:
        """Atomically save scenes, items, named camera views, and mesh color maps.

        A single scene retains the original archive format.

        Parameters
        ----------
        document
            The working scene document.
        path
            The filesystem path used by the operation.

        Examples
        --------
        >>> scene = Scene(context="ViewerPrototype")
        >>> document = SceneDocument(scene)
        >>> store = SceneFileStore()
        >>> with TemporaryDirectory() as directory:
        ...     path = Path(directory) / "survey.compasscene"
        ...     store.save(document, path)
        ...     saved = path.is_file()
        >>> saved
        True

        """
        scenes = list(document.scenes.values())
        for scene in scenes:
            _check_bindings(scene)
        if len(scenes) == 1:
            scene_member = "scene.json"
            description = json_dumps(document.scene)
        else:
            scene_member = "scenes.json"
            description = json_dumps({"active_scene_guid": str(document.scene.guid), "scenes": scenes})
        bindings = json_dumps(list(document.item_store.values()))
        views = dumps({name: asdict(settings) for name, settings in document.saved_views.items()}, allow_nan=False) if document.saved_views else None
        colormaps = [
            {"scene": str(scene_guid), "object": str(guid), **asdict(colormap)}
            for (scene_guid, guid), colormap in document.mesh_colormaps.items()
            if scene_guid in document.scenes and guid in document.scenes[scene_guid].object_store
        ]
        with TemporaryDirectory(dir=path.parent) as directory:
            staged = Path(directory) / path.name
            with ZipFile(staged, "w", compression=ZIP_DEFLATED) as archive:
                archive.writestr(scene_member, description)
                archive.writestr("items.json", bindings)
                if views is not None:
                    archive.writestr("views.json", views)
                if colormaps:
                    archive.writestr("colormaps.json", json_dumps(colormaps))
            staged.replace(path)


def _decode_scene(payload: str, item_store: dict[UUID, Data]) -> Scene:
    """Decode a stored Core scene using explicit migration for older schemas.

    Parameters
    ----------
    payload
        The serialized Core scene.
    item_store
        The shared item store used to resolve references during migration.

    Returns
    -------
    Scene
        The decoded scene.

    Examples
    --------
    >>> _decode_scene(json_dumps(Scene("Survey")), {}).name
    'Survey'

    """
    try:
        scene = json_loads(payload)
    except (DecoderError, KeyError, TypeError, ValueError):
        scene = _migrate_legacy_scene(loads(payload), item_store)
        if scene is None:
            raise
    if not isinstance(scene, Scene):
        raise TypeError("A document can only contain Core Scene records.")
    return scene


def _migrate_legacy_scene(envelope: object, item_store: dict[UUID, Data]) -> Scene | None:
    """Decode an older COMPAS scene through Core's migration API.

    Parameters
    ----------
    envelope
        The scene record parsed with the standard JSON decoder.
    item_store
        Independently decoded items referenced by the scene.

    Returns
    -------
    Scene | None
        The migrated scene, or None for a current scene or another data type.

    Examples
    --------
    >>> envelope = loads(json_dumps(Scene("Survey")))
    >>> envelope["data"]["version"] = 8
    >>> _migrate_legacy_scene(envelope, {}).name
    'Survey'

    """
    if not isinstance(envelope, dict) or not isinstance(dtype := envelope.get("dtype"), str) or not isinstance(payload := envelope.get("data"), dict):
        return None
    try:
        scene_type = cls_from_dtype(dtype, envelope.get("inheritance"))
    except ValueError:
        return None
    if issubclass(scene_type, Scene) and payload.get("version") != scene_type.SCHEMA_VERSION:
        return scene_type.from_legacy_data(envelope, item_store=item_store)
    return None


def _decode_saved_views(payload: bytes) -> dict[str, CameraSettings]:
    """Read and validate the optional camera bookmarks in a scene archive.

    Parameters
    ----------
    payload
        The JSON bytes from the archive's views member.

    Returns
    -------
    dict[str, CameraSettings]
        The saved settings keyed by name in their original order.

    Examples
    --------
    >>> settings = Camera().settings
    >>> _decode_saved_views(dumps({"Overview": asdict(settings)}).encode()) == {"Overview": settings}
    True

    """
    camera = Camera()
    try:
        records = loads(payload)
        if not isinstance(records, dict):
            raise TypeError("Expected saved views keyed by name.")
        views = {}
        for name, data in records.items():
            x, y, z = map(float, data["target"])
            settings = CameraSettings(**(data | {"view": View(data["view"]), "target": (x, y, z)}))
            camera.set_settings(settings)
            views[name] = settings
        return views
    except (KeyError, OverflowError, TypeError, ValueError) as error:
        raise ValueError(f"Invalid saved camera views. {error}") from error


def _decode_mesh_colormaps(payload: bytes) -> dict[tuple[UUID, UUID], MeshColorMap]:
    """Read the applied color maps and the original vertex colors they replaced.

    Parameters
    ----------
    payload
        The saved color maps from the document archive.

    Returns
    -------
    dict[tuple[UUID, UUID], MeshColorMap]
        Maps keyed by scene and mesh occurrence GUID.

    Examples
    --------
    >>> _decode_mesh_colormaps(b"[]")
    {}

    """
    records = json_loads(payload.decode("utf-8"))
    if not isinstance(records, list):
        raise ValueError("Expected a list of saved mesh color maps.")
    colormaps = {}
    try:
        for record in records:
            key = UUID(record["scene"]), UUID(record["object"])
            source = record["source"]
            palette = record["palette"]
            lower, upper = record["bounds"]
            fixed, show_legend = record["fixed"], record["show_legend"]
            previous_colors, previous_interpolation = record["previous_colors"], record["previous_interpolation"]
            if isinstance(palette, list) and len(palette) == 256 and all(isinstance(color, Color) for color in palette):
                palette = tuple(palette)
            elif palette not in PALETTE_NAMES:
                raise ValueError("Unknown color palette.")
            if not all(isinstance(flag, bool) for flag in (fixed, show_legend, previous_interpolation)):
                raise ValueError("Expected boolean mesh color map settings.")
            if not isfinite(lower) or not isfinite(upper) or lower > upper or (fixed and lower == upper):
                raise ValueError("Invalid color map range.")
            if (source is not None and not isinstance(source, str)) or not isinstance(previous_colors, ColorDict) or key in colormaps:
                raise ValueError("Invalid mesh color map record.")
            colormaps[key] = MeshColorMap(source, palette, (lower, upper), fixed, show_legend, previous_colors, previous_interpolation)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"Invalid saved mesh color maps. {error}") from error
    return colormaps


def _check_bindings(scene: Scene) -> set[UUID]:
    """Validate and collect the item GUIDs referenced by a scene.

    Parameters
    ----------
    scene
        The Core scene.

    Returns
    -------
    set[UUID]
        The GUIDs referenced by scene objects and annotations.

    Examples
    --------
    >>> scene = Scene(context="ViewerPrototype")
    >>> _ = scene.add_group("Assembly")
    >>> _check_bindings(scene)
    set()

    """
    items = scene.item_store
    referenced = set()
    for entry in chain(scene.object_store.values(), scene.annotations):
        guid = entry.item_guid
        if guid is None:
            continue
        if guid not in items:
            raise ValueError(f"{entry.name!r} (scene entry {entry.guid}) references missing item {guid}.")
        referenced.add(guid)
    return referenced
