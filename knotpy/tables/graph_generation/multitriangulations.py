"""Edge-flip generation of 2-connected triangulations with double edges."""

from __future__ import annotations

__all__ = ["generate_two_connected_maps"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import Counter
from collections.abc import Iterator

from .dart_map import DartMap
from .triangulations import Code, _canonical, _faces, _simple_face, generate_triangulation_maps

_K3 = DartMap.from_simple_rotations(((1, 2), (0, 2), (0, 1)))


def _multiplicities(graph: DartMap) -> Counter[tuple[int, int]]:
    counts: Counter[tuple[int, int]] = Counter()
    for dart in range(0, len(graph.origins), 2):
        u = graph.origins[dart]
        if u >= 0:
            v = graph.head(dart)
            counts[min(u, v), max(u, v)] += 1
    return counts


def _excess_edges(graph: DartMap) -> int:
    return sum(count - 1 for count in _multiplicities(graph).values())


def _flip(graph: DartMap, dart: int, *, create_parallel: bool, min_degree: int = 3) -> DartMap | None:
    """Replace one diagonal of two triangular faces by the other."""
    u = graph.origins[dart]
    if u < 0:
        return None
    v = graph.head(dart)
    if u == v or graph.degree(u) <= min_degree or graph.degree(v) <= min_degree:
        return None
    at_v = graph.rotations[v]
    at_u = graph.rotations[u]
    opposite1 = graph.head(at_v[(at_v.index(dart ^ 1) + 1) % len(at_v)])
    opposite2 = graph.head(at_u[(at_u.index(dart) + 1) % len(at_u)])
    if len({u, v, opposite1, opposite2}) != 4:
        return None
    adjacent = opposite2 in graph.neighbors(opposite1)
    if adjacent != create_parallel:
        return None
    reduced = graph.delete_edges(dart)
    for face in _faces(reduced):
        if not _simple_face(reduced, face, 4):
            continue
        corners = reduced.face_vertices(face)
        if opposite1 not in corners or opposite2 not in corners:
            continue
        i, j = corners.index(opposite1), corners.index(opposite2)
        if (i - j) % 4 == 2:
            return reduced.add_diagonal(face, i, j, allow_parallel=create_parallel)
    return None


def _has_canonical_parent(graph: DartMap, parent_code: Code, orientation_preserving: bool, min_degree: int) -> bool:
    rank = _excess_edges(graph)
    counts = _multiplicities(graph)
    matches = False
    found = False
    for dart in range(0, len(graph.origins), 2):
        u = graph.origins[dart]
        if u < 0:
            continue
        v = graph.head(dart)
        if counts[min(u, v), max(u, v)] < 2:
            continue
        parent = _flip(graph, dart, create_parallel=False, min_degree=min_degree)
        if parent is None or min(map(len, parent.rotations)) < min_degree or _excess_edges(parent) != rank - 1:
            continue
        found = True
        code = _canonical(parent, orientation_preserving)
        if code < parent_code:
            return False
        if code == parent_code:
            matches = True
    if not found:
        raise ValueError("No valid double-edge reduction")
    return matches


def generate_two_connected_maps(
    vertices: int,
    *,
    max_degree: int | None = None,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
    min_degree: int = 3,
) -> Iterator[DartMap]:
    """Yield 2-connected triangulations of minimum degree at least two or three."""
    if min_degree not in (2, 3):
        raise ValueError("2-connected triangulations require min_degree=2 or 3")
    if max_degree is not None and (not isinstance(max_degree, int) or max_degree < min_degree):
        raise ValueError("invalid maximum degree")
    if vertices == 3:
        if min_degree == 2 and not exact_connectivity and (max_degree is None or max_degree >= 2):
            yield _K3
        return

    def visit(graph: DartMap) -> Iterator[DartMap]:
        rank = _excess_edges(graph)
        if (not exact_connectivity or rank > 0) \
                and (max_degree is None or max(map(len, graph.rotations)) <= max_degree):
            yield graph
        counts = _multiplicities(graph)
        parent_code = _canonical(graph, orientation_preserving)
        seen_children: set[Code] = set()
        for dart in range(0, len(graph.origins), 2):
            u = graph.origins[dart]
            if u < 0:
                continue
            v = graph.head(dart)
            if counts[min(u, v), max(u, v)] != 1:
                continue
            child = _flip(graph, dart, create_parallel=True, min_degree=min_degree)
            if child is None or _excess_edges(child) != rank + 1:
                continue
            code = _canonical(child, orientation_preserving)
            if code not in seen_children:
                seen_children.add(code)
                if _has_canonical_parent(child, parent_code, orientation_preserving, min_degree):
                    yield from visit(child)

    for base in generate_triangulation_maps(vertices, orientation_preserving=orientation_preserving):
        yield from visit(base)
