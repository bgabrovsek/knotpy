"""Reidemeister move 5 (R5): twist or untwist two adjacent arcs at a vertex."""

from __future__ import annotations

__all__ = [
    "find_reidemeister_5_twists",
    "find_reidemeister_5_untwists",
    "choose_reidemeister_5_twist",
    "choose_reidemeister_5_untwist",
    "reidemeister_5_twist",
    "reidemeister_5_untwist",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable, Iterator
from fractions import Fraction

from knotpy._settings import settings
from knotpy.algorithms.subdivide import subdivide_endpoint_by_crossing
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister._utils import _choose, _insert_crossing, _prepare, _remove_crossing, _trace


def find_reidemeister_5_twists(k: Diagram) -> Iterator[tuple[Endpoint, Endpoint]]:
    """Iterate over all ordered pairs (under, over) of adjacent endpoints of a vertex.

    If ``settings.r5_only_trivalent`` is True, only vertices of degree 3 are used.
    """
    if "R5" not in settings.allowed_moves:
        return
    for v in k.vertices:
        degree = k.degree(v)
        if settings.r5_only_trivalent and degree != 3:
            continue
        for position in range(degree if degree > 2 else degree - 1):
            ep1, ep2 = k.endpoint_from_pair((v, position)), k.endpoint_from_pair((v, (position + 1) % degree))
            yield ep1, ep2
            yield ep2, ep1


def find_reidemeister_5_untwists(k: Diagram) -> Iterator[tuple[Endpoint, Endpoint]]:
    """Iterate over all pairs (vertex endpoint, crossing endpoint) that form a face of length 2.

    If ``settings.r5_only_trivalent`` is True, only vertices of degree 3 are used.
    """
    if "R5" not in settings.allowed_moves:
        return
    for face in k.faces:
        if len(face) != 2:
            continue
        v_ep, c_ep = face
        if isinstance(k.nodes[v_ep.node], Crossing):
            v_ep, c_ep = c_ep, v_ep
        if not isinstance(k.nodes[v_ep.node], Vertex) or not isinstance(k.nodes[c_ep.node], Crossing):
            continue
        if not settings.r5_only_trivalent or k.degree(v_ep.node) == 3:
            yield v_ep, c_ep


def choose_reidemeister_5_twist(k: Diagram, random: bool = False) -> tuple[Endpoint, Endpoint] | None:
    """Return the first (or a random) pair (under, over) of adjacent endpoints of a vertex, or None if there is none."""
    return _choose(find_reidemeister_5_twists(k), random)


def choose_reidemeister_5_untwist(k: Diagram, random: bool = False) -> tuple[Endpoint, Endpoint] | None:
    """Return the first (or a random) R5 untwist, see :func:`find_reidemeister_5_untwists`, or None if there is none."""
    return _choose(find_reidemeister_5_untwists(k), random)


def _switch_endpoints(k: Diagram, v: Hashable, position1: int, position2: int) -> None:
    """Switch two endpoints of a vertex."""
    permutation = list(range(k.degree(v)))
    permutation[position1], permutation[position2] = position2, position1
    k.permute_node(v, permutation)


def reidemeister_5_twist(k: Diagram, endpoints: tuple[Endpoint, Endpoint], inplace: bool = False) -> Diagram:
    """Twist two adjacent arcs at a vertex. This adds a crossing.

    If the diagram is framed, the framing changes by ±1/2.

    Args:
        k: Diagram.
        endpoints: Pair (under, over) of adjacent endpoints of a vertex. They can be the ends of a loop, in this case
            the loop gets a kink.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    k = _prepare(k, "R5", inplace)
    (v, under), (_, over) = endpoints
    is_ccw = (under + 1) % k.degree(v) == over  # is the over-endpoint next to the under-endpoint in CCW order?

    _switch_endpoints(k, v, under, over)
    crossing = subdivide_endpoint_by_crossing(k, (v, over), 0)
    _insert_crossing(k, (v, under), crossing, 1 if is_ccw else 3)

    if k.is_framed():
        k.framing += Fraction(-1 if is_ccw else 1, 2)
    _trace(k, "R5+")
    return k


def reidemeister_5_untwist(k: Diagram, face: tuple[Endpoint, Endpoint], inplace: bool = False) -> Diagram:
    """Untwist two adjacent arcs at a vertex. This removes a crossing.

    If the diagram is framed, the framing changes by ±1/2.

    Args:
        k: Diagram.
        face: Pair (vertex endpoint, crossing endpoint) that forms a face of length 2.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    k = _prepare(k, "R5", inplace)
    (v, position1), (crossing, crossing_position) = face
    _, position2 = k.nodes[crossing][crossing_position]

    _remove_crossing(k, crossing)
    _switch_endpoints(k, v, position1, position2)

    if k.is_framed():
        k.framing += Fraction(-1 if crossing_position % 2 else 1, 2)
    _trace(k, "R5-")
    return k
