"""Support arcs, i.e. invisible nodes and arcs that make a diagram suitable for circle packing.

The circle packing needs a diagram without bridges, loops, kinks, and cut-vertices. We add arcs around them, the
topology of the original diagram does not change. The added nodes and endpoints have the attribute ``_support=True`` and
are not drawn.
"""

from __future__ import annotations

__all__ = ["non_leaf_bridges"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import Counter
from collections.abc import Hashable

from knotpy.algorithms.insert import insert_arc
from knotpy.algorithms.subdivide import subdivide_endpoint
from knotpy.algorithms.topology import adjacent_leafs, bridges, kinks
from knotpy.classes.endpoint import Arc
from knotpy.classes.planardiagram import Diagram


def _is_leaf_arc(k: Diagram, arc: Arc) -> bool:
    """Return True if one of the endpoints is at a leaf."""
    return any(k.degree(ep.node) == 1 for ep in arc)


def non_leaf_bridges(k: Diagram) -> list[Arc]:
    """Return the bridges that are not incident to a leaf."""
    return [arc for arc in bridges(k) if not _is_leaf_arc(k, arc)]


def _visible(obj) -> bool:
    """Return False if the node or the endpoint is a part of the support."""
    return not getattr(obj, "attr", {}).get("_support", False)


def _subdivide_by_support(k: Diagram, endpoint: tuple[Hashable, int]) -> Hashable:
    """Subdivide the arc at the endpoint by an invisible vertex and return the vertex."""
    node = subdivide_endpoint(k, endpoint)
    k.nodes[node].attr["_support"] = True
    return node


def _long_bridges(k: Diagram) -> list[Arc]:
    """Return the non-leaf bridges, where bridges that meet at a bivalent vertex are joined to one long bridge.

    A bridge is given by its two outer endpoints. A long bridge can end with a leaf.
    """
    result = []
    remaining = bridges(k)
    while remaining:
        arc = remaining.pop()
        path = [arc]
        ends = []
        for ep in arc:
            while k.degree(ep.node) == 2:
                ep = k.endpoints[ep.node, 1 - ep.position]
                path.append(k.arcs[ep])
                ep = k.twin(ep)
            ends.append(ep)
        remaining.difference_update(path)
        if not all(_is_leaf_arc(k, bridge) for bridge in path):
            result.append(frozenset(ends))
    return result


def _add_support_arcs_for_bridges(k: Diagram) -> None:
    """Insert two invisible arcs parallel to each bridge, one on each side.

    The arcs connect the arcs adjacent to the bridge at its ends. If an end is a leaf, they are connected to the leaf.
    """
    while all_bridges := _long_bridges(k):
        (node_a, pos_a), (node_b, pos_b) = min(all_bridges, key=lambda arc: sorted(map(str, arc)))
        deg_a, deg_b = k.degree(node_a), k.degree(node_b)

        # both ends are leaves
        if deg_a == 1 and deg_b == 1:
            insert_arc(k, ((node_a, 1), (node_b, 1)), _support=True)
            insert_arc(k, ((node_a, 1), (node_b, 2)), _support=True)
            continue

        # subdivide the arcs next to the bridge, "right" is the CCW side of the endpoint a and the CW side of b
        if deg_a == 1:
            a_right = a_left = node_a
        else:
            a_right = _subdivide_by_support(k, (node_a, (pos_a + 1) % deg_a))
            a_left = _subdivide_by_support(k, (node_a, (pos_a - 1) % deg_a))
        if deg_b == 1:
            b_right = b_left = node_b
        else:
            b_right = _subdivide_by_support(k, (node_b, (pos_b - 1) % deg_b))
            b_left = _subdivide_by_support(k, (node_b, (pos_b + 1) % deg_b))

        arcs = [((a_left, 2), (b_left, 1)), ((a_right, 1), (b_right, 2))]
        for arc in reversed(arcs) if deg_a == 1 else arcs:  # start with the position 1 at a leaf
            insert_arc(k, arc, _support=True)


def _add_support_arcs_for_neighbour_leafs(k: Diagram) -> None:
    """Connect two leaves by an invisible arc if they are adjacent to consecutive endpoints of a node."""
    for node in k.nodes:
        degree = k.degree(node)
        for pos in range(degree if degree > 1 else 0):
            leaf_a, leaf_b = k.nodes[node][pos].node, k.nodes[node][(pos + 1) % degree].node
            if leaf_a != leaf_b and k.degree(leaf_a) == 1 and k.degree(leaf_b) == 1:
                insert_arc(k, ((leaf_a, 1), (leaf_b, 1)), _support=True)


def _nodes_to_surround(k: Diagram) -> list[Hashable]:
    """Return the nodes with loops or kinks and the cut-vertices, except if the only separated part is a leaf.

    A node appears more than once in a face for each separated part. A single leaf gives one such repetition.
    """
    repetitions = Counter()
    for face in k.faces:
        for node, count in Counter(ep.node for ep in face).items():
            repetitions[node] += count - 1
    return [
        node for node, count in repetitions.items()
        if count > 1 or count == 1 and (
            len(adjacent_leafs(k, node)) != 1 or any(ep.node == node for ep in k.nodes[node])
        )
    ]


def _add_support_arcs_for_cut_vertices(k: Diagram) -> None:
    """Surround the cut-vertices by an invisible cycle, which subdivides all arcs incident to the vertex.

    Vertices that are cut-vertices only because of one leaf are skipped, such leaves are drawn separately.
    """
    while nodes := _nodes_to_surround(k):
        node = min(nodes, key=str)
        cycle = [_subdivide_by_support(k, (node, pos)) for pos in range(k.degree(node))]
        for v, w in zip(cycle, cycle[1:] + cycle[:1]):
            insert_arc(k, ((v, k.degree(v)), (w, 1)), _support=True)


def _add_support_arcs(k: Diagram) -> Diagram:
    """Return a copy of the diagram with support arcs around bridges, neighbour leaves, and cut-vertices.

    Raises:
        ValueError: If the diagram still has non-leaf bridges or kinks.
    """
    k = k.copy()

    _add_support_arcs_for_bridges(k)
    _add_support_arcs_for_neighbour_leafs(k)
    if remaining := non_leaf_bridges(k):
        raise ValueError(f"Diagram has bridges after adding support arcs ({remaining})")

    _add_support_arcs_for_cut_vertices(k)
    if remaining := kinks(k):
        raise ValueError(f"Diagram has kinks after adding support arcs ({remaining})")

    return k
