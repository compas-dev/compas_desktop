"""Store a Core scene and its independently serialized bindings in one file."""

from contextlib import nullcontext
from dataclasses import asdict
from itertools import chain
from json import dumps
from json import loads
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID
from zipfile import ZIP_DEFLATED
from zipfile import BadZipFile
from zipfile import ZipFile

from compas.data import Data
from compas.data import DecoderError
from compas.data import json_dumps
from compas.data import json_loads
from compas.data.encoders import cls_from_dtype
from compas.geometry import GaussianSplats
from compas.geometry import brep_json_context
from compas.scene import Scene

from ..editor import SceneDocument
from ..interaction import Camera
from ..interaction import CameraSettings
from ..interaction import View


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
        """Load a scene with its item store and any saved camera views.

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
        try:
            with ZipFile(path) as archive:
                payload = archive.read("scene.json").decode("utf-8")
                items = self._decode_data(archive.read("items.json").decode("utf-8"))
                views = _decode_saved_views(archive.read("views.json")) if "views.json" in archive.namelist() else {}
            if not isinstance(items, list) or not all(isinstance(item, Data) for item in items):
                raise TypeError("The archive member items.json must contain a list of COMPAS Data objects.")
            item_store = {item.guid: item for item in items}
            if len(item_store) != len(items):
                raise ValueError("Duplicate item GUID in the scene archive.")
            try:
                scene = json_loads(payload)
            except (DecoderError, KeyError, TypeError, ValueError):
                scene = _migrate_legacy_scene(loads(payload), item_store)
                if scene is None:
                    raise
        except (BadZipFile, KeyError) as error:
            raise ValueError(f"Invalid COMPAS scene archive: {path.name}.") from error
        except DecoderError as error:
            raise ValueError(f"Could not decode {path.name}: {error}") from error
        if not isinstance(scene, Scene):
            raise TypeError("The archive member scene.json must contain a Core Scene.")
        document = SceneDocument(scene, item_store=item_store, saved_views=views)
        _check_bindings(scene)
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
        """Atomically save the scene, its items, and its named camera views.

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
        scene = document.scene
        _check_bindings(scene)
        description = json_dumps(scene)
        bindings = json_dumps(list(document.item_store.values()))
        views = dumps({name: asdict(settings) for name, settings in document.saved_views.items()}, allow_nan=False) if document.saved_views else None
        with TemporaryDirectory(dir=path.parent) as directory:
            staged = Path(directory) / path.name
            with ZipFile(staged, "w", compression=ZIP_DEFLATED) as archive:
                archive.writestr("scene.json", description)
                archive.writestr("items.json", bindings)
                if views is not None:
                    archive.writestr("views.json", views)
            staged.replace(path)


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
