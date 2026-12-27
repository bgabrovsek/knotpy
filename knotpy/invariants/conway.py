"""Conway polynomial."""

from __future__ import annotations

__all__ = ["conway"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import sympy as sp

from knotpy.classes.planardiagram import Diagram
from knotpy.invariants._symbols import _x, _y, _z
from knotpy.invariants.homflypt import homflypt


def conway(k: Diagram) -> sp.Expr:
    """Return the (Alexander-)Conway polynomial ∇ of a knot or link in the variable z.

    It is given by ∇(L₊) - ∇(L₋) = z ∇(L₀) and ∇(U) = 1, and is computed from the HOMFLY-PT polynomial.

    Args:
        k: Diagram of a knot or link. If it is unoriented, an orientation is chosen.

    Example:
        >>> import knotpy as kp
        >>> kp.conway(kp.knot("3_1"))
        z**2 + 1
    """
    return sp.expand(homflypt(k, variables="xyz").subs({_x: 1, _y: -1, _z: -_z}))
