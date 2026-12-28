"""Simple connected plane graphs by canonical edge deletion."""

from __future__ import annotations

__all__ = ["generate_polytope_maps"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from itertools import combinations
from collections.abc import Iterator

from .dart_map import DartMap
from .multitriangulations import _K3
from .triangulations import Code, _canonical, generate_triangulation_maps

_K2 = DartMap.from_simple_rotations(((1,), (0,)))


def _connected_without(graph: DartMap, removed: frozenset[int]) -> bool:
    remaining = set(range(graph.order)) - removed
    if not remaining:
        return True
    seen = {next(iter(remaining))}
    pending = list(seen)
    for vertex in pending:
        for neighbor in graph.neighbors(vertex):
            if neighbor in remaining and neighbor not in seen:
                seen.add(neighbor)
                pending.append(neighbor)
    return seen == remaining


def _has_connectivity(graph: DartMap, connectivity: int) -> bool:
    if graph.order <= connectivity or min(map(len, graph.rotations)) < connectivity:
        return False
    return all(_connected_without(graph, frozenset(removed))
               for size in range(1, connectivity)
               for removed in combinations(range(graph.order), size))


def _is_bipartite(graph: DartMap) -> bool:
    colors = {0: 0}
    pending = [0]
    for vertex in pending:
        for neighbor in graph.neighbors(vertex):
            if neighbor not in colors:
                colors[neighbor] = 1 - colors[vertex]
                pending.append(neighbor)
            elif colors[neighbor] == colors[vertex]:
                return False
    return True


def _has_canonical_parent(graph: DartMap, parent_code: Code, orientation_preserving: bool) -> bool:
    """Select the least one-edge supermap among all facial insertions."""
    matches = False
    found = False
    for face in graph.faces():
        for i, j in combinations(range(len(face)), 2):
            u, v = graph.origins[face[i]], graph.origins[face[j]]
            if u == v or v in graph.neighbors(u):
                continue
            parent = graph.add_diagonal(face, i, j)
            found = True
            code = _canonical(parent, orientation_preserving)
            if code < parent_code:
                return False
            if code == parent_code:
                matches = True
    if not found:
        raise ValueError("No valid edge insertion for non-maximal plane graph")
    return matches


def generate_polytope_maps(
    vertices: int,
    *,
    connectivity: int = 3,
    min_degree: int = 3,
    max_degree: int | None = None,
    min_edges: int | None = None,
    max_edges: int | None = None,
    max_face_size: int | None = None,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
    bipartite: bool = False,
) -> Iterator[DartMap]:
    """Yield simple embedded graphs satisfying Plantri-style polytope filters."""
    if vertices < 2 or connectivity not in (1, 2, 3, 4) or min_degree not in (1, 2, 3, 4, 5):
        raise ValueError("invalid polytope order, connectivity, or minimum degree")
    if max_degree is not None and max_degree < min_degree:
        raise ValueError("max_degree must be at least min_degree")
    if min_edges is not None and min_edges < vertices - 1:
        raise ValueError("min_edges is below the connected-graph minimum")
    if max_edges is not None and max_edges < (min_edges or 0):
        raise ValueError("edge bounds are inconsistent")
    if max_face_size is not None and max_face_size < 3:
        raise ValueError("max_face_size must be at least three")
    if bipartite and (connectivity >= 4 or min_degree >= 4 or max_face_size == 3):
        raise ValueError("bipartite polytopes exclude connectivity 4, minimum degree 4/5, and face size 3")
    maximum_edges = 1 if vertices == 2 else (2 * vertices - 4 if bipartite else 3 * vertices - 6)
    if vertices * max(min_degree, connectivity) > 2 * maximum_edges:
        raise ValueError("requested minimum degree is impossible at this order")

    def visit(graph: DartMap) -> Iterator[DartMap]:
        degrees = tuple(map(len, graph.rotations))
        if min(degrees) < min_degree or not _has_connectivity(graph, connectivity):
            return
        if max_face_size is not None and any(len(face) > max_face_size for face in graph.faces()):
            return
        if (min_edges is None or graph.size >= min_edges) and (max_edges is None or graph.size <= max_edges) \
                and (max_degree is None or max(degrees) <= max_degree) \
                and (not exact_connectivity or not _has_connectivity(graph, connectivity + 1)) \
                and (not bipartite or _is_bipartite(graph)):
            yield graph
        if graph.size <= max(vertices - 1, min_edges or 0):
            return
        parent_code = _canonical(graph, orientation_preserving)
        seen_children: set[Code] = set()
        for dart in range(0, len(graph.origins), 2):
            if graph.origins[dart] < 0:
                continue
            child = graph.delete_edges(dart)
            if not _connected_without(child, frozenset()):
                continue
            if min(map(len, child.rotations)) < min_degree:
                continue
            code = _canonical(child, orientation_preserving)
            if code not in seen_children:
                seen_children.add(code)
                if _has_canonical_parent(child, parent_code, orientation_preserving):
                    yield from visit(child)

    if vertices == 2:
        seeds = (_K2,)
    elif vertices == 3:
        seeds = (_K3,)
    else:
        seeds = generate_triangulation_maps(vertices, orientation_preserving=orientation_preserving)
    for seed in seeds:
        yield from visit(seed)
