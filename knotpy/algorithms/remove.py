"""Remove arcs, loops, unknots, and vertices of degree 0 and 2."""

from __future__ import annotations

__all__ = [
    "remove_empty_nodes",
    "remove_arc",
    "remove_loops",
    "remove_unknots",
    "remove_bivalent_vertex",
    "remove_bivalent_vertices",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable

from knotpy.algorithms.topology import _is_vertex_an_unknot, loops
from knotpy.classes.endpoint import Arc
from knotpy.classes.node import Vertex
from knotpy.classes.planardiagram import Diagram


def remove_empty_nodes(k: Diagram, inplace: bool = True) -> Diagram:
    """Remove all nodes of degree 0. If not ``inplace``, return a copy."""
    if not inplace:
        k = k.copy()
    for node in list(k.nodes):
        if k.degree(node) == 0:
            k.remove_node(node)
    return k


def remove_arc(k: Diagram, arc_for_removing: Arc, inplace: bool = True) -> Diagram:
    """Remove an arc and the name of the diagram. If not ``inplace``, return a copy."""
    if not inplace:
        k = k.copy()
    k.attr.pop("name", None)
    k.remove_arc(arc_for_removing)
    return k


def remove_loops(k: Diagram) -> int:
    """Remove all loops in place and return the number of removed loops. The name of the diagram is also removed."""
    k.attr.pop("name", None)
    count = 0
    while arcs := loops(k):
        k.remove_arc(arcs[0])  # the positions of other endpoints can change
        count += 1
    return count


def remove_unknots(k: Diagram, max_unknots: int | None = None) -> int:
    """Remove disjoint unknots (bivalent vertices with a loop) in place and return the number of removed unknots.

    Args:
        k: Diagram, changed in place.
        max_unknots: If given, remove at most this many unknots.
    """
    unknots = [v for v in k.vertices if _is_vertex_an_unknot(k, v)][:max_unknots]
    for v in unknots:
        k.remove_node(v, remove_incident_endpoints=True)
    return len(unknots)


def remove_bivalent_vertex(k: Diagram, node: Hashable, keep_if_unknot: bool = True) -> None:
    """Remove a bivalent vertex and join its two arcs into one.

    Args:
        k: Diagram, changed in place.
        node: Vertex of degree 2.
        keep_if_unknot: If True, a vertex with a loop (an unknot) is not removed.

    Raises:
        ValueError: If the node is not a bivalent vertex or if its arcs do not have compatible orientations.
    """
    if not isinstance(k.nodes[node], Vertex) or k.degree(node) != 2:
        raise ValueError(f"Node {node} is not a bivalent vertex.")

    if _is_vertex_an_unknot(k, node):
        if not keep_if_unknot:
            k.remove_node(node, remove_incident_endpoints=True)
        return

    ep1, ep2 = k.nodes[node]
    if k.is_oriented() and type(ep1) is type(ep2):
        raise ValueError(f"The arcs at the vertex {node} do not have compatible orientations.")

    k.set_arc((ep1, ep2))
    k.remove_node(node, remove_incident_endpoints=False)


def remove_bivalent_vertices(k: Diagram, match_attributes: bool = False) -> int:
    """Remove all bivalent vertices in place and return the number of removed vertices.

    Unknots and vertices where the orientations of both arcs are not compatible are not removed.

    Args:
        k: Diagram, changed in place.
        match_attributes: If True, remove only vertices whose arcs have equal attributes (e.g., color).
    """
    count = 0
    for node in [v for v in k.vertices if k.degree(v) == 2]:
        if _is_vertex_an_unknot(k, node):
            continue
        ep1, ep2 = k.nodes[node]
        if k.is_oriented() and type(ep1) is type(ep2):
            continue
        if match_attributes and not ep1.attr == ep2.attr == k.twin(ep1).attr == k.twin(ep2).attr:
            continue
        remove_bivalent_vertex(k, node)
        count += 1
    return count
