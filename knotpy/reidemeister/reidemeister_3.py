"""Reidemeister move 3 (R3): move a strand over or under a crossing."""

from __future__ import annotations

__all__ = ["find_reidemeister_3_triangle", "choose_reidemeister_3_triangle", "reidemeister_3"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterator, Sequence

from knotpy._settings import settings
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister._utils import _choose, _prepare, _trace


def find_reidemeister_3_triangle(k: Diagram) -> Iterator[Sequence[Endpoint]]:
    """Iterate over the non-alternating faces between three different crossings."""
    if "R3" not in settings.allowed_moves:
        return
    for face in k.faces:
        if (
            len(face) == 3
            and not face[0].position % 2 == face[1].position % 2 == face[2].position % 2
            and len({ep.node for ep in face}) == 3
            and all(isinstance(k.nodes[ep.node], Crossing) for ep in face)
        ):
            yield face


def choose_reidemeister_3_triangle(k: Diagram, random: bool = False) -> Sequence[Endpoint] | None:
    """Return the first (or a random) face where an R3 move can be made, or None if it does not exist."""
    return _choose(find_reidemeister_3_triangle(k), random)


def reidemeister_3(k: Diagram, face: Sequence[Endpoint], inplace: bool = False) -> Diagram:
    """Make an R3 move, i.e. switch the order of the two crossings on each of the three strands of a triangle.

    Args:
        k: Diagram.
        face: Endpoints of the triangle, see :func:`find_reidemeister_3_triangle`.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    k = _prepare(k, "R3", inplace)

    # At a corner of the triangle, the endpoints with offsets 0 and 3 lie on the triangle, the endpoints with offsets
    # 1 and 2 point outwards. After the move, it is the other way around.
    def endpoint(corner: Endpoint, offset: int) -> Endpoint:
        node, position = corner
        return k.endpoint_from_pair((node, (position + offset) % 4))

    a, b, c = face
    inner_arcs = []
    outer = {}  # maps an endpoint that points outwards to the endpoint that replaces it after the move
    for corner, next_corner in ((a, b), (b, c), (c, a)):
        ep, next_ep = endpoint(corner, 1), endpoint(next_corner, 2)
        inner_arcs.append((ep, next_ep))
        outer[ep] = endpoint(next_corner, 0)
        outer[next_ep] = endpoint(corner, 3)

    # the twin of an outer endpoint can also be an outer endpoint
    outer_arcs = [(new_ep, outer.get(k.twin(ep), k.twin(ep))) for ep, new_ep in outer.items()]
    for arc in inner_arcs + outer_arcs:
        k.set_arc(arc)

    _trace(k, "R3 ")
    return k
