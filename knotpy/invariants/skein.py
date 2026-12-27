"""Skein operations on crossings.

Smoothings of type A and B are also called L₀ and L_∞ smoothings.

Reference:
    L. H. Kauffman, State models and the Jones polynomial, Topology 26 (1987), no. 3, 395-407.
"""

from __future__ import annotations

__all__ = ["smoothen_crossing", "crossing_to_vertex"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable
from typing import Any

from knotpy.algorithms.disjoint_union import add_unknot
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram

# positions that are joined by a smoothing: position i is joined with the i-th element
_JOINS = {"A": (1, 0, 3, 2), "B": (3, 2, 1, 0)}


def crossing_to_vertex(k: Diagram, crossing: Hashable, inplace: bool = False) -> Diagram:
    """Replace a crossing by a vertex of degree 4. If not ``inplace``, return a copy."""
    if not inplace:
        k = k.copy()

    node = k.nodes[crossing]
    k.remove_node(crossing, remove_incident_endpoints=False)
    k.add_vertex(crossing, **node.attr)
    for position, ep in enumerate(node):
        k.set_endpoint((crossing, position), ep)
    return k


def smoothen_crossing(
    k: Diagram, crossing_for_smoothing: Hashable, method: str, inplace: bool = False, **attr: Any
) -> Diagram:
    """Smoothen a crossing.

    Type "A" joins the arcs at positions (0, 1) and (2, 3), and type "B" joins the arcs at positions (1, 2) and (3, 0).
    A closed component without nodes becomes an unknot (a bivalent vertex with a loop).

    Args:
        k: Diagram.
        crossing_for_smoothing: Crossing.
        method: "A" or "B" for unoriented diagrams, "O" (the smoothing that respects the orientation) for oriented ones.
        inplace: If True, change ``k``, otherwise return a copy.
        **attr: Attributes of the new arcs, added to the attributes of the joined arcs.

    Raises:
        TypeError: If the node is not a crossing.
        ValueError: If the method is unknown or does not match the type of the diagram.

    Example:
        >>> import knotpy as kp
        >>> smoothen_crossing(kp.link("L2a_1"), "a", method="A")
        Diagram named L2a_1 b → X(b1 b0 b3 b2)
    """
    method = method.upper()
    if method not in (("O",) if k.is_oriented() else ("A", "B")):
        raise ValueError(
            f"Unknown type of smoothing {method!r}, it should be 'O' for oriented, and 'A' or 'B' for unoriented ones."
        )
    if not isinstance(k.nodes[crossing_for_smoothing], Crossing):
        raise TypeError(f"Cannot smoothen a node of type {type(k.nodes[crossing_for_smoothing]).__name__}.")

    if not inplace:
        k = k.copy()

    c = crossing_for_smoothing
    node = k.nodes[c]
    if method == "O":
        method = "B" if type(node[0]) is type(node[1]) else "A"
    join = _JOINS[method]

    # attributes of the endpoints of the crossing
    crossing_attr = [k.nodes[ep.node][ep.position].attr for ep in node]
    k.remove_node(c, remove_incident_endpoints=False)

    # follow each strand that enters the crossing, until it leaves the crossing
    closed_positions = {0, 1, 2, 3}
    for start in range(4):
        if node[start].node == c:
            continue
        joined_attr = {}
        position = start
        while True:
            joined_attr.update(crossing_attr[position])
            closed_positions.discard(position)
            position = join[position]
            closed_positions.discard(position)
            if node[position].node != c:
                break
            position = node[position].position
        k.set_endpoint(node[start], node[position], **(joined_attr | node[position].attr | attr))

    # the remaining strands are closed
    while closed_positions:
        joined_attr = {}
        position = min(closed_positions)
        while position in closed_positions:
            joined_attr.update(crossing_attr[position])
            closed_positions -= {position, join[position]}
            position = node[join[position]].position
        add_unknot(k, attr=joined_attr | attr)

    return k
