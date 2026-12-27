"""Join two diagrams by a bridge or by a crossing."""

from __future__ import annotations

__all__ = ["bridge_join", "crossing_join"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Collection

from knotpy.algorithms.disjoint_union import disjoint_union
from knotpy.algorithms.naming import unique_new_node_name
from knotpy.algorithms.subdivide import _ordered_arc, subdivide_arc
from knotpy.classes.endpoint import Arc, Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.planardiagram import Diagram


def _disjoint_union_with_arcs(
    a: Diagram, b: Diagram, arcs: Collection[Arc] | None
) -> tuple[Diagram, tuple[Endpoint, Endpoint], tuple[Endpoint, Endpoint]]:
    """Return the disjoint union of two diagrams and the endpoints of the given arcs (one from each diagram).

    If the arcs are not given, take the arcs at the first endpoints of the diagrams.
    """
    if type(a) is not type(b):
        raise TypeError("The two diagrams must be of the same type.")

    if arcs is None:
        arcs = [k.arcs[next(iter(k.endpoints))] for k in (a, b)]

    union, relabel_dicts = disjoint_union(a, b, return_relabel_dicts=True)
    arc_a, arc_b = (
        tuple(union.endpoints[relabel[ep.node], ep.position] for ep in _ordered_arc(k, arc))
        for k, arc, relabel in zip((a, b), arcs, relabel_dicts)
    )
    return union, arc_a, arc_b


def bridge_join(a: Diagram, b: Diagram, arcs: Collection[Arc] | None = None) -> Diagram:
    """Join two diagrams by a bridge, i.e. an arc that connects two new vertices of degree 3.

    Args:
        a: First diagram. In the oriented case, the bridge is directed from ``a`` to ``b``.
        b: Second diagram, of the same type.
        arcs: Arc of ``a`` and arc of ``b`` where the bridge is attached. If None, the first arcs are used.

    Raises:
        TypeError: If the diagrams are not of the same type.
    """
    k, arc_a, arc_b = _disjoint_union_with_arcs(a, b, arcs)
    vertex_a = subdivide_arc(k, arc_a)
    vertex_b = subdivide_arc(k, arc_b)
    if k.is_oriented():
        k.set_arc((OutgoingEndpoint(vertex_a, 2), IngoingEndpoint(vertex_b, 2)))
    else:
        k.set_arc(((vertex_a, 2), (vertex_b, 2)))
    return k


def crossing_join(a: Diagram, b: Diagram, arcs: Collection[Arc] | None = None) -> Diagram:
    """Join two diagrams by a crossing, i.e. a connected sum with a half twist.

    Args:
        a: First diagram.
        b: Second diagram, of the same type.
        arcs: Arc of ``a`` and arc of ``b`` that are cut and joined at the crossing. If None, the first arcs
            are used.

    Raises:
        TypeError: If the diagrams are not of the same type.
    """
    k, (a1, a2), (b1, b2) = _disjoint_union_with_arcs(a, b, arcs)
    if k.is_oriented() and type(a1) is type(b1):
        b1, b2 = b2, b1

    crossing = unique_new_node_name(k)
    k.add_crossing(crossing)
    for position, (ep, twin) in enumerate(((a1, a2), (a2, a1), (b1, b2), (b2, b1))):
        k.set_arc((ep, type(twin)(crossing, position, **twin.attr)))
    return k
