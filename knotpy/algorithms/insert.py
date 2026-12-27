"""Insert arcs and endpoints. All functions change the diagram in place."""

from __future__ import annotations

__all__ = ["insert_arc", "insert_endpoint", "insert_new_leaf", "insert_loop", "parallelize_arc"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Collection, Hashable
from typing import Any

from knotpy.algorithms.naming import unique_new_node_name
from knotpy.classes.endpoint import Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node import Vertex
from knotpy.classes.planardiagram import Diagram


def _insert_positions(k: Diagram, node: Hashable, position: int, count: int = 1) -> None:
    """Insert empty positions (None) at a node. The endpoints that follow are shifted by ``count`` positions.

    Raises:
        ValueError: If the position is larger than the degree of the node.
    """
    node_inst = k.nodes[node]
    if not 0 <= position <= len(node_inst):
        raise ValueError(f"Cannot insert an endpoint at the position {position} of the node {node}.")

    # collect the endpoints before they are changed, since the node can have loops
    shifted = [(twin, k.twin(twin)) for twin in node_inst[position:] if twin is not None]
    for twin, ep in shifted:
        k.nodes[twin.node][twin.position] = type(ep)(ep.node, ep.position + count, **ep.attr)

    node_inst._inc[position:position] = [None] * count


def _set_arc_from_to(k: Diagram, tail: tuple[Hashable, int], head: tuple[Hashable, int], **attr: Any) -> None:
    """Set an arc, in an oriented diagram, the arc is directed from ``tail`` to ``head``."""
    if k.is_oriented():
        tail, head = OutgoingEndpoint(*tail), IngoingEndpoint(*head)
    else:
        tail, head = tuple(tail), tuple(head)
    k.set_arc((tail, head), **attr)


def insert_arc(k: Diagram, arc: tuple[tuple[Hashable, int], tuple[Hashable, int]], **attr: Any) -> None:
    """Insert a new arc. The endpoints that follow at both nodes are shifted by one position.

    Args:
        k: Diagram, changed in place.
        arc: Pair ((node, position), (node, position)) of the new endpoints. In an oriented diagram, the arc is
            directed from the first to the second one.
        **attr: Attributes of both endpoints.

    Raises:
        ValueError: If a position is larger than the degree of the node or if both endpoints are equal.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
        >>> kp.insert_arc(k, (("a", 1), ("b", 1)))
        >>> k
        Diagram a → V(b0 b1 b2), b → V(a0 a1 a2)
    """
    pairs = [tuple(ep) for ep in arc]
    if pairs[0] == pairs[1]:
        raise ValueError(f"Cannot insert an arc with equal endpoints {pairs[0]}.")

    # start with the smaller position, so that both positions are correct if the arc is a loop
    for node, position in sorted(pairs, key=lambda pair: pair[1]):
        _insert_positions(k, node, position)
    _set_arc_from_to(k, *pairs, **attr)


def insert_loop(k: Diagram, endpoint: Endpoint | tuple[Hashable, int], **attr: Any) -> None:
    """Insert a loop at a vertex, with endpoints at the given position and the position that follows.

    Args:
        k: Diagram, changed in place.
        endpoint: Endpoint or pair (node, position). In an oriented diagram, the loop starts at this position.
        **attr: Attributes of both endpoints.

    Raises:
        ValueError: If the node is not a vertex.
    """
    node, position = endpoint
    if not isinstance(k.nodes[node], Vertex):
        raise ValueError("insert_loop can only be used at a Vertex node.")

    _insert_positions(k, node, position, count=2)
    _set_arc_from_to(k, (node, position), (node, position + 1), **attr)


def insert_endpoint(
    k: Diagram,
    target_endpoint: Endpoint | tuple[Hashable, int],
    adjacent_endpoint: Endpoint | tuple[Hashable, int],
    **attr: Any,
) -> None:
    """Insert an endpoint at a vertex. The endpoints that follow are shifted by one position.

    Only the twin of the new endpoint is set. The diagram is not valid until the twin is also inserted.

    Args:
        k: Diagram, changed in place.
        target_endpoint: Pair (node, position) of the new endpoint.
        adjacent_endpoint: Twin of the new endpoint. In an oriented diagram, it must be oriented.
        **attr: Attributes of the twin.

    Raises:
        ValueError: If the node is not a vertex.
    """
    node, position = target_endpoint
    if not isinstance(k.nodes[node], Vertex):
        raise ValueError("Cannot insert an endpoint at a non-vertex node.")

    _insert_positions(k, node, position)
    k.set_endpoint((node, position), adjacent_endpoint, **attr)


def insert_new_leaf(
    k: Diagram, target_endpoint: Endpoint | tuple[Hashable, int], new_node_name: Hashable | None = None
) -> Hashable:
    """Insert a new leaf, i.e. a vertex of degree 1, and return its name.

    Args:
        k: Diagram, changed in place.
        target_endpoint: Pair (node, position) where the leaf is attached. In an oriented diagram, the new arc
            is directed to the leaf.
        new_node_name: Name of the leaf. If None, a new name is generated.
    """
    if new_node_name is None:
        new_node_name = unique_new_node_name(k)

    node, position = target_endpoint
    _insert_positions(k, node, position)
    k.add_vertex(new_node_name)
    _set_arc_from_to(k, (node, position), (new_node_name, 0))
    return new_node_name


def parallelize_arc(
    k: Diagram, arc: Collection[Endpoint | tuple[Hashable, int]], inplace: bool = True, **attr: Any
) -> Diagram:
    """Insert an arc parallel to an existing arc between two vertices.

    Args:
        k: Diagram.
        arc: Pair of endpoints. The new arc is on the CCW side of the first endpoint. In an oriented diagram, it is
            directed from the first to the second endpoint.
        inplace: If True, change ``k``, otherwise return a copy.
        **attr: Attributes of the new arc.

    Raises:
        NotImplementedError: If the arc is a loop.
        ValueError: If the arc does not connect two vertices.
    """
    if not inplace:
        k = k.copy()

    (node_a, position_a), (node_b, position_b) = arc
    if node_a == node_b:
        raise NotImplementedError("Parallelizing loops is not implemented.")
    if not isinstance(k.nodes[node_a], Vertex) or not isinstance(k.nodes[node_b], Vertex):
        raise ValueError("Can only parallelize arcs between Vertex nodes.")

    insert_arc(k, ((node_a, position_a + 1), (node_b, position_b)), **attr)
    return k
