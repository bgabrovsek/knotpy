"""Canonical form of a diagram, i.e. a unique choice of node names and positions of endpoints."""

from __future__ import annotations

__all__ = ["canonical", "canonical_generator"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import deque
from collections.abc import Callable, Hashable, Iterable, Iterator
from typing import Any

from knotpy.algorithms.degree_sequence import neighbour_sequence
from knotpy.algorithms.disjoint_union import (
    disjoint_union,
    disjoint_union_decomposition,
    number_of_disjoint_components,
)
from knotpy.algorithms.naming import generate_node_names
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram, DiagramCollection, PlanarDiagram


def _starting_endpoints(k: Diagram, node: Hashable) -> list[tuple]:
    """Return the under-endpoints of a crossing or all endpoints of any other node."""
    positions = (0, 2) if isinstance(k.nodes[node], Crossing) else range(k.degree(node))
    return [(node, position) for position in positions]


def _minimal_elements(items: Iterable, key: Callable[[Any], Any]) -> list:
    """Return all items with the minimal value of ``key``."""
    keys = {item: key(item) for item in items}
    minimum = min(keys.values())
    return [item for item, value in keys.items() if value == minimum]


def _ccw_expand_node_names(k: Diagram, endpoint: tuple, node_names: list[str]) -> tuple[dict, dict]:
    """Name the nodes in the order of a breadth-first search, where the endpoints of a node are visited in CCW order.

    Args:
        k: Diagram.
        endpoint: Pair (node, position) where the search starts.
        node_names: New names, in the order in which they are given to the nodes.

    Returns:
        Dictionaries {old name: new name} and {new name: position of the first visited endpoint}.
    """
    relabel = {}
    first_position = {}
    queue = deque([endpoint])

    while queue:
        node, position = queue.popleft()
        if node not in relabel:
            name = node_names[len(relabel)]
            relabel[node] = name
            first_position[name] = position
            degree = k.degree(node)
            queue.extend((node, (position + i) % degree) for i in range(1, degree))

        adjacent = k.nodes[node][position] if k.degree(node) else None
        if adjacent is not None and adjacent.node not in relabel:
            queue.append((adjacent.node, adjacent.position))

    return relabel, first_position


def canonical_generator(diagrams: Iterable[Diagram]) -> Iterator[Diagram]:
    """Yield the canonical forms of diagrams."""
    if not isinstance(diagrams, Iterable):
        raise TypeError("Input must be an iterable.")
    for k in diagrams:
        yield canonical(k)


def canonical(k: Diagram | DiagramCollection | Iterable[Diagram]) -> Diagram | DiagramCollection:
    """Return the canonical form of a diagram.

    Two diagrams have the same canonical form if they differ only by the names of the nodes and the choice of the
    first endpoint at each node. The nodes are named a, b, c, ... in the order of a breadth-first search, where the
    endpoints of a node are visited in CCW order. The search starts at the endpoints of nodes of minimal degree
    (and minimal :func:`neighbour_sequence`), and the minimal diagram obtained in this way is returned. Disjoint
    components are put into canonical form separately and sorted.

    The canonical form may be ambiguous for diagrams with bivalent vertices.

    Args:
        k: Diagram or a collection of diagrams. For a list, tuple or (frozen)set, the same type of collection is
            returned, for any other iterable, a list is returned.

    Raises:
        TypeError: If ``k`` is not a diagram or a collection of diagrams.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_pd_notation("[1,4,2,5], [3,6,4,1], [5,2,6,3]")
        >>> k
        Diagram a → X(b3 b2 c1 c0), b → X(c3 c2 a1 a0), c → X(a3 a2 b1 b0)
        >>> kp.canonical(k)
        Diagram a → X(b3 b2 c3 c2), b → X(c1 c0 a1 a0), c → X(b1 b0 a3 a2)
        >>> kp.canonical(k) == kp.canonical(kp.mirror(kp.knot("3_1")))
        True
    """
    if isinstance(k, (set, frozenset, list, tuple)):
        return type(k)(canonical(diagram) for diagram in k)
    if not isinstance(k, PlanarDiagram):
        if isinstance(k, Iterable):
            return [canonical(diagram) for diagram in k]
        raise TypeError(f"Cannot put a {type(k)} instance into canonical form.")

    if len(k) == 0:
        return k.copy()

    if number_of_disjoint_components(k) > 1:
        result = disjoint_union(*sorted(canonical(component) for component in disjoint_union_decomposition(k)))
        result.attr = dict(k.attr)
        return result

    nodes = _minimal_elements(k.nodes, key=k.degree)
    nodes = _minimal_elements(nodes, key=lambda node: neighbour_sequence(k, node))

    node_names = generate_node_names(len(k))
    best = None
    for node in nodes:
        for endpoint in _starting_endpoints(k, node) or [(node, 0)]:
            relabel, first_position = _ccw_expand_node_names(k, endpoint, node_names)

            candidate = type(k)()
            candidate.attr.update(k.attr)
            candidate._nodes = {
                name: type(k.nodes[old_name])(
                    [type(ep)(relabel[ep.node], ep.position, **ep.attr) for ep in k.nodes[old_name]],
                    degree=k.degree(old_name),
                    **k.nodes[old_name].attr,
                )
                for old_name, name in relabel.items()  # in the order of the new names
            }
            _permute_to_first_positions(candidate, first_position)

            if best is None or candidate < best:
                best = candidate

    return best


def _permute_to_first_positions(k: Diagram, first_position: dict) -> None:
    """Rotate the nodes, so that the first visited endpoint is at the position 0 (or 3 if it is an over-endpoint)."""
    for node, position in first_position.items():
        if isinstance(k.nodes[node], Crossing):
            if position in (1, 2):
                k.permute_node(node, (2, 3, 0, 1))
        elif position != 0:
            degree = k.degree(node)
            k.permute_node(node, [(i - position) % degree for i in range(degree)])
