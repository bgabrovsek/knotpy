"""Tutte polynomial of planar graphs."""

from __future__ import annotations

__all__ = ["tutte"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import sympy as sp

from knotpy.algorithms.contract import contract_arc
from knotpy.algorithms.orientation import unorient
from knotpy.algorithms.remove import remove_arc
from knotpy.algorithms.topology import bridges, is_bridge, is_loop, is_planar_graph, loops
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.invariants._symbols import _x, _y


def deletion_contraction(k: PlanarDiagram, *, contract_bridges: bool = True) -> list[PlanarDiagram]:
    """Delete and contract arcs until only loops and bridges are left, and return all obtained graphs.

    Args:
        k: Planar graph.
        contract_bridges: If True, delete and contract also bridges, so that only loops are left.
    """
    resolved = []
    stack = [k]

    while stack:
        k = stack.pop()
        arc = next((arc for arc in k.arcs if not is_loop(k, arc) and (contract_bridges or not is_bridge(k, arc))), None)
        if arc is None:
            resolved.append(k)
        else:
            stack.append(remove_arc(k, arc, inplace=False))
            stack.append(contract_arc(k, arc, inplace=False))

    return resolved


def tutte(k: Diagram) -> sp.Expr:
    """Return the Tutte polynomial T(x, y) of a planar graph.

    It is given by T(G) = T(G - e) + T(G / e), if the edge e is not a loop or a bridge, and T(G) = xⁱyʲ, if G has only i
    bridges and j loops.

    Args:
        k: Diagram without crossings.

    Raises:
        ValueError: If the diagram has crossings.

    Example:
        >>> import knotpy as kp
        >>> kp.tutte(kp.from_knotpy_notation("a=V(b1 c0) b=V(c1 a0) c=V(a1 b0)"))
        x**2 + x + y
    """
    if not is_planar_graph(k):
        raise ValueError("The Tutte polynomial can only be computed for planar graphs (without crossings).")

    graphs = deletion_contraction(unorient(k) if k.is_oriented() else k, contract_bridges=False)
    return sp.Add(*(_x ** len(bridges(g)) * _y ** len(loops(g)) for g in graphs))
