"""Subdivide arcs by bivalent vertices or crossings."""

from __future__ import annotations

__all__ = ["subdivide_arc", "subdivide_endpoint", "subdivide_endpoint_by_crossing", "subdivide_arcs_around_node"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from collections.abc import Collection, Hashable
from typing import Any

from knotpy.algorithms.naming import unique_new_node_name
from knotpy.classes.endpoint import Endpoint, IngoingEndpoint
from knotpy.classes.node import Vertex
from knotpy.classes.planardiagram import Diagram


def _ordered_arc(k: Diagram, arc: Collection[Endpoint | tuple[Hashable, int]]) -> tuple[Endpoint, Endpoint]:
    """Return the endpoints of an arc in a fixed order.

    The order of a pair is kept. The endpoints of a (frozen)set are sorted by nodes and positions, in an oriented
    diagram, the outgoing endpoint is the first one.
    """
    endpoints = [k.endpoint_from_pair(ep) for ep in arc]
    if isinstance(arc, (set, frozenset)):
        endpoints.sort(key=lambda ep: (type(ep) is IngoingEndpoint, type(ep.node).__name__, ep.node, ep.position))
    ep1, ep2 = endpoints
    return ep1, ep2


def subdivide_arc(
    k: Diagram,
    arc: Collection[Endpoint | tuple[Hashable, int]],
    new_node_name: Hashable | None = None,
    **attr: Any,
) -> Hashable:
    """Subdivide an arc by a new bivalent vertex and return the name of the vertex.

    Args:
        k: Diagram, changed in place.
        arc: Two endpoints. If they are given as a list or tuple, the first one is adjacent to the position 0 of the
            new vertex and the second one to the position 1.
        new_node_name: Name of the vertex. If None, a new name is generated.
        **attr: Attributes added to the endpoints of both new arcs.
    """
    ep1, ep2 = _ordered_arc(k, arc)
    if new_node_name is None:
        new_node_name = unique_new_node_name(k)

    k.add_node(node_for_adding=new_node_name, create_using=Vertex, degree=2)
    k.set_arc((ep1, type(ep2)(new_node_name, 0, **ep2.attr)), **attr)
    k.set_arc((ep2, type(ep1)(new_node_name, 1, **ep1.attr)), **attr)
    return new_node_name


def subdivide_endpoint(k: Diagram, endpoint: Endpoint | tuple[Hashable, int], **attr: Any) -> Hashable:
    """Subdivide the arc at an endpoint by a new bivalent vertex and return the name of the vertex.

    The endpoint is adjacent to the position 0 of the new vertex and its twin to the position 1.

    Args:
        k: Diagram, changed in place.
        endpoint: Endpoint or pair (node, position).
        **attr: Attributes added to the endpoints of both new arcs.
    """
    return subdivide_arc(k, (endpoint, k.twin(endpoint)), **attr)


def subdivide_endpoint_by_crossing(
    k: Diagram, endpoint: Endpoint | tuple[Hashable, int], crossing_position: int, **attr: Any
) -> Hashable:
    """Insert a new crossing on the arc at an endpoint and return the name of the crossing.

    The diagram is not valid until the other two endpoints of the crossing are set.

    Args:
        k: Diagram, changed in place.
        endpoint: Endpoint or pair (node, position).
        crossing_position: Position (modulo 4) at the crossing that is adjacent to the endpoint. The twin of the
            endpoint is adjacent to the opposite position. If even, the arc goes under.
        **attr: Attributes of the crossing.
    """
    ep = k.endpoint_from_pair(endpoint)
    twin = k.twin(ep)
    crossing = unique_new_node_name(k)
    k.add_crossing(crossing, **attr)
    k.set_arc((ep, type(twin)(crossing, crossing_position % 4, **twin.attr)))
    k.set_arc((twin, type(ep)(crossing, (crossing_position + 2) % 4, **ep.attr)))
    return crossing


def subdivide_arcs_around_node(k: Diagram, node: Hashable) -> list[Hashable]:
    """Subdivide the arc at every endpoint of a node by a bivalent vertex and return the names of the vertices.

    A loop is subdivided by two vertices.
    """
    return [subdivide_endpoint(k, endpoint=ep) for ep in list(k.nodes[node])]
