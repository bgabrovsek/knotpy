"""Symmetries of diagrams."""

from __future__ import annotations

__all__ = ["mirror", "flip"]
__version__ = "0.2"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import re
from collections.abc import Collection, Hashable

from knotpy.classes.planardiagram import Diagram


def _mirrored_name(name: str) -> str:
    """Add or remove "*" at the end of the name, but before the orientation, e.g. "L2a_1+-" becomes "L2a_1*+-"."""
    base, star, signs = re.fullmatch(r"(.*?)(\*?)([+-]*)", name, flags=re.DOTALL).groups()
    return base + ("" if star else "*") + signs


def mirror(k: Diagram, crossings: Collection[Hashable] | None = None, inplace: bool = False) -> Diagram:
    """Return the mirror image of a diagram, i.e. switch the over- and under-arcs at all crossings.

    The framing changes the sign and "*" is added to (or removed from) the name.

    Args:
        k: Diagram.
        crossings: If given, switch only these crossings. In this case, the framing does not change and the name is
            removed.
        inplace: If True, change ``k``, otherwise return a copy.

    Example:
        >>> import knotpy as kp
        >>> kp.mirror(kp.knot("3_1"))
        Diagram named 3_1* a → X(b1 b0 c1 c0), b → X(a1 a0 c3 c2), c → X(a3 a2 b3 b2)
    """
    if not inplace:
        k = k.copy()

    for crossing in list(k.crossings) if crossings is None else crossings:
        k.permute_node(crossing, (1, 2, 3, 0))

    if crossings is not None:
        k.attr.pop("name", None)
        return k

    if k.framing:
        k.framing = -k.framing
    if k.name and isinstance(k.name, str):
        k.name = _mirrored_name(k.name)
    return k


def flip(k: Diagram, nodes: Collection[Hashable] | None = None, inplace: bool = False) -> Diagram:
    """Flip a diagram, i.e. rotate it in space by 180° around an axis in the plane.

    The CCW order of the endpoints is reversed at every node. At the crossings, the over- and under-arcs are switched,
    so the flipped diagram represents the same knot. This does not hold for diagrams with virtual crossings.

    Args:
        k: Diagram.
        nodes: If given, reverse only these nodes. This is used to flip a part of the diagram, e.g. a tangle.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    if not inplace:
        k = k.copy()
    for node in list(k.nodes) if nodes is None else nodes:
        k.permute_node(node, range(k.degree(node) - 1, -1, -1))
    return k
