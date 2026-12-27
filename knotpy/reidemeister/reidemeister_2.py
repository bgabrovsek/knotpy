"""Reidemeister move 2 (R2): poke a strand under another strand (add two crossings) or unpoke it."""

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
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister._utils import _choose, _insert_crossing, _prepare, _remove_crossing, _trace


def find_reidemeister_2_unpoke(k: Diagram) -> Iterator[Sequence[Endpoint]]:
    """Iterate over the faces of length 2 between two crossings, where one strand is over the other one."""
    if "R2" not in settings.allowed_moves:
        return
    for face in k.faces:
        if (
            len(face) == 2
            and face[0].position % 2 != face[1].position % 2
            and all(isinstance(k.nodes[ep.node], Crossing) for ep in face)
        ):
            yield face


def find_reidemeister_2_poke(k: Diagram) -> Iterator[tuple[Endpoint, Endpoint]]:
    """Iterate over all ordered pairs of endpoints (under, over) that lie in the same face."""
    if "R2" not in settings.allowed_moves:
        return
    for face in k.faces:
        for ep1, ep2 in combinations(face, 2):
            yield ep1, ep2
            yield ep2, ep1


def choose_reidemeister_2_unpoke(k: Diagram, random: bool = False) -> Sequence[Endpoint] | None:
    """Return the first (or a random) face that can be removed by an R2 move, or None if it does not exist."""
    return _choose(find_reidemeister_2_unpoke(k), random)


def choose_reidemeister_2_poke(k: Diagram, random: bool = False) -> tuple[Endpoint, Endpoint] | None:
    """Return the first (or a random) pair of endpoints (under, over) in the same face, or None if it does not exist."""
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


def reidemeister_2_poke(k: Diagram, under_over_endpoints: tuple[Endpoint, Endpoint], inplace: bool = False) -> Diagram:
    """Poke the arc at the first endpoint under the arc at the second endpoint.

    Args:
        k: Diagram.
        under_over_endpoints: Endpoints (under, over) that lie in the same face. They can belong to the same arc.
        inplace: If True, change ``k``, otherwise return a copy.

    Example:
        >>> import knotpy as kp
        >>> k = kp.disjoint_union(kp.knot("0_1"), kp.knot("0_1"))
        >>> kp.reidemeister_2_poke(k, (("a", 0), ("b", 0)))
        Diagram a → V(d2 c0), b → V(c3 d3), c → X(a1 d1 d0 b0), d → X(c2 c1 a0 b1)
    """
    k = _prepare(k, "R2", inplace)
    under, over = (tuple(ep) for ep in under_over_endpoints)

    crossing1 = unique_new_node_name(k)
    k.add_crossing(crossing1)
    crossing2 = unique_new_node_name(k)
    k.add_crossing(crossing2)

    _insert_crossing(k, under, crossing2, 2)
    _insert_crossing(k, (crossing2, 0), crossing1, 2)
    _insert_crossing(k, over, crossing1, 3)
    _insert_crossing(k, (crossing1, 1), crossing2, 1)

    _trace(k, "R2+")
    return k
