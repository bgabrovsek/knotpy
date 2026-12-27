"""Writhe of a diagram."""

from __future__ import annotations

__all__ = ["writhe"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from knotpy.algorithms.orientation import orientations
from knotpy.classes.planardiagram import Diagram


def writhe(k: Diagram) -> int:
    """Return the writhe, i.e. the sum of the signs of the crossings.

    The writhe of an unoriented diagram is the minimal writhe over all orientations.

    Example:
        >>> import knotpy as kp
        >>> kp.writhe(kp.knot("3_1"))
        3
    """
    if k.is_oriented():
        return sum(k.sign(c) for c in k.crossings)
    # the signs do not change if all orientations are reversed
    return min(sum(o.sign(c) for c in o.crossings) for o in orientations(k, up_to_reversal=True))
