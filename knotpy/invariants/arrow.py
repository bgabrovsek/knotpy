"""Arrow polynomial of knotoids.

Reference:
    N. Gügümcü, L. H. Kauffman, New invariants of knotoids, European Journal of Combinatorics 65 (2017), 186-229,
    arXiv:1602.03579.
"""

from __future__ import annotations

__all__ = ["arrow_polynomial"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable
from itertools import product

import sympy as sp

from knotpy.algorithms.disjoint_union import add_unknot
from knotpy.algorithms.naming import unique_new_node_name
from knotpy.algorithms.orientation import orient
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram
from knotpy.invariants._symbols import _A, _KAUFFMAN_TERM
from knotpy.invariants._utils import _check_no_virtual_crossings, _outgoing_terminals
from knotpy.invariants.skein import smoothen_crossing
from knotpy.invariants.writhe import writhe


def disoriented_smoothing(k: OrientedPlanarDiagram, crossing: Hashable) -> None:
    """Smoothen a crossing in place so that the orientations do not match, see Fig. 36 of arXiv:1602.03579.

    The two cusps are bivalent vertices. The attribute ``acute`` of their endpoints gives the side of the acute angle.
    """
    node = k.nodes[crossing]
    first = 0 if type(node[0]) is type(node[1]) else 1

    for positions in ((first, first + 1), (first + 2, (first + 3) % 4)):
        cusp = unique_new_node_name(k)
        k.add_vertex(cusp, degree=2)
        for i, position in enumerate(positions):
            ep = node[position]
            k.set_endpoint((cusp, i), ep)
            k.set_endpoint(ep, (cusp, i), create_using=type(ep).reverse_type(), acute=bool(i))

    k.remove_node(crossing, remove_incident_endpoints=False)


def _components_paths(k: OrientedPlanarDiagram) -> tuple[list[list[Endpoint]], list[list[Endpoint]]]:
    """Return the closed and the open components of a diagram without crossings, as lists of endpoints."""
    available_endpoints = set(k.endpoints)

    def path_from(ep: Endpoint) -> list[Endpoint]:
        path = []
        while ep in available_endpoints:
            twin = k.twin(ep)
            path += [ep, twin]
            available_endpoints.difference_update((ep, twin))
            if k.degree(twin.node) == 1:
                break
            ep = k.endpoint_from_pair((twin.node, 1 - twin.position))
        return path

    open_components = [path_from(ep) for ep in _outgoing_terminals(k)]
    closed_components = []
    while available_endpoints:
        closed_components.append(path_from(next(iter(available_endpoints))))

    return closed_components, open_components


def _remove_consecutive_cusps(k: OrientedPlanarDiagram) -> None:
    """Remove pairs of consecutive cusps with acute angles on opposite sides, in place."""
    reductions_were_made = True
    while reductions_were_made:
        reductions_were_made = False
        for node, position in product(list(k.vertices), (0, 1)):
            if node not in k.nodes or k.degree(node) != 2:
                continue

            ep = k.endpoint_from_pair((node, position))
            twin = k.twin(ep)
            if k.degree(twin.node) != 2 or ep.get("acute") == twin.get("acute"):
                continue

            # join the outer neighbours of the two cusps
            ep0 = k.twin((node, 1 - position))
            ep1 = k.twin((twin.node, 1 - twin.position))
            if ep0.node == twin.node and ep1.node == node:
                add_unknot(k)
            k.set_endpoint(ep0, ep1)
            k.set_endpoint(ep1, ep0)
            k.remove_node(node, remove_incident_endpoints=False)
            k.remove_node(twin.node, remove_incident_endpoints=False)
            reductions_were_made = True


def _generator_to_variables(k: OrientedPlanarDiagram) -> sp.Expr:
    """Return the product of variables of a reduced state.

    A closed component with 2i cusps contributes Kᵢ (or -A² - A⁻² if there are no cusps) and an open component with 2i
    cusps contributes Lᵢ (or 1).
    """
    closed_components, open_components = _components_paths(k)

    polynomial = sp.Integer(1)
    for path in closed_components:
        polynomial *= _KAUFFMAN_TERM if len(path) == 2 else sp.Symbol(f"K{len(path) // 4}")
    for path in open_components:
        polynomial *= 1 if len(path) == 2 else sp.Symbol(f"L{(len(path) - 2) // 4}")
    return polynomial


def arrow_polynomial(k: Diagram, normalize: bool = True) -> sp.Expr:
    """Return the arrow polynomial of a knotoid in variables A, Kᵢ, and Lᵢ.

    The polynomial is the sum over all states, in which each crossing is smoothened with or against the orientation.
    After consecutive cusps with acute angles on opposite sides are removed, Kᵢ and Lᵢ count the remaining cusps on
    closed and open components.

    Args:
        k: Knotoid diagram. If it is unoriented, an orientation is chosen.
        normalize: If True, multiply by (-A³)^(-writhe), i.e. ignore the framing.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b3) b=X(c0 c2 c1 a0) c=X(b0 b2 b1 d0) d=V(c3)")
        >>> kp.arrow_polynomial(k)
        A**(-4) + L1/A**6 - L1/A**10
    """
    _check_no_virtual_crossings(k, "arrow polynomial")
    k = k if k.is_oriented() else orient(k)
    crossings = tuple(k.crossings)
    polynomial = sp.Integer(0)

    for signs in product((1, -1), repeat=len(crossings)):
        state = k.copy()
        for crossing, sign in zip(crossings, signs):
            if sign == state.sign(crossing):
                smoothen_crossing(state, crossing, method="O", inplace=True)
            else:
                disoriented_smoothing(state, crossing)
        _remove_consecutive_cusps(state)
        polynomial += _A ** sum(signs) * _generator_to_variables(state)

    exponent = writhe(k) if normalize else k.framing or 0
    return sp.expand(polynomial * (-_A ** 3) ** (-exponent))
