"""Cycles in graphs."""

from __future__ import annotations

__all__ = ["cycles"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from knotpy.classes.planardiagram import Diagram


def cycles(k: Diagram, n: int) -> set[tuple]:
    """Return all simple cycles of length n, given by tuples of nodes.

    From all rotations and the reverse of a cycle, only the lexicographically smallest tuple is returned. The cycles
    of length 1 are loops, the cycles of length 2 are nodes connected by at least two arcs. Crossings are treated
    as vertices.

    Raises:
        ValueError: If n < 1.

    Example:
        >>> import knotpy as kp
        >>> sorted(cycles(kp.from_knotpy_notation("a=V(b0 b1 c0) b=V(a0 a1 c1) c=V(a2 b2)"), 2))
        [('a', 'b')]
    """
    if n < 1:
        raise ValueError("Length must be at least 1")

    neighbours = {node: [ep.node for ep in k.nodes[node]] for node in k.nodes}
    result = set()

    def extend(path: list) -> None:
        if len(path) == n:
            # for n = 2, two different arcs are needed
            if neighbours[path[-1]].count(path[0]) >= (2 if n == 2 else 1):
                result.add(_min_lex_rotation(tuple(path)))
            return
        for node in set(neighbours[path[-1]]) - set(path):
            extend([*path, node])

    for node in k.nodes:
        extend([node])
    return result


def _min_lex_rotation(cycle: tuple) -> tuple:
    """Return the smallest of all rotations of a cycle and its reverse."""
    return min(c[i:] + c[:i] for c in (cycle, cycle[::-1]) for i in range(len(cycle)))
