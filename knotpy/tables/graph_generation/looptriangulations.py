"""Loop-creating flips for 1-connected plane triangulations."""

from __future__ import annotations

__all__ = ["generate_one_connected_maps"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import defaultdict
from itertools import combinations
from collections.abc import Iterator

from .dart_map import DartMap
from .multitriangulations import generate_two_connected_maps
from .triangulations import Code, _canonical, _faces


def _number_of_loops(graph: DartMap) -> int:
    return sum(graph.origins[dart] >= 0 and graph.origins[dart] == graph.head(dart)
               for dart in range(0, len(graph.origins), 2))


def _has_special_configuration(graph: DartMap) -> bool:
    """Detect a non-facial 2-cycle in the cubic dual."""
    dual = graph.dual()
    by_endpoints: dict[tuple[int, int], list[int]] = defaultdict(list)
    for dart in range(0, len(dual.origins), 2):
        u = dual.origins[dart]
        if u >= 0:
            v = dual.head(dart)
            if u != v:
                by_endpoints[min(u, v), max(u, v)].append(dart >> 1)
    facial = {frozenset(dart >> 1 for dart in face) for face in dual.faces() if len(face) == 2}
    return any(frozenset((a, b)) not in facial for edges in by_endpoints.values()
               for a, b in combinations(edges, 2))


def _make_loop(graph: DartMap, dart: int, min_degree: int) -> DartMap | None:
    u = graph.origins[dart]
    if u < 0:
        return None
    v = graph.head(dart)
    if u == v or graph.degree(u) <= min_degree or graph.degree(v) <= min_degree:
        return None
    at_v, at_u = graph.rotations[v], graph.rotations[u]
    opposite1 = graph.head(at_v[(at_v.index(dart ^ 1) + 1) % len(at_v)])
    opposite2 = graph.head(at_u[(at_u.index(dart) + 1) % len(at_u)])
    if opposite1 != opposite2:
        return None
    reduced = graph.delete_edges(dart)
    for face in _faces(reduced):
        if len(face) != 4:
            continue
        corners = reduced.face_vertices(face)
        positions = [i for i, vertex in enumerate(corners) if vertex == opposite1]
        for i, j in combinations(positions, 2):
            if (i - j) % 4 == 2:
                return reduced.add_diagonal(face, i, j, allow_loop=True)
    return None


def _undo_loop(graph: DartMap, dart: int, min_degree: int) -> DartMap | None:
    vertex = graph.origins[dart]
    if vertex < 0 or graph.head(dart) != vertex or graph.degree(vertex) < min_degree + 2:
        return None
    reduced = graph.delete_edges(dart)
    for face in _faces(reduced):
        if len(face) != 4:
            continue
        corners = reduced.face_vertices(face)
        for i in (0, 1):
            j = i + 2
            if corners[i] != corners[j]:
                return reduced.add_diagonal(face, i, j, allow_parallel=True)
    return None


def _switch_edge(graph: DartMap, dart: int, *, back: bool = False) -> DartMap:
    """Switch an edge in place, retaining its dart IDs as Plantri C does."""
    rows = [list(row) for row in graph.rotations]
    origins = list(graph.origins)
    for half in (dart, dart ^ 1):
        row = rows[origins[half]]
        at = row.index(half)
        neighbor = row[(at - 1 if back else at + 1) % len(row)]
        row.pop(at)
        anchor = neighbor ^ 1
        new_start = origins[anchor]
        target = rows[new_start]
        target.insert(target.index(anchor) + (0 if back else 1), half)
        origins[half] = new_start
    return DartMap(tuple(map(tuple, rows)), tuple(origins))


def _ordinary_loop_subsets(graph: DartMap, min_degree: int) -> Iterator[DartMap]:
    """Enumerate simultaneous ordinary loop flips using C's Gray-code walk.

    A pseudo-loop records a selected switch that must wait because an endpoint
    currently has degree one. Only states with no pending switches are yielded.
    """
    candidates = [dart for dart in range(0, len(graph.origins), 2)
                  if _make_loop(graph, dart, 1) is not None]
    if not candidates:
        return
    by_edge = {dart >> 1: index for index, dart in enumerate(candidates)}
    partners = []
    for dart in candidates:
        u, v = graph.origins[dart], graph.head(dart)
        if graph.degree(u) == 2:
            row = graph.rotations[u]
            other = row[1 - row.index(dart)]
        elif graph.degree(v) == 2:
            row = graph.rotations[v]
            other = row[1 - row.index(dart ^ 1)]
        else:
            other = -1
        partners.append(by_edge.get(other >> 1, -1) if other >= 0 else -1)

    current = graph
    status = [0] * len(candidates)  # 0 absent, 1 pending, 2 switched
    pending = 0
    for step in range(1, 1 << len(candidates)):
        index = (step & -step).bit_length() - 1
        dart = candidates[index]
        if status[index] == 0:
            if current.degree(current.origins[dart]) == 1 or current.degree(current.head(dart)) == 1:
                status[index] = 1
                pending += 1
            else:
                current = _switch_edge(current, dart)
                status[index] = 2
        elif status[index] == 1:
            status[index] = 0
            pending -= 1
        else:
            current = _switch_edge(current, dart, back=True)
            status[index] = 0
            partner = partners[index]
            if partner >= 0 and status[partner] == 1:
                waiting = candidates[partner]
                if current.degree(current.origins[waiting]) > 1 \
                        and current.degree(current.head(waiting)) > 1:
                    current = _switch_edge(current, waiting)
                    status[partner] = 2
                    pending -= 1
        if pending == 0 and min(map(len, current.rotations)) >= min_degree:
            yield current


def _has_canonical_parent(graph: DartMap, parent_code: Code, orientation_preserving: bool,
                          min_degree: int) -> bool:
    loops = _number_of_loops(graph)
    found = False
    matches = False
    for dart in range(0, len(graph.origins), 2):
        if graph.origins[dart] < 0 or graph.origins[dart] != graph.head(dart):
            continue
        parent = _undo_loop(graph, dart, min_degree)
        if parent is None or min(map(len, parent.rotations)) < min_degree or _number_of_loops(parent) != loops - 1:
            continue
        found = True
        code = _canonical(parent, orientation_preserving)
        if code < parent_code:
            return False
        if code == parent_code:
            matches = True
    if not found:
        raise ValueError("No valid loop reduction")
    return matches


def generate_one_connected_maps(
    vertices: int,
    *,
    min_degree: int = 3,
    max_degree: int | None = None,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
) -> Iterator[DartMap]:
    """Yield triangulations with loops and minimum degree one, two or three.

    Special configurations are included (Plantri's ``-t`` mode).
    """
    if min_degree not in (1, 2, 3):
        raise ValueError("1-connected triangulations require min_degree=1, 2, or 3")

    if min_degree >= 2:
        seen: set[Code] = set()

        def visit_all(graph: DartMap) -> Iterator[DartMap]:
            code = _canonical(graph, orientation_preserving)
            if code in seen:
                return
            seen.add(code)
            loops = _number_of_loops(graph)
            if (not exact_connectivity or loops > 0) \
                    and (max_degree is None or max(map(len, graph.rotations)) <= max_degree):
                yield graph
            for dart in range(0, len(graph.origins), 2):
                child = _make_loop(graph, dart, min_degree)
                if child is not None:
                    yield from visit_all(child)

        for base in generate_two_connected_maps(vertices, min_degree=min_degree,
                                                orientation_preserving=orientation_preserving):
            yield from visit_all(base)
            for child in _ordinary_loop_subsets(base, min_degree):
                yield from visit_all(child)
        return

    def visit(graph: DartMap) -> Iterator[DartMap]:
        loops = _number_of_loops(graph)
        degrees = tuple(map(len, graph.rotations))
        if (not exact_connectivity or loops > 0) and min(degrees) >= min_degree \
                and (max_degree is None or max(degrees) <= max_degree):
            yield graph
        parent_code = _canonical(graph, orientation_preserving)
        seen_children: set[Code] = set()
        for dart in range(0, len(graph.origins), 2):
            child = _make_loop(graph, dart, min_degree)
            if child is None or _number_of_loops(child) != loops + 1:
                continue
            code = _canonical(child, orientation_preserving)
            if code not in seen_children:
                seen_children.add(code)
                if _has_canonical_parent(child, parent_code, orientation_preserving, min_degree):
                    yield from visit(child)

    for base in generate_two_connected_maps(vertices, min_degree=max(min_degree, 2),
                                            orientation_preserving=orientation_preserving):
        yield from visit(base)
