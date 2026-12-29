"""Kauffman bracket polynomial and the Kauffman bracket skein module.

The bracket ⟨·⟩ is an invariant of unoriented framed links given by the relations:

1. ⟨U⟩ = 1, where U is the unknot,
2. ⟨L_X⟩ = A ⟨L_0⟩ + A⁻¹ ⟨L_∞⟩,
3. ⟨L ⊔ U⟩ = (-A² - A⁻²) ⟨L⟩.

Reference:
    L. H. Kauffman, State models and the Jones polynomial, Topology 26 (1987), no. 3, 395-407.
"""

from __future__ import annotations

__all__ = ["bracket", "kauffman_bracket_skein_module"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterator

import sympy as sp

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.components_link import number_of_link_components
from knotpy.algorithms.orientation import unorient
from knotpy.algorithms.remove import remove_unknots
from knotpy.algorithms.topology import is_empty_diagram, is_knot
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.invariants._symbols import _A, _KAUFFMAN_TERM, _x, _y, _z
from knotpy.invariants._utils import _check_no_virtual_crossings, _temporary_settings
from knotpy.invariants.skein import smoothen_crossing
from knotpy.invariants.writhe import writhe
from knotpy.reidemeister.simplify import simplify_decreasing
from knotpy.utils.module import Module


def _lowest_exponent(polynomial: sp.Expr, variable: sp.Symbol) -> int:
    """Return the minimal exponent of the variable in an expanded Laurent polynomial."""
    return int(min(term.as_coeff_exponent(variable)[1] for term in sp.Add.make_args(polynomial)))


def _kauffman_states(k: Diagram, framing: int) -> Iterator[tuple[sp.Expr, PlanarDiagram]]:
    """Resolve the crossings by relation 2 and yield pairs (coefficient, diagram without crossings).

    Reidemeister moves are made in between, their changes of the framing are included in the coefficients.
    """
    k = unorient(k) if k.is_oriented() else k.copy()
    k.framing = framing
    stack = [(0, k)]  # exponent of A, diagram

    while stack:
        exponent, k = stack.pop()
        simplify_decreasing(k, inplace=True)

        if k.crossings:
            crossing = next(iter(k.crossings))
            stack.append((exponent + 1, smoothen_crossing(k, crossing, method="A")))
            stack.append((exponent - 1, smoothen_crossing(k, crossing, method="B")))
        else:
            yield _A ** exponent * (-_A ** 3) ** (-k.framing), k


def kauffman_bracket_skein_module(k: PlanarDiagram, normalize: bool = True) -> list[tuple[sp.Expr, PlanarDiagram]]:
    """Return the diagram as an element ∑ rᵢsᵢ of the Kauffman bracket skein module.

    Relations 2 and 3 are used until the diagrams sᵢ have no crossings and no unknots, e.g. for knotoids and bonded
    knots. The empty diagram represents the empty link, so the unknot equals -A² - A⁻² times the empty diagram.

    The diagrams are simplified by the moves in ``settings.allowed_moves``. For knotoids, R4 must not be allowed, since
    it moves an arc over an endpoint of the knotoid.

    Args:
        k: Unoriented diagram.
        normalize: If True, ignore the framing. Knots are multiplied by (-A³)^(-writhe), other diagrams by the power of
            -A³ for which the lowest exponent is 0, 1 or 2.

    Returns:
        list: Pairs (rᵢ, sᵢ), sorted by sᵢ.

    Raises:
        NotImplementedError: If the diagram is oriented.
        ValueError: If the diagram has virtual crossings.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b3) b=X(c0 c2 c1 a0) c=X(b0 b2 b1 d0) d=V(c3)")
        >>> kp.settings.allowed_moves = "R1,R2,R3"
        >>> kp.kauffman_bracket_skein_module(k)
        [(A**8 + A**6 - A**2, Diagram a → V(b0), b → V(a0) with framing 0)]
        >>> kp.settings.allowed_moves = "R1,R2,R3,R4,R5"
    """
    if k.is_oriented():
        raise NotImplementedError("The Kauffman bracket skein module is not implemented for oriented diagrams.")
    _check_no_virtual_crossings(k, "Kauffman bracket skein module")

    expression = Module()
    with _temporary_settings(trace_moves=False, r5_only_trivalent=True):
        for coefficient, state in _kauffman_states(k, framing=0 if normalize else k.framing or 0):
            coefficient *= _KAUFFMAN_TERM ** remove_unknots(state)
            state = canonical(state)
            state.framing = 0
            state.name = None
            expression += coefficient, state

    if normalize:
        if is_knot(k):
            expression *= (-_A ** -3) ** writhe(k)
        else:
            lowest_exponent = min(_lowest_exponent(sp.expand(r), _A) for r, _ in expression.to_tuple())
            expression *= (-_A ** -3) ** (lowest_exponent // 3)

    return [(sp.expand(r), s) for r, s in expression.to_tuple()]


def bracket_from_homflypt(polynomial_xyz: sp.Expr) -> sp.Expr:
    """Return the normalized bracket polynomial from the HOMFLY-PT polynomial in variables x, y, z."""
    polynomial = polynomial_xyz.subs({_x: _A ** 4, _y: -_A ** -4, _z: _A ** 2 - _A ** -2})
    if _lowest_exponent(polynomial_xyz, _z) < 0:
        polynomial = sp.cancel(polynomial)  # links
    return sp.expand(polynomial)


def bracket(k: Diagram, normalize: bool = True) -> sp.Expr:
    """Return the Kauffman bracket polynomial of a knot or link in the variable A.

    Args:
        k: Diagram of a knot or link, which can have virtual crossings.
        normalize: If True, multiply by (-A³)^(-writhe). The result is an invariant of unframed links. If False, the
            framing of the diagram is considered.

    Raises:
        ValueError: If the diagram has vertices (that are not unknots).

    Example:
        >>> import knotpy as kp
        >>> kp.bracket(kp.knot("3_1"))
        A**(-4) + A**(-12) - 1/A**16
        >>> kp.bracket(kp.knot("3_1"), normalize=False)
        -A**5 - 1/A**3 + A**(-7)
    """
    from knotpy.tables.knot import knot_precomputed_homflypt  # the tables import the invariants

    precomputed = knot_precomputed_homflypt(k)
    if precomputed is not None:
        polynomial = bracket_from_homflypt(precomputed)
        return polynomial if normalize else sp.expand(polynomial * (-_A ** 3) ** (writhe(k) - (k.framing or 0)))

    polynomial = sp.Integer(0)
    with _temporary_settings(trace_moves=False, r5_only_trivalent=True):
        for coefficient, state in _kauffman_states(k, framing=0 if normalize else k.framing or 0):
            number_of_unknots = remove_unknots(state)
            if state.virtual_crossings and not state.vertices:
                number_of_unknots += number_of_link_components(state)  # closed curves with only virtual crossings
            elif not is_empty_diagram(state):
                raise ValueError("The bracket polynomial is only defined for knots and links.")
            polynomial += coefficient * _KAUFFMAN_TERM ** (number_of_unknots - 1)

    if normalize:
        polynomial *= (-_A ** 3) ** (-writhe(k))
    return sp.expand(polynomial)
