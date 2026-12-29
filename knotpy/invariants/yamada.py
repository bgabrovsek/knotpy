"""Yamada polynomial of spatial graphs.

The diagrams are simplified by Reidemeister moves during the computation, and the polynomials of small planar and
knotted graphs are cached.

Reference:
    S. Yamada, An invariant of spatial graphs, Journal of Graph Theory 13 (1989), no. 5, 537-551.
"""

from __future__ import annotations

__all__ = ["yamada", "yamada_mirror"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from typing import Any

import sympy as sp

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.contract import contract_arc
from knotpy.algorithms.orientation import unorient
from knotpy.algorithms.remove import remove_arc, remove_bivalent_vertices
from knotpy.algorithms.topology import bridges, loops
from knotpy.classes.freezing import freeze
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.invariants._symbols import _A, _YAMADA_SIGMA
from knotpy.invariants._utils import _check_no_virtual_crossings, _temporary_settings
from knotpy.invariants.skein import crossing_to_vertex, smoothen_crossing
from knotpy.reidemeister.simplify import simplify_decreasing
from knotpy.utils.cache import Cache

_YAMADA_KNOTTED_CACHE = True
_YAMADA_GRAPH_CACHE = True
_YAMADA_SIMPLIFY = True  # simplify the diagrams during the computation

_sigma_power = [sp.Integer(1)]  # σ⁰, σ¹, σ², ..., extended when needed

# unnormalized polynomials of small planar and knotted graphs in canonical form (approx. 7 KB per diagram)
_yamada_graph_cache = Cache(max_cache_size=10000, max_key_length=6)
_yamada_knotted_cache = Cache(max_cache_size=1000, max_key_length=5)


def _normalize(polynomial: sp.Expr) -> sp.Expr:
    """Multiply an expanded polynomial by the power of -A for which the lowest exponent is 0."""
    lowest_exponent = min(term.as_coeff_exponent(_A)[1] for term in sp.Add.make_args(polynomial))
    return sp.expand(polynomial * (-_A) ** (-lowest_exponent))


def yamada_mirror(expr: sp.Expr, normalize: bool = True) -> sp.Expr:
    """Return the Yamada polynomial of the mirror image, i.e. substitute A by A⁻¹.

    Args:
        expr: Yamada polynomial.
        normalize: If True, multiply by the power of -A for which the lowest exponent is 0.
    """
    polynomial = sp.expand(expr.subs(_A, _A ** -1))
    return _normalize(polynomial) if normalize else polynomial


def yamada(k: Diagram, normalize: bool = True) -> sp.Expr:
    """Return the Yamada polynomial Y of a spatial graph in the variable A.

    It is given by

    - Y(L_X) = A Y(L_0) + A⁻¹ Y(L_∞) + Y(L_V), where the crossing is replaced by a vertex in L_V,
    - Y(G) = Y(G - e) + Y(G / e), if the edge e is not a loop,
    - Y(G ⊔ H) = Y(G) Y(H), and Y(G ∨ H) = -Y(G) Y(H) for graphs joined at a vertex,
    - Y(∅) = 1, Y(vertex) = -1, and Y(vertex with a loop) = A + 1 + A⁻¹.

    Args:
        k: Diagram, its orientation is ignored.
        normalize: If True, multiply by the power of -A for which the lowest exponent is 0. The result is an invariant
            of unframed graphs with vertices of degree at most 3. If False, the framing of the diagram is considered.

    Example:
        >>> import knotpy as kp
        >>> kp.yamada(kp.theta("t0_1"))
        -A**4 - A**3 - 2*A**2 - A - 1
    """
    _check_no_virtual_crossings(k, "Yamada polynomial")
    # each arc contributes at most one loop
    _sigma_power.extend(sp.expand(_YAMADA_SIGMA ** i) for i in range(len(_sigma_power), len(k.arcs) + 1))

    k = unorient(k) if k.is_oriented() else k
    with _temporary_settings(trace_moves=False, r5_only_trivalent=True):
        polynomial = _compute_yamada(k, framing=0 if normalize else k.framing or 0)

    return _normalize(polynomial) if normalize else polynomial


def _factor(attr: dict[str, Any]) -> sp.Expr:
    """Return the factor of a state, given by the counters of smoothings, loops, vertices, and the framing."""
    sign = -1 if (attr["_isolated_vertices"] + attr["_loops"]) % 2 else 1
    return sign * _sigma_power[attr["_loops"]] * _A ** attr["_exponent"] * (-_A) ** int(-2 * attr["framing"])


def _compute_yamada(k: PlanarDiagram, first_pass_use_cache: bool = True, framing: int = 0) -> sp.Expr:
    """Return the unnormalized Yamada polynomial.

    Args:
        k: Unoriented diagram.
        first_pass_use_cache: If False, do not look for ``k`` itself in the cache.
        framing: Framing of the diagram.
    """
    k = k.copy(_exponent=0, _loops=0, _isolated_vertices=0, framing=framing)
    polynomial = sp.Integer(0)
    use_cache = _YAMADA_KNOTTED_CACHE and first_pass_use_cache
    stack = [k]

    while stack:
        k = stack.pop()
        if _YAMADA_SIMPLIFY:
            k = simplify_decreasing(k, inplace=True)

        if not k.crossings:
            polynomial += _yamada_graph(k)
        elif use_cache and len(k) <= _yamada_knotted_cache.max_key_length:
            polynomial += _yamada_knotted_from_cache(k)
        else:
            crossing = next(iter(k.crossings))
            k_A = smoothen_crossing(k, crossing, method="A")
            k_B = smoothen_crossing(k, crossing, method="B")
            k_A.attr["_exponent"] += 1
            k_B.attr["_exponent"] -= 1
            stack += [k_A, k_B, crossing_to_vertex(k, crossing)]
        use_cache = _YAMADA_KNOTTED_CACHE

    return sp.expand(polynomial)


def _yamada_graph(g: PlanarDiagram) -> sp.Expr:
    """Return the Yamada polynomial of a planar graph with counters in the attributes. The graph is changed."""
    stack = [g]
    polynomial = sp.Integer(0)

    while stack:
        g = stack.pop()
        _remove_loops_isolated_and_bivalent_vertices(g)

        if bridges(g):
            continue  # the polynomial is 0

        arc = next(iter(g.arcs), None)
        if arc is None:
            polynomial += _factor(g.attr)
        elif _YAMADA_GRAPH_CACHE and len(g) <= _yamada_graph_cache.max_key_length:
            polynomial += _yamada_graph_from_cache(g)
        else:
            stack.append(remove_arc(g, arc, inplace=False))
            stack.append(contract_arc(g, arc, inplace=False))

    return polynomial


def _yamada_knotted_from_cache(k: PlanarDiagram) -> sp.Expr:
    """Return the Yamada polynomial of a diagram with counters in the attributes, and store it in the cache."""
    factor = _factor(k.attr)
    k = canonical(k)
    k.attr = {}

    polynomial = _yamada_knotted_cache.get(k)
    if polynomial is None:
        _yamada_knotted_cache[freeze(k)] = polynomial = _compute_yamada(k, first_pass_use_cache=False)
    return polynomial * factor


def _yamada_graph_from_cache(g: PlanarDiagram) -> sp.Expr:
    """Return the Yamada polynomial of a planar graph with counters in the attributes, and store it in the cache."""
    factor = _factor(g.attr)
    g = canonical(g)
    g.attr = {}

    polynomial = _yamada_graph_cache.get(g)
    if polynomial is None:
        key = freeze(g)
        g = g.copy(_exponent=0, _loops=0, _isolated_vertices=0, framing=0)
        arc = next(iter(g.arcs))
        _yamada_graph_cache[key] = polynomial = sp.expand(
            _yamada_graph(remove_arc(g, arc, inplace=False)) + _yamada_graph(contract_arc(g, arc, inplace=False))
        )
    return sp.expand(polynomial * factor)


def _remove_loops_isolated_and_bivalent_vertices(g: PlanarDiagram) -> None:
    """Remove loops, vertices of degree 0 and 2 in place, and count the removed loops and vertices of degree 0."""
    remove_bivalent_vertices(g)

    while arcs := loops(g):
        remove_arc(g, arcs[0])
        g.attr["_loops"] += 1

    for v in [v for v in g.vertices if g.degree(v) == 0]:
        g.remove_node(v, remove_incident_endpoints=False)
        g.attr["_isolated_vertices"] += 1


# A slow implementation, used for testing


def _yamada_rec(k: PlanarDiagram) -> sp.Expr:
    """Return the (not expanded) unnormalized Yamada polynomial, computed directly by the definition."""
    if k.crossings:
        crossing = next(iter(k.crossings))
        return (
            _A * _yamada_rec(smoothen_crossing(k, crossing, method="A"))
            + _A ** -1 * _yamada_rec(smoothen_crossing(k, crossing, method="B"))
            + _yamada_rec(crossing_to_vertex(k, crossing))
        )

    if bridges(k):
        return sp.Integer(0)

    if arcs := loops(k):
        return -_YAMADA_SIGMA * _yamada_rec(remove_arc(k, arcs[0], inplace=False))

    if arc := next(iter(k.arcs), None):
        return _yamada_rec(remove_arc(k, arc, inplace=False)) + _yamada_rec(contract_arc(k, arc, inplace=False))

    return sp.Integer((-1) ** len(k))  # only vertices of degree 0 are left


def _naive_yamada_polynomial(k: PlanarDiagram, normalize: bool = True) -> sp.Expr:
    """Return the Yamada polynomial, computed without simplifications and caches. The framing is ignored."""
    polynomial = sp.expand(_yamada_rec(k))
    return _normalize(polynomial) if normalize else polynomial
