"""Resolve scalar color channels from Core scene settings."""

from typing import TYPE_CHECKING

from compas.colors import Color

if TYPE_CHECKING:
    from compas.scene import SceneObject


def channel_color(target: "SceneObject", name: str) -> Color:
    """Read the authored channel override or its Core fallback.

    Parameters
    ----------
    target
        The scene occurrence supplying the color.
    name
        The scalar color channel.

    Returns
    -------
    Color
        The resolved channel color.

    Examples
    --------
    >>> from compas.scene import BoxObject
    >>> box = BoxObject(edge_color=Color.red())
    >>> channel_color(box, "edge_color") == Color.red()
    True

    """
    override = getattr(target, name, None)
    automatic_color = getattr(target, "automatic_color", None)
    inherited = automatic_color(name) if override is None and automatic_color is not None else None
    return override or inherited or target.color or Color.white()
