"""Mock Alexander polynomial of knotoids."""

from __future__ import annotations

__all__ = ["mock_alexander_polynomial"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import defaultdict

import sympy as sp

from knotpy.algorithms.orientation import orient
from knotpy.classes.endpoint import Endpoint, OutgoingEndpoint
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram
from knotpy.invariants._symbols import _w
from knotpy.invariants._utils import _check_no_virtual_crossings, _outgoing_terminals


def _weight(k: OrientedPlanarDiagram, ep: Endpoint) -> tuple[int, int]:
    """Return the weight ±w, ±w⁻¹ or 1 of the marker at an endpoint of a crossing, as a pair (sign, exponent)."""
    is_outgoing = isinstance(ep, OutgoingEndpoint)
    is_over = ep.position % 2 == 1
    is_positive = k.sign(ep.node) > 0

    if is_over == is_positive:
        return 1, 0
    if is_outgoing:
        return 1, -1 if is_over else 1
    return -1, 1 if is_over else -1


def mock_alexander_polynomial(k: Diagram) -> sp.Expr:
    """Return the mock Alexander polynomial of a knotoid in the variable w.

    The face at the tail of the knotoid is starred. A state is a choice of a marker in each of the other faces, so that
    every crossing has exactly one marker. The polynomial is the sum over all states of the products of the weights of
    markers.

    Args:
        k: Knotoid diagram. If it is unoriented, an orientation is chosen. If it has no endpoints, the result is 0.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b3) b=X(c0 c2 c1 a0) c=X(b0 b2 b1 d0) d=V(c3)")
        >>> kp.mock_alexander_polynomial(k)
        w**2 + w - 1/w
    """
    _check_no_virtual_crossings(k, "mock Alexander polynomial")
    k = k if k.is_oriented() else orient(k)

    terminals = _outgoing_terminals(k)
    if not terminals:
        return sp.Integer(0)

    # number of partial states (counted with signs), by the set of crossings with a marker and the exponent of w
    states = {(frozenset(), 0): 1}
    for face in k.faces:
        if terminals[0] in face:
            continue
        markers = [(ep.node, *_weight(k, ep)) for ep in face if isinstance(k.nodes[ep.node], Crossing)]
        new_states = defaultdict(int)
        for (marked_crossings, exponent), coefficient in states.items():
            for crossing, sign, marker_exponent in markers:
                if crossing not in marked_crossings:
                    new_states[marked_crossings | {crossing}, exponent + marker_exponent] += sign * coefficient
        states = new_states

    return sp.Add(*(coefficient * _w ** exponent for (_, exponent), coefficient in states.items()))
