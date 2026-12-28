"""Plane graphs with parallel edges and given degrees, obtained by adding edges to simple plane graphs."""

from __future__ import annotations

__all__ = ["generate_maps_with_parallel_edges", "has_degrees", "parse_degrees"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Collection, Iterable, Iterator, Mapping
from itertools import combinations

from .dart_map import DartMap
from .triangulations import Code, _canonical


def parse_degrees(degrees: int | Collection[int] | Mapping[int, int], n: int) -> tuple[set[int], list[int] | None]:
    """Return the set of allowed degrees and, if the number of vertices of each degree is given, the sorted degrees."""
    if isinstance(degrees, Mapping):
        if sum(degrees.values()) != n or any(count < 0 for count in degrees.values()):
            raise ValueError(f"the numbers of vertices in degrees must have the sum {n}")
        sequence = sorted(degree for degree, count in degrees.items() for _ in range(count))
        allowed = set(sequence)
    else:
        sequence = None
        allowed = {degrees} if isinstance(degrees, int) else set(degrees)
    if not allowed or min(allowed) < 1:
        raise ValueError("degrees must be positive")
    return allowed, sequence


def has_degrees(graph: DartMap, allowed: set[int], sequence: list[int] | None) -> bool:
    degrees = sorted(map(len, graph.rotations))
    return allowed.issuperset(degrees) and (sequence is None or degrees == sequence)


def _can_be_completed(graph: DartMap, allowed: set[int], sequence: list[int] | None) -> bool:
    """Return False if it is clear that the degrees cannot be obtained by adding parallel edges."""
    degrees = list(map(len, graph.rotations))
    maximum = max(allowed)
    if max(degrees) > maximum:
        return False
    if sequence is not None and any(degree > final for degree, final in zip(sorted(degrees), sequence)):
        return False
    return all(degree in allowed or any(degrees[neighbor] < maximum for neighbor in graph.neighbors(vertex))
               for vertex, degree in enumerate(degrees))


def _one_edge_extensions(graph: DartMap, maximum: int) -> Iterator[DartMap]:
    """Yield all graphs with one more edge between adjacent vertices.

    The new edge is placed in every face that contains both vertices, in every possible way, so there can be other
    vertices between two parallel edges.
    """
    neighbors = [set(graph.neighbors(vertex)) for vertex in range(graph.order)]
    for face in graph.faces():
        vertices = graph.face_vertices(face)
        for i, j in combinations(range(len(face)), 2):
            u, v = vertices[i], vertices[j]
            if u != v and v in neighbors[u] and graph.degree(u) < maximum and graph.degree(v) < maximum:
                yield graph.add_diagonal(face, i, j, allow_parallel=True)


def generate_maps_with_parallel_edges(
    graphs: Iterable[DartMap], allowed: set[int], sequence: list[int] | None, orientation_preserving: bool
) -> Iterator[DartMap]:
    """Yield all graphs with the given degrees, obtained by adding zero or more parallel edges to simple graphs.

    If we remove the additional parallel edges of a connected graph without loops, we get a connected simple graph with
    the same vertices, so nothing is missed if ``graphs`` are all simple graphs. The simple graph is not unique, so the
    codes of all graphs are stored.
    """
    seen: set[Code] = set()
    for simple_graph in graphs:
        stack = [simple_graph]
        while stack:
            graph = stack.pop()
            if not _can_be_completed(graph, allowed, sequence):
                continue
            code = _canonical(graph, orientation_preserving)
            if code in seen:
                continue
            seen.add(code)
            if has_degrees(graph, allowed, sequence):
                yield graph
            stack.extend(_one_edge_extensions(graph, max(allowed)))
