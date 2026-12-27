"""Detour moves, i.e. crossing-increasing moves (R2 pokes and R4 slides) that can lead to a simplification."""

from __future__ import annotations

__all__ = ["detour_find_reidemeister_2_pokes_n_gon", "find_detour_moves", "detour_move"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable, Iterator

from knotpy._settings import settings
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister.reidemeister_2 import reidemeister_2_poke
from knotpy.reidemeister.reidemeister_4 import find_reidemeister_4_slide, reidemeister_4_slide


def detour_find_reidemeister_2_pokes_n_gon(k: Diagram) -> Iterator[tuple[Endpoint, Endpoint]]:
    """Iterate over the R2 pokes (under, over) that create a non-alternating triangle, so that an R3 move can follow.

    The pokes are made between endpoints a and c, where a, b, c are consecutive endpoints of a face. Only faces that
    consist of crossings are used. Triangles are used only if they are alternating.
    """
    if "R2" not in settings.allowed_moves:
        return
    for face in k.faces:
        if len(face) < 3 or not all(isinstance(k.nodes[ep.node], Crossing) for ep in face):
            continue
        if len(face) == 3 and len({ep.position % 2 for ep in face}) > 1:
            continue
        pokes = {}  # in a face of length 4, a pair can appear twice
        for i, a in enumerate(face):
            b, c = face[(i + 1) % len(face)], face[(i + 2) % len(face)]
            if a.position % 2 == 0 or b.position % 2 == 0:
                pokes[a, c] = None
            if a.position % 2 == 1 or b.position % 2 == 1:
                pokes[c, a] = None
        yield from pokes


def find_detour_moves(k: Diagram) -> Iterator[tuple[Endpoint, Endpoint] | tuple[Hashable, list[int]]]:
    """Iterate over all detour moves, i.e. pokes (under, over) and R4 slides (vertex, positions) that add crossings."""
    yield from detour_find_reidemeister_2_pokes_n_gon(k)
    yield from find_reidemeister_4_slide(k, change="increase")


def detour_move(
    k: Diagram, location: tuple[Endpoint, Endpoint] | tuple[Hashable, list[int]], inplace: bool = False
) -> Diagram:
    """Make a detour move.

    Args:
        k: Diagram.
        location: Move given by :func:`find_detour_moves`.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    if isinstance(location[1], Endpoint):
        return reidemeister_2_poke(k, location, inplace=inplace)
    return reidemeister_4_slide(k, location, inplace=inplace)
