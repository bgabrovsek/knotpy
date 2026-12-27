"""Cables of knots and links."""

from __future__ import annotations

__all__ = ["cable"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from knotpy.algorithms.naming import generate_node_names
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram


def cable(k: Diagram, n: int = 2) -> Diagram:
    """Return the n-cable of a diagram, i.e. replace every arc by n parallel arcs.

    Every crossing becomes an n × n grid of crossings and every bivalent vertex becomes n bivalent vertices.
    The arcs are parallel in the plane (blackboard framing), the attribute ``framing`` is ignored.

    Args:
        k: Diagram with crossings and bivalent vertices.
        n: Number of parallel arcs.

    Raises:
        ValueError: If n < 1 or if the diagram has a vertex of degree other than 2.

    Example:
        >>> import knotpy as kp
        >>> k = kp.cable(kp.knot("3_1"), 2)
        >>> k.number_of_crossings, kp.number_of_link_components(k)
        (12, 2)
    """
    if n < 1:
        raise ValueError("The number of parallel arcs must be positive.")
    if any(k.degree(v) != 2 for v in k.vertices):
        raise ValueError("Cannot compute the cable of a diagram with vertices of degree other than 2.")

    result = type(k)(**{key: value for key, value in k.attr.items() if key not in ("name", "framing")})
    names = iter(generate_node_names(n * n * len(k)))
    boundary = {}  # maps an endpoint (node, position) of k to the n endpoints that replace it, in CCW order

    for node, inst in k.nodes.items():
        if isinstance(inst, (Crossing, VirtualCrossing)):
            # the crossing in column i and row j, the positions 0, 1, 2, 3 point down, right, up, left
            grid = {(i, j): next(names) for i in range(n) for j in range(n)}
            for name in grid.values():
                result.add_node(name, create_using=type(inst), **inst.attr)
            for i in range(n):
                for j in range(n):
                    if j + 1 < n:
                        _set_parallel_arc(result, k, (node, 2), (grid[i, j], 2), (grid[i, j + 1], 0))
                    if i + 1 < n:
                        _set_parallel_arc(result, k, (node, 1), (grid[i, j], 1), (grid[i + 1, j], 3))
            boundary[node, 0] = [(grid[i, 0], 0) for i in range(n)]
            boundary[node, 1] = [(grid[n - 1, j], 1) for j in range(n)]
            boundary[node, 2] = [(grid[i, n - 1], 2) for i in reversed(range(n))]
            boundary[node, 3] = [(grid[0, j], 3) for j in reversed(range(n))]
        else:
            vertices = [next(names) for _ in range(n)]
            for name in vertices:
                result.add_node(name, create_using=type(inst), degree=2, **inst.attr)
            boundary[node, 0] = [(name, 0) for name in vertices]
            boundary[node, 1] = [(name, 1) for name in reversed(vertices)]

    for ep in k.endpoints:
        twin = k.twin(ep)
        for a, b in zip(boundary[ep.node, ep.position], reversed(boundary[twin.node, twin.position])):
            result.set_endpoint(a, b, create_using=type(twin), **twin.attr)

    return result


def _set_parallel_arc(result: Diagram, k: Diagram, pair: tuple, a: tuple, b: tuple) -> None:
    """Connect a and b by an arc with the types and attributes of the arc of ``k`` at the endpoint ``pair``."""
    ep, twin = k.endpoints[pair], k.nodes[pair[0]][pair[1]]
    result.set_endpoint(a, b, create_using=type(twin), **twin.attr)
    result.set_endpoint(b, a, create_using=type(ep), **ep.attr)
