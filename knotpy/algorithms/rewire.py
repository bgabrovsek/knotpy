"""Move endpoints of a diagram to other positions. All functions change the diagram in place."""

from __future__ import annotations

__all__ = ["pull_and_plug_endpoint", "replug_endpoint", "swap_endpoints", "permute_node"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from collections.abc import Hashable, Sequence

from knotpy.algorithms.insert import _insert_positions
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Vertex
from knotpy.classes.planardiagram import Diagram


def _moved(ep: Endpoint, node: Hashable, position: int) -> Endpoint:
    """Return the endpoint with the same type and attributes at another position."""
    return type(ep)(node, position, **ep.attr)


def pull_and_plug_endpoint(
    k: Diagram,
    source_endpoint: Endpoint | tuple[Hashable, int],
    destination_endpoint: Endpoint | tuple[Hashable, int],
) -> None:
    """Remove an endpoint from a vertex and insert it at a position of a vertex.

    The endpoints that follow the source are shifted back by one position, and the endpoints at and after the
    destination are shifted forward by one position.

    Args:
        k: Diagram, changed in place.
        source_endpoint: Endpoint or pair (node, position) to move.
        destination_endpoint: Endpoint or pair (node, position), the new position (before the source is removed).

    Raises:
        ValueError: If one of the nodes is not a vertex.
    """
    source_node, source_position = source_endpoint
    node, position = destination_endpoint
    if not isinstance(k.nodes[source_node], Vertex) or not isinstance(k.nodes[node], Vertex):
        raise ValueError("Can only move endpoints between vertices.")

    _insert_positions(k, node, position)
    if source_node == node and source_position >= position:
        source_position += 1
    replug_endpoint(k, (source_node, source_position), (node, position))


def replug_endpoint(
    k: Diagram,
    source_endpoint: Endpoint | tuple[Hashable, int],
    destination_endpoint: Endpoint | tuple[Hashable, int],
) -> None:
    """Remove an endpoint from a node and put it in the place of another endpoint, which is overwritten.

    Args:
        k: Diagram, changed in place.
        source_endpoint: Endpoint or pair (node, position) to move.
        destination_endpoint: Endpoint or pair (node, position), usually an empty position.

    Raises:
        ValueError: If the source is an endpoint of a crossing, since a crossing must have degree 4.
    """
    source_node, source_position = source_endpoint
    if not isinstance(k.nodes[source_node], Vertex):
        raise ValueError("Cannot unplug endpoint from crossing (this would yield a 3-valent crossing).")

    ep = k.endpoints[source_node, source_position]
    k.set_arc((_moved(ep, *destination_endpoint), k.twin(ep)))
    k.nodes[source_node][source_position] = None
    k.remove_endpoint((source_node, source_position))


def swap_endpoints(
    k: Diagram, ep1: Endpoint | tuple[Hashable, int], ep2: Endpoint | tuple[Hashable, int]
) -> None:
    """Swap the positions of two endpoints. If they are the endpoints of the same arc, nothing changes."""
    ep1, ep2 = k.endpoints[tuple(ep1)], k.endpoints[tuple(ep2)]
    twin1, twin2 = k.twin(ep1), k.twin(ep2)
    if tuple(twin1) == tuple(ep2) or tuple(ep1) == tuple(ep2):
        return
    k.set_arc((_moved(ep1, *ep2), twin1))
    k.set_arc((_moved(ep2, *ep1), twin2))


def permute_node(k: Diagram, node: Hashable, permutation: dict[int, int] | Sequence[int]) -> None:
    """Permute the endpoints of a node, see :meth:`PlanarDiagram.permute_node`."""
    k.permute_node(node, permutation)
