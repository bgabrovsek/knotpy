"""Basic properties and parts of diagrams: types of diagrams, edges, leaves, loops, kinks, and bridges."""

from __future__ import annotations

__all__ = [
    "is_unlink", "is_unknot", "number_of_unknots", "is_knot", "is_link",
    "is_planar_graph", "is_empty_diagram",
    "is_knotoid", "is_linkoid", "is_knot_like_knotoid",
    "is_leaf", "leafs", "adjacent_leafs",
    "is_loop", "loops",
    "is_kink", "kinks", "kink_region_iterator",
    "bridges", "is_bridge",
    "edges", "overstrands", "path_from_endpoint",
    "is_adjacent", "is_incident", "open_arc",
    "is_bonded_knot", "is_theta_curve", "is_handcuff",
]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from collections.abc import Collection, Hashable, Iterator
from itertools import combinations
from typing import Any

from knotpy.algorithms.components_link import number_of_link_components
from knotpy.algorithms.cut_set import _is_arc_cut_set
from knotpy.algorithms.naming import multiple_unique_new_node_names
from knotpy.algorithms.subdivide import _ordered_arc
from knotpy.classes.endpoint import Arc, Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node import Crossing, Vertex, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.utils.disjoint_union_set import DisjointSetUnion

# Types of diagrams


def _is_vertex_an_unknot(k: Diagram, node: Hashable) -> bool:
    """Return True if the node is a bivalent vertex with a loop."""
    return isinstance(k.nodes[node], Vertex) and k.degree(node) == 2 and k.nodes[node][0].node == node


def is_empty_diagram(k: Diagram) -> bool:
    """Return True if the diagram has no nodes."""
    return len(k) == 0


def is_unlink(k: Diagram) -> bool:
    """Return True if the diagram consists only of unknots (bivalent vertices with a loop) or is empty."""
    return all(_is_vertex_an_unknot(k, node) for node in k.nodes)


def is_unknot(k: Diagram) -> bool:
    """Return True if the diagram is a single bivalent vertex with a loop.

    This is a property of the diagram, a diagram of the unknot with crossings must first be simplified.
    """
    return len(k) == 1 and is_unlink(k)


def number_of_unknots(k: Diagram) -> int:
    """Return the number of disjoint unknots (bivalent vertices with a loop)."""
    return sum(_is_vertex_an_unknot(k, v) for v in k.vertices)


def is_knot(k: Diagram) -> bool:
    """Return True if the diagram is a link (see :func:`is_link`) with one component."""
    return is_link(k) and number_of_link_components(k) == 1


def is_link(k: Diagram) -> bool:
    """Return True if all nodes are crossings or unknots (bivalent vertices with a loop)."""
    return all(isinstance(k.nodes[node], Crossing) or _is_vertex_an_unknot(k, node) for node in k.nodes)


def is_planar_graph(k: Diagram) -> bool:
    """Return True if all nodes are vertices, i.e. there are no crossings."""
    return all(isinstance(inst, Vertex) for inst in k.nodes.values())


def is_knotoid(k: Diagram) -> bool:
    """Return True if the diagram is a (multi-)knotoid, i.e. it has two leaves and all other nodes are crossings.

    Closed components are allowed.
    """
    return is_linkoid(k) and len(k.vertices) == 2


def is_linkoid(k: Diagram) -> bool:
    """Return True if the diagram has an even number of leaves and all other nodes are crossings."""
    return (
        len(k.vertices) % 2 == 0
        and len(k.vertices) + len(k.crossings) == len(k)
        and all(k.degree(v) == 1 for v in k.vertices)
    )


def is_knot_like_knotoid(k: Diagram) -> bool:
    """Return True if the diagram is a knotoid with both leaves in the same region (a knot-type knotoid)."""
    return is_knotoid(k) and any({ep.node for ep in face}.issuperset(k.vertices) for face in k.faces)


