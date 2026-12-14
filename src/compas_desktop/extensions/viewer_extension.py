"""Protocol for a Viewer extension."""

from typing import Protocol

from .extension_registry import ExtensionRegistry


class ViewerExtension(Protocol):
    """Contribute to a Viewer at construction time.

    Examples
    --------
    >>> from compas_desktop.extensions import Action
    >>> class SurveyExtension:
    ...     def register(self, registry: ExtensionRegistry) -> None:
    ...         registry.add_action(Action("survey.fit", "Fit Survey", lambda viewer: viewer.fit_scene()))
    >>> extension: ViewerExtension = SurveyExtension()
    >>> registry = ExtensionRegistry()
    >>> extension.register(registry)
    >>> registry.actions["survey.fit"].title
    'Fit Survey'

    """

    def register(self, registry: ExtensionRegistry) -> None:
        """Register this extension's contributions.

        Parameters
        ----------
        registry
            The registry for the current Viewer.

        Examples
        --------
        >>> from compas_desktop.standard import DefaultViewerUI
        >>> extension: ViewerExtension = DefaultViewerUI()
        >>> registry = ExtensionRegistry()
        >>> extension.register(registry)
        >>> "viewer.fit" in registry.actions
        True

        """
        ...
