"""Affine index polynomial of knotoids."""

from __future__ import annotations

__all__ = ["affine_index_polynomial"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import sympy as sp

from knotpy.algorithms.orientation import orient
from knotpy.classes.endpoint import IngoingEndpoint
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram
from knotpy.invariants._symbols import _t
from knotpy.invariants._utils import _check_no_virtual_crossings, _outgoing_terminals


def affine_index_polynomial(k: Diagram) -> sp.Expr:
    """Return the affine index polynomial of a knotoid.

    The polynomial is ∑ sign(c) (t^w(c) - 1), where the sum goes over the crossings c. The weights w(c) are obtained
    by labelling the arcs from the tail to the head with integers. The label changes by ±1 at every crossing.

    Args:
        k: Knotoid diagram. If it is unoriented, an orientation is chosen.

    Raises:
        ValueError: If the diagram has no endpoints.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b3) b=X(c0 c2 c1 a0) c=X(b0 b2 b1 d0) d=V(c3)")
        >>> kp.affine_index_polynomial(k)
        t - 2 + 1/t
    """
    _check_no_virtual_crossings(k, "affine index polynomial")
    k = k if k.is_oriented() else orient(k)

    terminals = _outgoing_terminals(k)
    if not terminals:
        raise ValueError("The affine index polynomial is only defined for knotoids (no vertex of degree 1 found).")

    weights = {c: -k.sign(c) for c in k.crossings}
    label = 0
    ep = k.twin(terminals[0])

    while isinstance(k.nodes[ep.node], Crossing):
        # does the other strand cross from right to left?
        is_crossing_ingoing = isinstance(k.endpoint_from_pair((ep.node, (ep.position - 1) % 4)), IngoingEndpoint)

        weights[ep.node] += label if (k.sign(ep.node) > 0) != is_crossing_ingoing else -label
        label += 1 if is_crossing_ingoing else -1
        ep = k.twin((ep.node, (ep.position + 2) % 4))

    return sp.expand(sum(k.sign(c) * (_t ** weights[c] - 1) for c in k.crossings))
