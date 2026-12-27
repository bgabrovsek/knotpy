"""Tangles, i.e. diagrams with four leaves that are numbered 0, 1, 2, 3 by the attribute ``"tangle_endpoint"``."""

from __future__ import annotations

__all__ = ["tangle_decompositions", "is_integer_tangle", "compose_tangles", "rotate"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from knotpy.algorithms.cut_set import arc_cut_sets, cut_decomposition
from knotpy.algorithms.disjoint_union import add_unknot, disjoint_union, number_of_disjoint_components
from knotpy.classes.planardiagram import Diagram

_TANGLE_ENDPOINT = "tangle_endpoint"


def tangle_decompositions(k: Diagram, minimal_component_nodes: int = 2) -> list[list[Diagram]]:
    """Return all decompositions of a diagram into two tangles, i.e. cut the diagram at four arcs in all possible ways.

    Args:
        k: Connected diagram.
        minimal_component_nodes: Minimal number of nodes in each tangle (without leaves).

    Raises:
        ValueError: If the diagram is not connected or if it is already a tangle.
    """
    if any(_TANGLE_ENDPOINT in inst.attr for inst in k.nodes.values()):
        raise ValueError("The diagram already has tangle endpoints")
    if number_of_disjoint_components(k) != 1:
        raise ValueError("Cannot compute tangle decomposition of a diagram with more than one disjoint component")

    cut_sets = arc_cut_sets(
        k, order=4, minimum_partition_nodes=minimal_component_nodes, return_ccw_ordered_endpoints=True
    )
    return [cut_decomposition(k, endpoints[0], vertex_marker=_TANGLE_ENDPOINT) for _, endpoints in cut_sets]


def compose_tangles(tangle1: Diagram, tangle2: Diagram) -> Diagram:
    """Compose two tangles by joining the leaves with the same numbers.

    Raises:
        ValueError: If the leaves are not numbered 0, 1, 2, 3 or if the orientations do not match.
    """
    k = disjoint_union(tangle1, tangle2)

    for i in range(4):
        leaves = [node for node, inst in k.nodes.items() if inst.attr.get(_TANGLE_ENDPOINT) == i]
        if len(leaves) != 2:
            raise ValueError("Cannot compose tangles: endpoint labels are missing or incorrect")

        ep1, ep2 = (k.nodes[leaf][0] for leaf in leaves)
        if ep1.node == leaves[1]:
            # the leaves are already connected by an arc, which now becomes a closed component
            add_unknot(k, attr=ep1.attr)
        elif k.is_oriented() and type(ep1) is type(ep2):
            raise ValueError("Cannot compose tangles: the orientations do not match")
        else:
            k.set_arc((ep1, ep2))
        k.remove_nodes_from(leaves, remove_incident_endpoints=False)

    return k


def rotate(tangle: Diagram, angle: int, inplace: bool = True) -> Diagram:
    """Rotate a tangle by a multiple of 90°, i.e. add ``angle / 90`` to the numbers of the leaves (modulo 4).

    Args:
        tangle: Tangle.
        angle: Angle in degrees.
        inplace: If True, change ``tangle``, otherwise return a copy.

    Raises:
        ValueError: If the angle is not a multiple of 90.
    """
    if angle % 90 != 0:
        raise ValueError("Angle must be a multiple of 90 degrees")
    if not inplace:
        tangle = tangle.copy()

    for inst in tangle.nodes.values():
        if _TANGLE_ENDPOINT in inst.attr:
            inst.attr[_TANGLE_ENDPOINT] = (inst.attr[_TANGLE_ENDPOINT] + angle // 90) % 4
    return tangle


def is_integer_tangle(tangle: Diagram) -> bool:
    """Return True if the tangle is a horizontal or vertical row of n crossings.

    This is the case if the tangle consists of n crossings and four leaves, and has n - 1 bigons.
    """
    number_of_crossings = tangle.number_of_crossings
    if number_of_crossings != len(tangle) - 4 or any(tangle.degree(v) != 1 for v in tangle.vertices):
        return False
    bigons = sum(len(face) == 2 and all(ep.node in tangle.crossings for ep in face) for face in tangle.faces)
    return bigons == max(number_of_crossings - 1, 0)