def is_bonded_knot(k: Diagram) -> bool:
    """Return True if all vertices are trivalent and bonds can be chosen, i.e. edges that cover every vertex once.

    A diagram without vertices is a bonded knot without bonds.
    """
    if any(k.degree(v) != 3 for v in k.vertices) or len(k.vertices) % 2 != 0:
        return False
    vertices = set(k.vertices)
    k_edges = [edge for edge in edges(k) if edge[0].node in vertices]
    return any(
        {edge[i].node for edge in bonds for i in (0, -1)} == vertices
        for bonds in combinations(k_edges, len(vertices) // 2)
    )


def _trivalent_graph_type(k: Diagram) -> str | None:
    """Return "theta" or "handcuff", or None if the diagram is neither of them. Bivalent vertices are ignored."""
    vertices = [v for v in k.vertices if k.degree(v) != 2]
    if len(vertices) != 2 or any(k.degree(v) != 3 for v in vertices):
        return None

    u, v = vertices
    paths = {
        node: [path_from_endpoint(k, ep, join_bivalent_vertices=True) for ep in k.endpoints[node]] for node in vertices
    }

    # there are no other closed components
    if len({ep for node in vertices for path in paths[node] for ep in path}) != len(k.endpoints):
        return None

    number_of_connecting_edges = sum(path[-1].node == v for path in paths[u])
    return {3: "theta", 1: "handcuff"}.get(number_of_connecting_edges)


def is_theta_curve(k: Diagram) -> bool:
    """Return True if the diagram is a theta curve, i.e. two trivalent vertices connected by three edges."""
    return _trivalent_graph_type(k) == "theta"


def is_handcuff(k: Diagram) -> bool:
    """Return True if the diagram is a handcuff link, i.e. two trivalent vertices with loops, connected by an edge."""
    return _trivalent_graph_type(k) == "handcuff"


# Leaves, loops, and kinks


def is_leaf(k: Diagram, node: Hashable) -> bool:
    """Return True if the node is a vertex of degree 1."""
    return isinstance(k.nodes[node], Vertex) and k.degree(node) == 1


def leafs(k: Diagram) -> set[Hashable]:
    """Return the vertices of degree 1."""
    return {v for v in k.vertices if k.degree(v) == 1}


def adjacent_leafs(k: Diagram, node: Hashable) -> set[Hashable]:
    """Return the leaves that are adjacent to a node."""
    return {ep.node for ep in k.nodes[node] if is_leaf(k, ep.node)}


def is_loop(k: Diagram, arc_or_endpoint: Arc | Endpoint) -> bool:
    """Return True if the arc, or the arc at the endpoint, is a loop, i.e. both of its endpoints are at the same vertex.

    An arc that connects a crossing with itself is not a loop, see :func:`is_kink`.
    """
    if isinstance(arc_or_endpoint, Endpoint):
        ep1, ep2 = arc_or_endpoint, k.twin(arc_or_endpoint)
    else:
        ep1, ep2 = arc_or_endpoint
    return ep1.node == ep2.node and isinstance(k.nodes[ep1.node], Vertex)


def loops(k: Diagram) -> list[Arc]:
    """Return all arcs that are loops."""
    return [arc for arc in k.arcs if is_loop(k, arc)]


def is_kink(k: Diagram, endpoint: Endpoint) -> bool:
    """Return True if the endpoint is a face of length 1 at a crossing, i.e. a Reidemeister 1 move can be made.

    The crossing can be classical or virtual.
    The twin of such an endpoint is the previous endpoint (in the CCW order) of the crossing.
    """
    node, position = endpoint
    inst = k.nodes[node]
    return isinstance(inst, (Crossing, VirtualCrossing)) and tuple(inst[(position - 1) % 4]) == (node, position)


def kinks(k: Diagram, crossing: Hashable | None = None) -> set[Endpoint]:
    """Return the endpoints that are kinks, see :func:`is_kink`. If a crossing is given, only the ones at the crossing.

    Raises:
        ValueError: If the given node is not a crossing.
    """
    if crossing is not None and not isinstance(k.nodes[crossing], (Crossing, VirtualCrossing)):
        raise ValueError(f"The node {crossing} is not a crossing")
    endpoints = k.endpoints if crossing is None else k.endpoints[crossing]
    return {ep for ep in endpoints if is_kink(k, ep)}


def kink_region_iterator(k: Diagram, of_node: Hashable | None = None) -> Iterator[list[Endpoint]]:
    """Iterate over the faces of length 1 at crossings, or only at the crossing ``of_node``.

    A face is given by a list with one endpoint.
    """
    for node in (*k.crossings, *k.virtual_crossings) if of_node is None else (of_node,):
        yield from ([ep] for ep in k.nodes[node] if ep.node == node and is_kink(k, ep))


# Bridges


def bridges(k: Diagram) -> set[Arc]:
    """Return the bridges, i.e. the arcs whose removal disconnects a component of the diagram.

    An arc is a bridge if both of its endpoints lie on the same face.
    """
    face_of_endpoint = {ep: i for i, face in enumerate(k.faces) for ep in face}
    return {arc for arc in k.arcs if len({face_of_endpoint[ep] for ep in arc}) == 1}


def is_bridge(k: Diagram, arc_or_endpoint: Arc | Endpoint) -> bool:
    """Return True if the arc, or the arc at the endpoint, is a bridge, see :func:`bridges`.

    Raises:
        TypeError: If the argument is not an endpoint or an arc.
    """
    if isinstance(arc_or_endpoint, Endpoint):
        arc = k.arcs[arc_or_endpoint]
    elif isinstance(arc_or_endpoint, (set, frozenset, tuple, list)):
        arc = frozenset(arc_or_endpoint)
    else:
        raise TypeError("arc_or_endpoint must be an Endpoint or an arc (set/tuple/list of two Endpoints).")
    return _is_arc_cut_set(k, (arc,))


# Edges and strands


def path_from_endpoint(k: Diagram, endpoint: Endpoint, join_bivalent_vertices: bool = False) -> list[Endpoint]:
    """Return the path that starts at an endpoint and passes through crossings to the opposite endpoints.

    The path ends at the first vertex or when it returns to the starting endpoint.

    Args:
        k: Diagram.
        endpoint: Starting endpoint.
        join_bivalent_vertices: If True, the path also passes through bivalent vertices.

    Returns:
        List of endpoints, where every two consecutive endpoints at even and odd indices form an arc.

    Raises:
        TypeError: If ``endpoint`` is not an instance of ``Endpoint``.
    """
    if not isinstance(endpoint, Endpoint):
        raise TypeError(f"Endpoint {endpoint} should be of type Endpoint")

    path = []
    ep = k.endpoints[tuple(endpoint)]
    while True:
        twin = k.twin(ep)
        path += [ep, twin]
        inst = k.nodes[twin.node]
        if isinstance(inst, (Crossing, VirtualCrossing)):
            opposite_position = (twin.position + 2) % 4
        elif join_bivalent_vertices and len(inst) == 2:
            opposite_position = 1 - twin.position
        else:
            return path
        if (twin.node, opposite_position) == tuple(endpoint):
            return path
        ep = k.endpoints[twin.node, opposite_position]


def edges(k: Diagram, join_bivalent_vertices: bool = False, **endpoint_attributes: Any) -> list[list[Endpoint]]:
    """Return the edges of a graph, i.e. the paths between vertices, and the closed components.

    An edge is given by a list of endpoints, see :func:`path_from_endpoint`. An edge between two vertices starts and
    ends at a vertex. In an oriented diagram, an edge is listed against its orientation, i.e. it starts with an ingoing
    endpoint. The order of the edges and their starting endpoints do not depend on the run of the program.

    Args:
        k: Diagram.
        join_bivalent_vertices: If True, bivalent vertices are not treated as ends of edges.
        **endpoint_attributes: If given, return only the edges whose endpoints all have these attributes,
            e.g. ``color="red"``.

    Example:
        >>> import knotpy as kp
        >>> kp.edges(kp.from_knotpy_notation("a=V(b0 b1 b2) b=V(a0 a1 a2)"))
        [[a0, b0], [a1, b1], [a2, b2]]
    """

    def is_vertex(node: Hashable) -> bool:
        return isinstance(k.nodes[node], Vertex) and not (join_bivalent_vertices and k.degree(node) == 2)

    # first the edges that start at vertices, then the closed components
    order = {IngoingEndpoint: 0, OutgoingEndpoint: 1, Endpoint: 0}
    vertex_endpoints = sorted((ep for v in k.vertices if is_vertex(v) for ep in k.endpoints[v]),
                              key=lambda ep: order[type(ep)])
    other_endpoints = sorted((ep for ep in k.endpoints if not is_vertex(ep.node)),
                             key=lambda ep: (order[type(ep)], type(ep.node).__name__, ep.node, ep.position))

    result = []
    visited = set()
    for ep in vertex_endpoints + other_endpoints:
        if ep in visited:
            continue
        path = path_from_endpoint(k, ep, join_bivalent_vertices=join_bivalent_vertices)
        visited.update(path)
        if all(key in ep.attr and ep.attr[key] == value for ep in path for key, value in endpoint_attributes.items()):
            result.append(path)
    return result


def overstrands(k: Diagram) -> list[set[Endpoint]]:
    """Return the overstrands, i.e. the parts of the diagram between two consecutive undercrossings (or vertices).

    An overstrand is given by the set of its endpoints. The overstrands are the generators of the Wirtinger
    presentation.
    """
    dsu = DisjointSetUnion(k.endpoints)
    for node, inst in k.nodes.items():
        if isinstance(inst, (Crossing, VirtualCrossing)):
            endpoints = k.endpoints[node]
            dsu[endpoints[1]] = endpoints[3]
            if isinstance(inst, VirtualCrossing):
                dsu[endpoints[0]] = endpoints[2]
    for ep1, ep2 in k.arcs:
        dsu[ep1] = ep2
    return dsu.classes()


def open_arc(k: Diagram, arc: Collection[Endpoint], inplace: bool = False) -> Diagram:
    """Cut an arc. Both of its ends become leaves, e.g. a knot becomes a knotoid.

    If ``inplace`` is True, change ``k``, otherwise return a copy.
    """
    if not inplace:
        k = k.copy()
    ep1, ep2 = _ordered_arc(k, arc)
    leaf2, leaf1 = multiple_unique_new_node_names(k, 2)
    k.add_vertices_from((leaf2, leaf1), degree=1)
    k.set_arc((ep1, type(ep2)(leaf1, 0, **ep2.attr)))
    k.set_arc((ep2, type(ep1)(leaf2, 0, **ep1.attr)))
    return k


# Adjacency


def is_adjacent(k: Diagram, obj1: Hashable | Endpoint | Arc, obj2: Hashable | Endpoint | Arc) -> bool:
    """Return True if two objects of the same type are adjacent.

    Nodes are adjacent if they are connected by an arc, endpoints are adjacent if they are at the same node, and arcs
    are adjacent if they have a common node.
    """
    if obj1 in k.nodes and obj2 in k.nodes:
        return any(ep.node == obj2 for ep in k.nodes[obj1])
    if obj1 in k.endpoints and obj2 in k.endpoints:
        return obj1.node == obj2.node
    if obj1 in k.arcs and obj2 in k.arcs:
        return not {ep.node for ep in obj1}.isdisjoint(ep.node for ep in obj2)
    return False


def is_incident(k: Diagram, obj1: Hashable | Endpoint | Arc, obj2: Hashable | Endpoint | Arc) -> bool:
    """Return True if one object lies on the other, i.e. a node on an arc, an endpoint at a node or on an arc."""
    if obj1 in k.arcs:
        obj1, obj2 = obj2, obj1
    if obj2 in k.arcs:
        return any(obj1 in (ep, ep.node) for ep in obj2)
    if obj1 in k.endpoints:
        obj1, obj2 = obj2, obj1
    return obj1 in k.nodes and obj2 in k.endpoints and obj2.node == obj1
