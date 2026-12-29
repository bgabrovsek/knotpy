"""Reidemeister move 2 (R2): poke a strand under another strand (add two crossings) or unpoke it.

The two crossings can also be both virtual, in this case neither of the strands is over the other one.
"""

from __future__ import annotations

__all__ = [
    "find_reidemeister_2_unpoke",
    "find_reidemeister_2_poke",
    "choose_reidemeister_2_unpoke",
    "choose_reidemeister_2_poke",
    "reidemeister_2_unpoke",
    "reidemeister_2_poke",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterator, Sequence
from itertools import combinations

from knotpy._settings import settings
from knotpy.algorithms.naming import unique_new_node_name
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister._utils import _choose, _insert_crossing, _is_virtual, _prepare, _remove_crossing, _trace

Poke = tuple[Endpoint, Endpoint] | tuple[Endpoint, Endpoint, type[VirtualCrossing]]


def _can_unpoke(k: Diagram, face: Sequence[Endpoint]) -> bool:
    """Return True if the crossings of a face of length 2 can be removed."""
    ep1, ep2 = face
    if _is_virtual(k, ep1.node) and _is_virtual(k, ep2.node):
        return ep1.node != ep2.node
    return ep1.position % 2 != ep2.position % 2 and all(isinstance(k.nodes[ep.node], Crossing) for ep in face)


def find_reidemeister_2_unpoke(k: Diagram) -> Iterator[Sequence[Endpoint]]:
    """Iterate over the faces of length 2 that can be removed.

    The face lies between two crossings, where one strand is over the other one, or between two virtual crossings.
    """
    if "R2" in settings.allowed_moves:
        yield from (face for face in k.faces if len(face) == 2 and _can_unpoke(k, face))


def find_reidemeister_2_poke(k: Diagram) -> Iterator[Poke]:
    """Iterate over all ordered pairs of endpoints (under, over) that lie in the same face.

    If the diagram has virtual crossings, the triples (endpoint, endpoint, ``VirtualCrossing``) for virtual pokes are
    also given.
    """
    if "R2" not in settings.allowed_moves:
        return
    has_virtual_crossings = bool(k.virtual_crossings)
    for face in k.faces:
        for ep1, ep2 in combinations(face, 2):
            yield ep1, ep2
            yield ep2, ep1
            if has_virtual_crossings:
                yield ep1, ep2, VirtualCrossing


def choose_reidemeister_2_unpoke(k: Diagram, random: bool = False) -> Sequence[Endpoint] | None:
    """Return the first (or a random) face that can be removed by an R2 move, or None if it does not exist."""
    return _choose(find_reidemeister_2_unpoke(k), random)


def choose_reidemeister_2_poke(k: Diagram, random: bool = False) -> Poke | None:
    """Return the first (or a random) poke, see :func:`find_reidemeister_2_poke`, or None if it does not exist."""
    return _choose(find_reidemeister_2_poke(k), random)


def reidemeister_2_unpoke(k: Diagram, face: Sequence[Endpoint], inplace: bool = False) -> Diagram:
    """Remove both crossings of a face of length 2. A strand without other nodes becomes a disjoint unknot.

    Args:
        k: Diagram.
        face: Endpoints of the face, see :func:`find_reidemeister_2_unpoke`.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    k = _prepare(k, "R2", inplace)
    for crossing, _ in face:
        _remove_crossing(k, crossing)
    _trace(k, "R2-")
    return k


def reidemeister_2_poke(k: Diagram, under_over_endpoints: Poke, inplace: bool = False) -> Diagram:
    """Poke the arc at the first endpoint under the arc at the second endpoint.

    Args:
        k: Diagram.
        under_over_endpoints: Endpoints (under, over) that lie in the same face. They can belong to the same arc.
            For a poke with virtual crossings, the triple (endpoint, endpoint, ``VirtualCrossing``).
        inplace: If True, change ``k``, otherwise return a copy.

    Example:
        >>> import knotpy as kp
        >>> k = kp.disjoint_union(kp.knot("0_1"), kp.knot("0_1"))
        >>> kp.reidemeister_2_poke(k, (("a", 0), ("b", 0)))
        Diagram a → V(d2 c0), b → V(c3 d3), c → X(a1 d1 d0 b0), d → X(c2 c1 a0 b1)
    """
    k = _prepare(k, "R2", inplace)
    under, over = (tuple(ep) for ep in under_over_endpoints[:2])
    add_crossing = k.add_virtual_crossing if VirtualCrossing in under_over_endpoints[2:] else k.add_crossing

    crossing1 = unique_new_node_name(k)
    add_crossing(crossing1)
    crossing2 = unique_new_node_name(k)
    add_crossing(crossing2)

    _insert_crossing(k, under, crossing2, 2)
    _insert_crossing(k, (crossing2, 0), crossing1, 2)
    _insert_crossing(k, over, crossing1, 3)
    _insert_crossing(k, (crossing1, 1), crossing2, 1)

    _trace(k, "R2+")
    return k
