"""Kauffman 2-variable polynomial."""

from __future__ import annotations

__all__ = ["kauffman"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import sympy as sp

from knotpy.algorithms.orientation import unorient
from knotpy.algorithms.remove import remove_unknots
from knotpy.algorithms.symmetry import mirror
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.invariants._symbols import _a, _KAUFFMAN_2_VARIABLE_SUM, _z
from knotpy.invariants._utils import _check_is_link, _temporary_settings
from knotpy.invariants.homflypt import _choose_crossing_for_switching
from knotpy.invariants.skein import smoothen_crossing
from knotpy.invariants.writhe import writhe
from knotpy.reidemeister.simplify import simplify_decreasing


def _compute_kauffman(k: PlanarDiagram) -> sp.Expr:
    """Return the polynomial L of a framed diagram."""
    stack = [k.copy(_coefficient=sp.Integer(1), _unknots=0)]
    polynomial = sp.Integer(0)

    while stack:
        k = simplify_decreasing(stack.pop(), inplace=True)
        k.attr["_unknots"] += remove_unknots(k)
        k, crossing = _choose_crossing_for_switching(k, sum_coefficient=_KAUFFMAN_2_VARIABLE_SUM)

        if crossing is not None:
            for diagram, coefficient in (
                (mirror(k, [crossing]), -1),
                (smoothen_crossing(k, crossing, method="A"), _z),
                (smoothen_crossing(k, crossing, method="B"), _z),
            ):
                diagram.attr["_coefficient"] *= coefficient
                stack.append(diagram)
        elif len(k) == 0:
            polynomial += sp.expand(
                k.attr["_coefficient"] * _a ** k.framing * _KAUFFMAN_2_VARIABLE_SUM ** (k.attr["_unknots"] - 1)
            )
        else:
            raise ValueError("The Kauffman polynomial is only defined for knots and links.")

    return polynomial


def kauffman(k: Diagram) -> sp.Expr:
    """Return the Kauffman 2-variable polynomial F of a knot or link in variables a and z.

    It is given by F(K) = a^writhe(K) L(K), where L is the invariant of unoriented framed links with

    - L(U) = 1,
    - L(s₊) = a⁻¹ L(s) and L(s₋) = a L(s), where s₊ and s₋ are the strand s with a positive and negative kink,
    - L(L₊) + L(L₋) = z L(L₀) + z L(L_∞).

    For the mirror image K*, it holds F(K*)(a, z) = F(K)(a⁻¹, z).

    Args:
        k: Diagram of a knot or link. For an unoriented link, the orientation with the minimal writhe is used.

    Raises:
        ValueError: If the diagram has vertices (that are not unknots).

    Example:
        >>> import knotpy as kp
        >>> kp.kauffman(kp.knot("3_1"))
        a**5*z + a**4*z**2 - a**4 + a**3*z + a**2*z**2 - 2*a**2
    """
    _check_is_link(k, "Kauffman")
    diagram = unorient(k) if k.is_oriented() else k.copy()
    diagram.framing = 0

    with _temporary_settings(trace_moves=False, allowed_moves="R1,R2,R3", framed=True):
        polynomial = _compute_kauffman(diagram)

    return sp.expand(polynomial * _a ** writhe(k))
