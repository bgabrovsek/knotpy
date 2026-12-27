"""Connected sums of diagrams.

A connected sum is obtained by placing two diagrams side by side and joining them by two parallel arcs. The sum is
also known as the composition (Adams 1994) or the knot sum (Rolfsen 1976, p. 40).
"""

from __future__ import annotations

__all__ = ["is_connected_sum", "is_connected_sum_third_order", "connected_sum_decomposition", "connected_sum"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from collections.abc import Collection

from knotpy.algorithms.cut_set import find_arc_cut_set
from knotpy.algorithms.disjoint_union import disjoint_union_decomposition
from knotpy.algorithms.join import _disjoint_union_with_arcs
from knotpy.classes.endpoint import Arc
from knotpy.classes.planardiagram import Diagram


def is_connected_sum(k: Diagram) -> bool:
    """Return True if the diagram is a connected sum.

    The diagram is a connected sum if there are two arcs that cut it into two parts with at least two nodes each.
    """
    return find_arc_cut_set(k, order=2, minimum_partition_nodes=2) is not None


def is_connected_sum_third_order(k: Diagram) -> bool:
    """Return True if the diagram is a connected sum of order 3.

    This is the case if there are three arcs that cut it into two parts with at least two nodes each.
    """
    return find_arc_cut_set(k, order=3, minimum_partition_nodes=2) is not None


def _split_at_arcs(k: Diagram, arcs: Collection[Arc]) -> list[Diagram]:
    """Cut a diagram at two arcs and close each of the two parts by an arc."""
    (a1, b1), (a2, b2) = arcs

    # Two of the endpoints that lie in the same face belong to different parts.
    faces = [set(face) for face in k.faces]
    if any({a1, a2} <= face for face in faces) and any({b1, b2} <= face for face in faces):
        a2, b2 = b2, a2
    elif not (any({a1, b2} <= face for face in faces) and any({b1, a2} <= face for face in faces)):
        raise ValueError(f"Cannot determine how to cut a composite knot {k}")

    # now, a1 and a2 belong to one part, b1 and b2 to the other
    k = k.copy()
    k.set_arc((a1, a2))
    k.set_arc((b1, b2))
    return disjoint_union_decomposition(k)


def connected_sum_decomposition(k: Diagram) -> list[Diagram]:
    """Return the sorted list of the summands of a connected sum.

    The framing is placed on one of the summands, the others have framing 0.
    """
    summands = []
    stack = [k]
    while stack:
        summand = stack.pop()
        arcs = find_arc_cut_set(summand, order=2, minimum_partition_nodes=2)
        if arcs is None:
            summands.append(summand)
        else:
            stack.extend(_split_at_arcs(summand, arcs))
    return sorted(summands)


def connected_sum(a: Diagram, b: Diagram, arcs: Collection[Arc] | None = None) -> Diagram:
    """Return the connected sum of two diagrams. The framing is the sum of the framings.

    The connected sum of oriented knots is well defined. For unoriented knots, links, and graphs, the sum can
    depend on the choice of the arcs and on the way in which their endpoints are joined.

    Args:
        a: First diagram.
        b: Second diagram, of the same type.
        arcs: Arc of ``a`` and arc of ``b`` that are cut and joined. If an unoriented arc is given as a tuple of
            endpoints, the first endpoints of both arcs are joined, and the second endpoints of both arcs are
            joined. If None, the first arcs are used.

    Raises:
        TypeError: If the diagrams are not of the same type.

    Example:
        >>> import knotpy as kp
        >>> k = kp.connected_sum(kp.knot("3_1"), kp.knot("4_1"))
        >>> k.number_of_crossings, kp.is_connected_sum(k)
        (7, True)
    """
    k, (a1, a2), (b1, b2) = _disjoint_union_with_arcs(a, b, arcs)
    if k.is_oriented() and type(a1) is type(b1):
        b1, b2 = b2, b1
    k.set_arc((a1, b1))
    k.set_arc((a2, b2))
    return k
