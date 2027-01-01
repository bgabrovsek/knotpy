"""Tangles, i.e. diagrams with four leaves that are numbered 0, 1, 2, 3 by the attribute ``"tangle_endpoint"``.

The numbers mark the corners of the tangle in the CCW order::

    0 = NW    3 = NE
    1 = SW    2 = SE

When a diagram is cut into two tangles, equal numbers mark the two ends of the same cut arc, so the numbers go around
the two tangles in opposite directions. In the first tangle of :func:`tangle_decompositions` they are in the CW order,
i.e. 0 = NW, 1 = NE, 2 = SE, 3 = SW, and in the second one in the CCW order. For the same reason,
:func:`compose_tangles` needs two tangles with opposite directions. The function
:func:`~knotpy.algorithms.symmetry.flip` changes the direction.

The sum, the product, and the closures accept both directions, and their results are numbered in the CCW order. If no
component of the diagram has more than two of the leaves (e.g. in the tangles 0 and ∞), the direction cannot be
determined and the CCW order is used.

The tangle 1 is the crossing with the over-arc from SW to NE. The conventions agree with Conway's and with
:mod:`knotpy.drawing.draw_tangle`.
"""

from __future__ import annotations

__all__ = [
    "tangle_decompositions", "is_integer_tangle", "compose_tangles", "rotate", "tangle_sum", "tangle_product",
    "numerator_closure", "denominator_closure", "integer_tangle", "rational_tangle",
]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from collections.abc import Hashable
from fractions import Fraction
from functools import reduce
from itertools import pairwise
from numbers import Rational

from knotpy.algorithms.cut_set import arc_cut_sets, cut_decomposition
from knotpy.algorithms.disjoint_union import (
    _disjoint_components_nodes,
    add_unknot,
    disjoint_union,
    number_of_disjoint_components,
)
from knotpy.algorithms.symmetry import flip, mirror
from knotpy.classes.planardiagram import Diagram, PlanarDiagram

_TANGLE_ENDPOINT = "tangle_endpoint"
_NW, _SW, _SE, _NE = range(4)


def tangle_decompositions(k: Diagram, minimal_component_nodes: int = 2) -> list[list[Diagram]]:
    """Return all decompositions of a diagram into two tangles, i.e. cut the diagram at four arcs in all possible ways.

    Args:
        k: Connected diagram.
        minimal_component_nodes: Minimal number of nodes in each tangle (without leaves).

    Raises:
        ValueError: If the diagram is not connected or if it is already a tangle.
    """
    if any(_TANGLE_ENDPOINT in inst.attr for inst in k.nodes.values()):
        raise ValueError("The diagram already has tangle endpoints")
    if number_of_disjoint_components(k) != 1:
        raise ValueError("Cannot compute tangle decomposition of a diagram with more than one disjoint component")

    cut_sets = arc_cut_sets(
        k, order=4, minimum_partition_nodes=minimal_component_nodes, return_ccw_ordered_endpoints=True
    )
    return [cut_decomposition(k, endpoints[0], vertex_marker=_TANGLE_ENDPOINT) for _, endpoints in cut_sets]


def compose_tangles(tangle1: Diagram, tangle2: Diagram) -> Diagram:
    """Compose two tangles by joining the leaves with the same numbers.

    Raises:
        ValueError: If the leaves are not numbered 0, 1, 2, 3 or if the orientations do not match.
    """
    k = disjoint_union(tangle1, tangle2)

    for i in range(4):
        leaves = [node for node, inst in k.nodes.items() if inst.attr.get(_TANGLE_ENDPOINT) == i]
        if len(leaves) != 2:
            raise ValueError("Cannot compose tangles: endpoint labels are missing or incorrect")

        ep1, ep2 = (k.nodes[leaf][0] for leaf in leaves)
        if ep1.node == leaves[1]:
            # the leaves are already connected by an arc, which now becomes a closed component
            add_unknot(k, attr=ep1.attr)
        elif k.is_oriented() and type(ep1) is type(ep2):
            raise ValueError("Cannot compose tangles: the orientations do not match")
        else:
            k.set_arc((ep1, ep2))
        k.remove_nodes_from(leaves, remove_incident_endpoints=False)

    return k


