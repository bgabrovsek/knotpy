"""Isolate bonds of bonded knots."""

from __future__ import annotations

__all__ = ["isolate_bonds"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from typing import Any

from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister.reidemeister_4 import find_reidemeister_4_slide, reidemeister_4_slide


def isolate_bonds(k: Diagram, bond_color: Any, inplace: bool = False) -> Diagram:
    """Make R4 moves until no strand can be moved away from the ends of the bonds.

    Args:
        k: Diagram, where the bonds are the arcs with the attribute ``color=bond_color``.
        bond_color: Color of the bonds.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    if not inplace:
        k = k.copy()

    def find_move() -> tuple | None:
        for v, positions in find_reidemeister_4_slide(k):
            if any(k.endpoint_from_pair((v, position)).attr.get("color") == bond_color for position in positions):
                return v, positions
        return None

    while move := find_move():
        reidemeister_4_slide(k, move, inplace=True)
    return k
