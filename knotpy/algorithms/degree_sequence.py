"""Degree sequences and neighbour sequences."""

from __future__ import annotations

__all__ = ["degree_sequence", "neighbour_sequence"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable

from knotpy.classes.planardiagram import Diagram


def degree_sequence(k: Diagram) -> tuple[int, ...]:
    """Return the sorted degrees of all nodes."""
    return tuple(sorted(k.degree(node) for node in k.nodes))


def neighbour_sequence(k: Diagram, node: Hashable) -> tuple[int, ...]:
    """Return the number of nodes at distances 0, 1, 2, ... from a node.

    Raises:
        KeyError: If the node does not exist.

    Example:
        >>> import knotpy as kp
        >>> kp.neighbour_sequence(kp.knot("4_1"), "a")
        (1, 3)
    """
    if node not in k.nodes:
        raise KeyError(f"Node {node!r} not found in the diagram.")

    sizes = []
    visited = level = {node}
    while level:
        sizes.append(len(level))
        level = {ep.node for v in level for ep in k.nodes[v]} - visited
        visited = visited | level
    return tuple(sizes)
