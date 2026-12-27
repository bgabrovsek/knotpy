"""Closures of knotoids, i.e. of diagrams with two open ends."""

from __future__ import annotations

__all__ = ["closure", "open_end_distance"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from collections import deque
from collections.abc import Hashable

from knotpy.algorithms.duality import dual_planar_diagram
from knotpy.algorithms.naming import unique_new_node_name
from knotpy.algorithms.remove import remove_bivalent_vertex
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.planardiagram import Diagram


def _bfs_shortest_path(graph: Diagram, start: Hashable, goal: Hashable) -> list | None:
    """Return the nodes of a shortest path between two nodes, or None if there is no path."""
    queue = deque([[start]])
    visited = {start}
    while queue:
        path = queue.popleft()
        if path[-1] == goal:
            return path
        for ep in graph.nodes[path[-1]]:
            if ep.node not in visited:
                visited.add(ep.node)
                queue.append([*path, ep.node])
    return None


def _shortest_path_between_ends(k: Diagram) -> tuple[Hashable, Hashable, list[tuple[Endpoint, Endpoint]]]:
    """Return the two leaves A and B, and the arcs crossed by a shortest path from A to B.

    An arc is given by the pair of its endpoints, the first one belongs to the face that the path leaves.
    """
    leafs = [v for v in k.vertices if k.degree(v) == 1]
    if len(leafs) != 2:
        raise ValueError("Can only close a diagram with exactly two leaves.")

    dual = dual_planar_diagram(k)
    face_a, face_b = (next(face for face in dual.nodes if k.endpoints[leaf, 0] in face) for leaf in leafs)
    if (path := _bfs_shortest_path(dual, face_a, face_b)) is None:
        raise ValueError("The two leaves are not in the same component.")

    arcs = []
    for face, next_face in zip(path, path[1:]):
        ep = next(ep for ep in face[1:] + face[:1] if k.twin(ep) in next_face)
        arcs.append((ep, k.twin(ep)))
    return *leafs, arcs


def open_end_distance(k: Diagram) -> int:
    """Return the minimal number of arcs crossed by a path between the two open ends.

    The distance is 0 if the ends lie in the same region. In this case, the knotoid is of knot-type.

    Raises:
        ValueError: If the diagram does not have exactly two leaves.
    """
    return len(_shortest_path_between_ends(k)[2])


def _close(k: Diagram, strands: tuple[bool, ...]) -> Diagram:
    """Connect the two leaves by parallel strands, True is an overpass and False an underpass.

    The leaves become vertices of degree ``len(strands) + 1``.
    """
    start, end, arcs = _shortest_path_between_ends(k)
    k = k.copy()

    # in an oriented diagram, the strands leave the leaf at which the knotoid ends
    outgoing = type(k.endpoints[start, 0]).reverse_type()
    ingoing = outgoing.reverse_type()

    open_ends = [outgoing(start, i + 1) for i in range(len(strands))]
    for ep, twin in arcs:
        open_arc_end = twin  # the arc is subdivided from twin to ep
        for i, over in enumerate(strands):
            crossing = unique_new_node_name(k)
            k.add_crossing(crossing)
            position = 1 if over else 0  # the strand enters here and leaves at the opposite position
            k.set_arc((open_ends[i], ingoing(crossing, position)))
            k.set_arc((open_arc_end, type(ep)(crossing, position + 1, **ep.attr)))
            open_ends[i] = outgoing(crossing, position + 2)
            open_arc_end = type(twin)(crossing, (position + 3) % 4, **twin.attr)
        k.set_arc((open_arc_end, ep))

    for i, open_end in enumerate(open_ends):
        k.set_arc((open_end, ingoing(end, len(strands) - i)))

    if len(strands) == 1:
        remove_bivalent_vertex(k, start)
        remove_bivalent_vertex(k, end)
    return k


def closure(k: Diagram, over: bool = False, under: bool = False) -> Diagram:
    """Close a knotoid, i.e. connect its two open ends by a path with the minimal number of crossings.

    If both ``over`` and ``under`` are True, the ends are connected by both an overpass and an underpass, and the
    result is a theta curve.

    Args:
        k: Diagram with exactly two leaves (vertices of degree 1).
        over: If True, the path goes over the other arcs.
        under: If True, the path goes under the other arcs.

    Raises:
        ValueError: If neither ``over`` nor ``under`` is True, or if the diagram does not have exactly two leaves.

    Example:
        >>> import knotpy as kp
        >>> k = kp.knot("3_1")
        >>> knotoid = kp.open_arc(k, k.arcs["a", 0])
        >>> kp.canonical(kp.closure(knotoid, under=True)) == k
        True
    """
    if not over and not under:
        raise ValueError("Select at least one closure type: over=True or under=True.")
    return _close(k, strands=(True,) * over + (False,) * under)