def rotate(tangle: Diagram, angle: int, inplace: bool = True) -> Diagram:
    """Rotate a tangle by a multiple of 90°, i.e. add ``angle / 90`` to the numbers of the leaves (modulo 4).

    Args:
        tangle: Tangle.
        angle: Angle in degrees.
        inplace: If True, change ``tangle``, otherwise return a copy.

    Raises:
        ValueError: If the angle is not a multiple of 90.
    """
    if angle % 90 != 0:
        raise ValueError("Angle must be a multiple of 90 degrees")
    if not inplace:
        tangle = tangle.copy()

    for inst in tangle.nodes.values():
        if _TANGLE_ENDPOINT in inst.attr:
            inst.attr[_TANGLE_ENDPOINT] = (inst.attr[_TANGLE_ENDPOINT] + angle // 90) % 4
    return tangle


def is_integer_tangle(tangle: Diagram) -> bool:
    """Return True if the tangle is a horizontal or vertical row of n crossings.

    This is the case if the tangle consists of n crossings and four leaves, and has n - 1 bigons.
    """
    number_of_crossings = tangle.number_of_crossings
    if number_of_crossings != len(tangle) - 4 or any(tangle.degree(v) != 1 for v in tangle.vertices):
        return False
    bigons = sum(len(face) == 2 and all(ep.node in tangle.crossings for ep in face) for face in tangle.faces)
    return bigons == max(number_of_crossings - 1, 0)


def _leaves(tangle: Diagram) -> list[Hashable]:
    """Return the leaves 0, 1, 2, 3 of a tangle.

    Raises:
        ValueError: If the diagram does not have four leaves with these numbers.
    """
    leaves = {node: inst.attr[_TANGLE_ENDPOINT] for node, inst in tangle.nodes.items() if _TANGLE_ENDPOINT in inst.attr}
    if sorted(leaves.values()) != [0, 1, 2, 3] or any(tangle.degree(leaf) != 1 for leaf in leaves):
        raise ValueError("The diagram is not a tangle, it must have four leaves with tangle endpoints 0, 1, 2, 3")
    return sorted(leaves, key=leaves.get)


def _reverse_numbering(tangle: Diagram) -> None:
    """Exchange the numbers 1 and 3 of the leaves."""
    leaves = _leaves(tangle)
    tangle.nodes[leaves[1]].attr[_TANGLE_ENDPOINT] = 3
    tangle.nodes[leaves[3]].attr[_TANGLE_ENDPOINT] = 1


def _ccw_numbered(tangle: Diagram) -> Diagram:
    """Return a copy of a tangle with the leaves numbered in the CCW order, where 0 does not change.

    Raises:
        ValueError: If the diagram is not a tangle or if the leaves are not numbered around the tangle.
    """
    tangle = tangle.copy()
    leaves = _leaves(tangle)

    # numbers of the leaves of each component in the CW order, obtained by travelling along the outer face
    cycles = []
    for nodes in _disjoint_components_nodes(tangle):
        numbers = [i for i, leaf in enumerate(leaves) if leaf in nodes]
        if not numbers:
            continue
        cycle = numbers[:1]
        while True:
            ep = tangle.nodes[leaves[cycle[-1]]][0]
            while ep.node not in leaves:
                ep = tangle.nodes[ep.node][(ep.position - 1) % tangle.degree(ep.node)]
            if (number := leaves.index(ep.node)) == cycle[0]:
                break
            cycle.append(number)
        if len(cycle) != len(numbers):
            raise ValueError("The diagram is not a tangle, the leaves are not in the same face")
        cycles.append(cycle)

    def is_numbered(direction: int) -> bool:
        """Return True if the numbers increase (1) or decrease (-1) along all cycles, modulo 4."""
        return all(
            sum((direction * (j - i)) % 4 or 4 for i, j in zip(cycle, cycle[1:] + cycle[:1])) == 4 for cycle in cycles
        )

    if any(set(cycle) == {0, 2} for cycle in cycles) and any(set(cycle) == {1, 3} for cycle in cycles):
        raise ValueError("The diagram is not a tangle, the strands 0-2 and 1-3 do not intersect")
    if not is_numbered(-1):
        if not is_numbered(1):
            raise ValueError("The leaves are not numbered in the CCW or CW order around the tangle")
        _reverse_numbering(tangle)
    return tangle


def _join_leaves(k: Diagram, leaf1: Hashable, leaf2: Hashable) -> None:
    """Join the arcs that end at two leaves and remove the leaves."""
    ep1, ep2 = k.nodes[leaf1][0], k.nodes[leaf2][0]
    if ep1.node == leaf2:
        # the leaves are already connected by an arc, which now becomes a closed component
        add_unknot(k, attr=ep1.attr)
    elif k.is_oriented() and type(ep1) is type(ep2):
        raise ValueError("Cannot join the tangle endpoints: the orientations do not match")
    else:
        k.set_arc((ep1, ep2))
    k.remove_nodes_from((leaf1, leaf2), remove_incident_endpoints=False)


def _reflect(tangle: Diagram) -> Diagram:
    """Return the reflection of a CCW numbered tangle through the line from NW to SE. The over-arcs stay over-arcs."""
    tangle = mirror(flip(tangle), inplace=True)
    _reverse_numbering(tangle)
    return tangle


def tangle_sum(*tangles: Diagram) -> Diagram:
    """Return the sum a + b + ... of tangles, i.e. place the tangles in a row from left to right.

    The endpoints NE and SE of each tangle are joined with NW and SW of the next one. See
    :mod:`knotpy.algorithms.tangle` for the positions of the endpoints. The crossings are not reduced, e.g. 1 + (-1)
    has two crossings.

    Raises:
        ValueError: If no tangles are given, if a diagram is not a tangle, or if the orientations do not match.

    Example:
        >>> import knotpy as kp
        >>> k = kp.tangle_sum(kp.rational_tangle(1, 3), kp.rational_tangle(1, 3), kp.rational_tangle(1, 2))
        >>> kp.identify(kp.numerator_closure(k)).rstrip("*")
        '8_5'
    """
    tangles = [_ccw_numbered(tangle) for tangle in tangles]
    k, relabel_dicts = disjoint_union(*tangles, return_relabel_dicts=True)
    k.attr.pop("name", None)
    leaves = [[relabel[leaf] for leaf in _leaves(tangle)] for tangle, relabel in zip(tangles, relabel_dicts)]
    for left, right in pairwise(leaves):
        _join_leaves(k, left[_NE], right[_NW])
        _join_leaves(k, left[_SE], right[_SW])
    return k


def tangle_product(*tangles: Diagram) -> Diagram:
    """Return Conway's product a b ... of tangles, where a b is the sum of the reflection of a and b.

    The tangle a is reflected through the line from NW to SE, which is not a rotation. For rational tangles with
    fractions p and q, the product has the fraction 1/p + q. The product is not associative, a b c is (a b) c.

    Raises:
        ValueError: If no tangles are given, if a diagram is not a tangle, or if the orientations do not match.

    Example:
        >>> import knotpy as kp
        >>> k = kp.tangle_product(kp.integer_tangle(2), kp.integer_tangle(2))
        >>> kp.identify(kp.numerator_closure(k))
        '4_1'
    """
    if len(tangles) < 2:
        return tangle_sum(*tangles)
    return reduce(lambda a, b: tangle_sum(_reflect(_ccw_numbered(a)), b), tangles)


def _close(tangle: Diagram, *pairs: tuple[int, int]) -> Diagram:
    """Return the diagram where the given pairs of endpoints are joined."""
    k = _ccw_numbered(tangle)
    k.attr.pop("name", None)
    leaves = _leaves(k)
    for i, j in pairs:
        _join_leaves(k, leaves[i], leaves[j])
    return k


def numerator_closure(tangle: Diagram) -> Diagram:
    """Return the numerator closure, i.e. join NW with NE and SW with SE.

    The closure of a rational tangle p/q is the 2-bridge knot or link with determinant abs(p).

    Raises:
        ValueError: If the diagram is not a tangle or if the orientations do not match.

    Example:
        >>> import knotpy as kp
        >>> kp.identify(kp.numerator_closure(kp.rational_tangle(5, 2)))
        '4_1'
    """
    return _close(tangle, (_NW, _NE), (_SW, _SE))


def denominator_closure(tangle: Diagram) -> Diagram:
    """Return the denominator closure, i.e. join NW with SW and NE with SE.

    The closure of a rational tangle p/q is the 2-bridge knot or link with determinant abs(q).

    Raises:
        ValueError: If the diagram is not a tangle or if the orientations do not match.

    Example:
        >>> import knotpy as kp
        >>> kp.identify(kp.denominator_closure(kp.rational_tangle(2, 5)))
        '4_1'
    """
    return _close(tangle, (_NW, _SW), (_NE, _SE))


def _elementary_tangle(n: int) -> PlanarDiagram:
    """Return the tangle -1, 0, or 1."""
    k = PlanarDiagram()
    if n:
        k.add_crossing("a")
    leaves = "bcde" if n else "abcd"
    for i, leaf in enumerate(leaves):
        k.add_vertex(leaf, degree=1, **{_TANGLE_ENDPOINT: i})
    if n:
        # the under-arc of the tangle 1 connects NW and SE
        k.set_arcs_from((("a", (i + (n < 0)) % 4), (leaf, 0)) for i, leaf in enumerate(leaves))
    else:
        k.set_arcs_from([((leaves[_NW], 0), (leaves[_NE], 0)), ((leaves[_SW], 0), (leaves[_SE], 0))])
    return k


def integer_tangle(n: int) -> PlanarDiagram:
    """Return the integer tangle n, i.e. a horizontal row of abs(n) crossings.

    The tangle 0 consists of two horizontal arcs.

    Example:
        >>> import knotpy as kp
        >>> kp.integer_tangle(1)
        Diagram a → X(b0 c0 d0 e0), b → V(a0) tangle_endpoint=0, c → V(a1) tangle_endpoint=1, \
d → V(a2) tangle_endpoint=2, e → V(a3) tangle_endpoint=3
    """
    if n == 0:
        return _elementary_tangle(0)
    return tangle_sum(*[_elementary_tangle(1 if n > 0 else -1)] * abs(n))


def rational_tangle(numerator: int | Rational, denominator: int | Rational = 1) -> PlanarDiagram:
    """Return the rational tangle with the fraction ``numerator / denominator``.

    The diagram is alternating, with a minimal number of crossings. It is the product of integer tangles given by the
    continued fraction, e.g. 7/3 = 2 + 1/3 is the product 3 2 in Conway's notation.

    Args:
        numerator: Integer or fraction, e.g. ``Fraction(7, 3)``.
        denominator: Integer or fraction. If it is 0, the tangle ∞ is returned, i.e. two vertical arcs.

    Raises:
        TypeError: If the arguments are not integers or fractions.
        ValueError: If both arguments are 0.

    Example:
        >>> import knotpy as kp
        >>> k = kp.rational_tangle(7, 3)
        >>> k.number_of_crossings, kp.identify(kp.numerator_closure(k)).rstrip("*")
        (5, '5_2')
    """
    if not isinstance(numerator, Rational) or not isinstance(denominator, Rational):
        raise TypeError("The numerator and denominator must be integers or fractions")
    if denominator == 0:
        if numerator == 0:
            raise ValueError("The fraction 0/0 is not defined")
        return tangle_product(integer_tangle(0), integer_tangle(0))

    fraction = Fraction(numerator) / Fraction(denominator)
    terms = [int(fraction)]  # int rounds towards 0, so all terms have the same sign
    while fraction := fraction - terms[-1]:
        fraction = 1 / fraction
        terms.append(int(fraction))
    return tangle_product(*(integer_tangle(term) for term in reversed(terms)))
