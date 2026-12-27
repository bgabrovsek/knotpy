"""Contraction of arcs."""

from __future__ import annotations

__all__ = ["contract_arc"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable

from knotpy.algorithms.rewire import pull_and_plug_endpoint
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Vertex
from knotpy.classes.planardiagram import PlanarDiagram


def contract_arc(
    k: PlanarDiagram,
    arc_for_contracting: tuple[Endpoint | tuple[Hashable, int], Endpoint | tuple[Hashable, int]],
    inplace: bool = True,
) -> PlanarDiagram:
    """Contract an arc between two vertices, i.e. remove the arc and merge its vertices.

    The endpoints of the removed vertex are moved to the kept vertex, to the position of the contracted arc. The
    CCW order is preserved. The name of the diagram is removed.

    Args:
        k: Diagram.
        arc_for_contracting: Pair of endpoints. The vertex of the first one is kept, the vertex of the second one
            is removed. If the order is not given (a frozenset), any of the two vertices is kept.
        inplace: If True, change ``k``, otherwise return a copy.

    Raises:
        TypeError: If the arc does not connect two vertices.
        ValueError: If the arc is a loop.

    Example:
        >>> k = PlanarDiagram()
        >>> k.set_arcs_from("x0a0,x1b0,x2y0,y1c0,y2d0")
        >>> contract_arc(k, (("x", 2), ("y", 0)))
        Diagram a → V(x0), b → V(x1), c → V(x2), d → V(x3), x → V(a0 b0 c0 d0)
    """
    if not inplace:
        k = k.copy()

    k.attr.pop("name", None)

    kept, removed = arc_for_contracting
    kept_node, kept_position = kept
    removed_node, removed_position = removed

    if not isinstance(k.nodes[kept_node], Vertex) or not isinstance(k.nodes[removed_node], Vertex):
        raise TypeError(
            f"Cannot contract arc: endpoints must lie on vertices "
            f"(got {type(k.nodes[kept_node]).__name__}, {type(k.nodes[removed_node]).__name__})."
        )
    if kept_node == removed_node:
        raise ValueError("Cannot contract a loop (both endpoints on the same vertex).")

    k.remove_arc((k.endpoint_from_pair(kept), k.endpoint_from_pair(removed)))

    # move the endpoints in CW order, starting with the one before the contracted arc
    position = removed_position
    while degree := k.degree(removed_node):
        position = (position if position > 0 else degree) - 1
        pull_and_plug_endpoint(k, (removed_node, position), (kept_node, kept_position))

    k.remove_node(removed_node, remove_incident_endpoints=False)
    return k
