"""Jones polynomial."""

from __future__ import annotations

__all__ = ["jones"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import sympy as sp

from knotpy.classes.planardiagram import Diagram
from knotpy.invariants._symbols import _A, _t
from knotpy.invariants.bracket import bracket, bracket_from_homflypt


def jones_from_homflypt(polynomial_xyz: sp.Expr) -> sp.Expr:
    """Return the Jones polynomial from the HOMFLY-PT polynomial in variables x, y, z."""
    return sp.expand(bracket_from_homflypt(polynomial_xyz).subs({_A: _t ** sp.Rational(-1, 4)}))


def jones(k: Diagram) -> sp.Expr:
    """Return the Jones polynomial V of a knot or link in the variable t.

    It is given by t⁻¹ V(L₊) - t V(L₋) = (t^(1/2) - t^(-1/2)) V(L₀) and V(U) = 1, and is computed from the normalized
    bracket polynomial by the substitution A = t^(-1/4).

    Args:
        k: Diagram of a knot or link, which can have virtual crossings. For an unoriented link, the orientation with the
            minimal writhe is used.

    Example:
        >>> import knotpy as kp
        >>> kp.jones(kp.knot("3_1"))
        -t**4 + t**3 + t
    """
    return sp.expand(bracket(k, normalize=True).subs({_A: _t ** sp.Rational(-1, 4)}))
