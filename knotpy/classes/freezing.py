"""Freezing of diagrams, so that they can be safely used in sets and as keys of dictionaries."""

from __future__ import annotations

from knotpy.classes.planardiagram import OrientedPlanarDiagram, PlanarDiagram

__all__ = ["freeze", "unfreeze", "lock"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"


# methods that modify the diagram
_MUTATING_METHODS: tuple[str, ...] = (
    "clear",
    "add_node",
    "add_nodes_from",
    "add_crossing",
    "add_crossings_from",
    "add_virtual_crossing",
    "add_virtual_crossings_from",
    "add_vertex",
    "add_vertices_from",
    "permute_node",
    "convert_node",
    "convert_nodes",
    "remove_node",
    "remove_nodes_from",
    "relabel_nodes",
    "set_endpoint",
    "remove_endpoint",
    "remove_endpoints_from",
    "set_arc",
    "set_arcs_from",
    "remove_arc",
    "remove_arcs_from",
)


def _raise_frozen(*_, **__) -> None:
    """Replacement for the methods that modify the diagram."""
    raise RuntimeError("Frozen diagrams cannot be modified")


def freeze(k: PlanarDiagram | OrientedPlanarDiagram, inplace: bool = True) -> PlanarDiagram | OrientedPlanarDiagram:
    """Freeze a diagram, so that the methods that modify it (and setting the framing) raise a RuntimeError.

    The hash of a diagram depends on its structure, so diagrams should be frozen before they are put in a
    set or used as keys of a dictionary. The name and other attributes can still be changed. A copy of a frozen
    diagram is not frozen.

    Args:
        k: Diagram to freeze.
        inplace: If False, freeze and return a copy.

    Returns:
        PlanarDiagram: The frozen diagram.

    Example:
        >>> k = freeze(PlanarDiagram())
        >>> k.is_frozen()
        True
        >>> k.add_vertex("a")
        Traceback (most recent call last):
            ...
        RuntimeError: Frozen diagrams cannot be modified
    """
    k = k if inplace else k.copy()

    if not k.is_frozen():
        k.frozen = True
        for name in _MUTATING_METHODS:
            setattr(k, name, _raise_frozen)  # hides the method of the class

    return k


def lock(k: PlanarDiagram | OrientedPlanarDiagram, inplace: bool = True) -> PlanarDiagram | OrientedPlanarDiagram:
    """Freeze a diagram permanently, i.e. it cannot be unfrozen (but its copy is not frozen).

    Used for diagrams in the knot tables.

    Args:
        k: Diagram to lock.
        inplace: If False, lock and return a copy.

    Returns:
        PlanarDiagram: The locked diagram.
    """
    k = freeze(k, inplace=inplace)
    k.frozen = "locked"
    return k


def unfreeze(k: PlanarDiagram | OrientedPlanarDiagram, inplace: bool = True) -> PlanarDiagram | OrientedPlanarDiagram:
    """Unfreeze a diagram, so that it can be modified again.

    Args:
        k: Diagram to unfreeze.
        inplace: If False, return an unfrozen copy. This also works for locked diagrams.

    Returns:
        PlanarDiagram: The unfrozen diagram.

    Raises:
        ValueError: If ``inplace`` is True and the diagram is locked.
    """
    if not inplace:
        return k.copy()

    if k.is_locked():
        raise ValueError("Cannot unfreeze a locked diagram.")

    if k.is_frozen():
        del k.frozen
        for name in _MUTATING_METHODS:
            vars(k).pop(name, None)  # the method of the class is visible again

    return k
