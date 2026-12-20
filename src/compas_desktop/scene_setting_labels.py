"""Human-readable labels for Core scene settings."""

_COMPOUND_LABELS = {
    "anchorcolor": "anchor color",
    "anchorsize": "anchor size",
    "axislength": "axis length",
    "axiswidth": "axis width",
    "basepointcolor": "base point color",
    "basepointsize": "base point size",
    "basesize": "base size",
    "boundarycolor": "boundary color",
    "boundarywidth": "boundary width",
    "cellcolor": "cell color",
    "cellkeys": "cell keys",
    "centercolor": "center color",
    "centersize": "center size",
    "edgecolor": "edge color",
    "edgekeys": "edge keys",
    "edgewidth": "edge width",
    "endparameter": "end parameter",
    "endpointcolor": "endpoint color",
    "endpointsize": "endpoint size",
    "facecolor": "face color",
    "facekeys": "face keys",
    "hide_coplanaredges": "hide coplanar edges",
    "isocurvecolor": "isocurve color",
    "isocurvewidth": "isocurve width",
    "linecolor": "line color",
    "linewidth": "line width",
    "nodecolor": "node color",
    "nodekeys": "node keys",
    "nodesize": "node size",
    "normalcolor": "normal color",
    "normalwidth": "normal width",
    "origincolor": "origin color",
    "originsize": "origin size",
    "pointsize": "point size",
    "startparameter": "start parameter",
    "uresolution": "u resolution",
    "use_vertexcolors": "use vertex colors",
    "vresolution": "v resolution",
    "vertexcolor": "vertex color",
    "vertexkeys": "vertex keys",
    "vertexsize": "vertex size",
}


def setting_words(name: str) -> str:
    """Return the words in a Core scene setting name.

    Parameters
    ----------
    name
        The Core scene-object attribute name.

    Returns
    -------
    str
        The name with spaces for use in controls and document history.

    Examples
    --------
    >>> setting_words("pointsize")
    'point size'
    >>> setting_words("show_vertices")
    'show vertices'

    """
    return _COMPOUND_LABELS.get(name, name.replace("_", " "))
