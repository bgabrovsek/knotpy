"""Orientations of diagrams."""

from __future__ import annotations

__all__ = ["orient", "unorient", "orientations", "reverse"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import re
from collections.abc import Iterable
from itertools import product

from knotpy.algorithms.topology import edges
from knotpy.classes.endpoint import Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram, PlanarDiagram


def orient_edges(k: Diagram, edge_paths: Iterable[list[Endpoint]]) -> OrientedPlanarDiagram:
    """Return the diagram with given orientations of edges.

    Args:
        k: Diagram.
        edge_paths: All edges of the diagram, given by lists of endpoints, see :func:`edges`. Each edge is
            directed towards the first endpoint of the list. To change the orientation, reverse the list.
    """
    oriented = OrientedPlanarDiagram(**k.attr)
    for node, inst in k.nodes.items():
        oriented.add_node(node, create_using=type(inst), degree=len(inst), **inst.attr)

    for path in edge_paths:
        for head, tail in zip(path[::2], path[1::2]):
            oriented.set_arc((
                OutgoingEndpoint(tail.node, tail.position, **tail.attr),
                IngoingEndpoint(head.node, head.position, **head.attr),
            ))

    return oriented


def orientations(k: Diagram, up_to_reversal: bool = False) -> list[OrientedPlanarDiagram]:
    """Return all orientations of a diagram.

    A diagram with n edges (closed components count as edges) has 2^n orientations. The edges are sorted and the
    i-th sign at the end of the name is "+" if the i-th edge has the same orientation as in :func:`orient`, and "-"
    if it is reversed.

    Args:
        k: Diagram. If it is oriented, the orientation is forgotten.
        up_to_reversal: If True, return only the orientations that start with "+", i.e. one from each pair of
            orientations that differ by a reversal of all edges.

    Example:
        >>> import knotpy as kp
        >>> for k in kp.orientations(kp.knot("3_1")): print(k)
        Oriented diagram named 3_1+ a → X(b3o c0i c3i b0o), b → X(a3i c2o c1o a0i), c → X(a1o b2i b1i a2o)
        Oriented diagram named 3_1- a → X(b3i c0o c3o b0i), b → X(a3o c2i c1i a0o), c → X(a1i b2o b1o a2i)
    """
    if k.is_oriented():
        k = unorient(k)

    # compare types of names first, since names of different types (e.g. strings and integers) cannot be compared
    k_edges = sorted(edges(k), key=lambda edge: [(type(ep.node).__name__, ep.node, ep.position) for ep in edge])

    result = []
    for signs in product("+-", repeat=len(k_edges)):
        if up_to_reversal and signs and signs[0] == "-":
            break
        oriented = orient_edges(k, (edge if sign == "+" else edge[::-1] for edge, sign in zip(k_edges, signs)))
        if k.name:
            oriented.name = f"{k.name}{''.join(signs)}"
        result.append(oriented)
    return result


def orient(k: Diagram) -> OrientedPlanarDiagram:
    """Return a diagram with one of the orientations, the same for each call.

    Example:
        >>> import knotpy as kp
        >>> kp.orient(kp.knot("3_1"))
        Oriented diagram named 3_1 a → X(b3o c0i c3i b0o), b → X(a3i c2o c1o a0i), c → X(a1o b2i b1i a2o)
    """
    return orient_edges(k, edges(k))


def _reversed_name(name: str) -> str:
    """Return the name with the opposite signs at the beginning or at the end. If there are no signs, add "-"."""
    base, signs = re.fullmatch(r"(.*?)([+-]*)", name, flags=re.DOTALL).groups()
    if signs:
        return base + signs.translate(str.maketrans("+-", "-+"))
    if base[0] in "+-":
        return ("-" if base[0] == "+" else "+") + base[1:]
    return "-" + base


def reverse(k: OrientedPlanarDiagram, inplace: bool = False) -> OrientedPlanarDiagram:
    """Reverse the orientation of all arcs.

    If the name contains the orientation, it is also reversed, e.g. the reverses of "+3_1", "3_1", and "L2a_1+-"
    are "-3_1", "-3_1", and "L2a_1-+".

    Args:
        k: Oriented diagram.
        inplace: If True, change ``k``, otherwise return a copy.

    Raises:
        TypeError: If the diagram is not oriented.
    """
    if not k.is_oriented():
        raise TypeError("Cannot reverse an unoriented planar diagram")
    if not inplace:
        k = k.copy()

    for inst in k.nodes.values():
        for position, ep in enumerate(inst):
            inst[position] = ep.reverse_type()(ep.node, ep.position, **ep.attr)

    if k.name and isinstance(k.name, str):
        k.name = _reversed_name(k.name)
    return k


def unorient(k: Diagram) -> PlanarDiagram:
    """Return a copy of the diagram without the orientation."""
    return k.copy(copy_using=PlanarDiagram)
