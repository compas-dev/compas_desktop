"""File storage boundary for working documents."""

from pathlib import Path
from typing import Protocol

from .scene_document import SceneDocument


class DocumentStore(Protocol):
    """Read and write documents independently of the desktop.

    Examples
    --------
    >>> from compas_desktop.persistence import SceneFileStore
    >>> store: DocumentStore = SceneFileStore()
    >>> store.suffix
    '.compasscene'

    """

    @property
    def suffix(self) -> str:
        """The file suffix, including the leading dot.

        Returns
        -------
        str
            The file suffix, including the leading dot.

        Examples
        --------
        >>> from compas_desktop.persistence import SceneFileStore
        >>> store: DocumentStore = SceneFileStore()
        >>> store.suffix
        '.compasscene'

        """
        ...

    def load(self, path: Path) -> SceneDocument:
        """Load one working document.

        Parameters
        ----------
        path
            The filesystem path used by the operation.

        Returns
        -------
        SceneDocument
            The scene document ready for editing.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop.persistence import SceneFileStore
        >>> from tempfile import TemporaryDirectory
        >>> document = SceneDocument(Scene(name="Survey", context="ViewerPrototype"))
        >>> store: DocumentStore = SceneFileStore()
        >>> with TemporaryDirectory() as directory:
        ...     path = Path(directory) / "survey.compasscene"
        ...     store.save(document, path)
        ...     reopened = store.load(path)
        >>> reopened.scene.name
        'Survey'

        """
        ...

    def save(self, document: SceneDocument, path: Path) -> None:
        """Write one working document.

        Parameters
        ----------
        document
            The working scene document.
        path
            The filesystem path used by the operation.

        Examples
        --------
        >>> from compas.scene import Scene
        >>> from compas_desktop.persistence import SceneFileStore
        >>> from tempfile import TemporaryDirectory
        >>> scene = Scene(context="ViewerPrototype")
        >>> document = SceneDocument(scene)
        >>> store: DocumentStore = SceneFileStore()
        >>> with TemporaryDirectory() as directory:
        ...     path = Path(directory) / "survey.compasscene"
        ...     store.save(document, path)
        ...     saved = path.is_file()
        >>> saved
        True

        """
        ...
