"""Pure Python E3/E4/E5 generator of simple plane triangulations.

See Brinkmann and McKay, *Fast generation of planar graphs*, section 1.
The search uses canonical construction paths and KnotPy's PlanarDiagram output.
"""

from __future__ import annotations

from functools import lru_cache
from itertools import combinations
from typing import Iterator

from knotpy.algorithms.duality import dual_planar_diagram
from knotpy.classes.planardiagram import PlanarDiagram

Rotation = tuple[tuple[int, ...], ...]
_K4: Rotation = ((1, 2, 3), (0, 3, 2), (0, 1, 3), (0, 2, 1))


@lru_cache(maxsize=8192)
def _faces(graph: Rotation) -> tuple[tuple[int, ...], ...]:
    seen = set()
    faces = []
    for u, row in enumerate(graph):
        for v in row:
            if (u, v) in seen:
                continue
            start = dart = (u, v)
            face = []
            while dart not in seen:
                seen.add(dart)
                a, b = dart
                face.append(a)
                around = graph[b]
                dart = (b, around[(around.index(a) + 1) % len(around)])
            if dart != start:
                raise ValueError("Invalid rotation system")
            faces.append(tuple(face))
    return tuple(faces)


def _insert_in_face(graph: Rotation, face: tuple[int, ...]) -> Rotation:
    if len(set(face)) != len(face):
        raise ValueError("Non-simple face")
    rows = [list(row) for row in graph]
    new = len(rows)
    for i, vertex in enumerate(face):
        previous, following = face[i - 1], face[(i + 1) % len(face)]
        row = rows[vertex]
        at = row.index(previous)
        if row[(at + 1) % len(row)] != following:
            raise ValueError("Invalid face")
        row.insert(at + 1, new)
    rows.append(list(reversed(face)))
    return tuple(map(tuple, rows))


def _without_edges(graph: Rotation, edges: tuple[tuple[int, int], ...]) -> Rotation:
    rows = [list(row) for row in graph]
    for u, v in edges:
        rows[u].remove(v)
        rows[v].remove(u)
    return tuple(map(tuple, rows))


def _extensions(graph: Rotation) -> Iterator[Rotation]:
    # E3: insert in a triangle.
    for face in _faces(graph):
        yield _insert_in_face(graph, face)
    # E4: delete an edge and insert in the resulting quadrilateral.
    for u, row in enumerate(graph):
        for v in row:
            if u < v:
                reduced = _without_edges(graph, ((u, v),))
                for face in _faces(reduced):
                    if len(face) == 4 and len(set(face)) == 4:
                        yield _insert_in_face(reduced, face)
    # E5: delete two consecutive edges and insert in the resulting pentagon.
    for center, row in enumerate(graph):
        for i, u in enumerate(row):
            v = row[(i + 1) % len(row)]
            reduced = _without_edges(graph, ((center, u), (center, v)))
            if reduced[center]:
                for face in _faces(reduced):
                    if len(face) == 5 and len(set(face)) == 5:
                        yield _insert_in_face(reduced, face)


def _rooted_code(graph: Rotation, root: int, first: int, direction: int) -> Rotation:
    labels = {root: 0}
    order = [root]
    anchors = {root: first}
    result = []
    for u in order:
        row = graph[u]
        offset = row.index(anchors[u])
        oriented = [row[(offset + direction * i) % len(row)] for i in range(len(row))]
        for v in oriented:
            if v not in labels:
                labels[v] = len(labels)
                anchors[v] = u
                order.append(v)
        result.append(tuple(labels[v] for v in oriented))
    return tuple(result)


@lru_cache(maxsize=16384)
def _canonical(graph: Rotation) -> Rotation:
    # The first code row has the root's degree as its length. A minimum
    # code must therefore start at a minimum-degree vertex.
    least_degree = min(map(len, graph))
    return min(_rooted_code(graph, u, v, d) for d in (1, -1)
               for u, row in enumerate(graph) if len(row) == least_degree for v in row)


def _remove_vertex(graph: Rotation, vertex: int) -> Rotation:
    rows = [list(row) for row in graph]
    for neighbor in graph[vertex]:
        rows[neighbor].remove(vertex)
    del rows[vertex]
    return tuple(tuple(v - (v > vertex) for v in row) for row in rows)


def _add_diagonal(graph: Rotation, face: tuple[int, ...], u: int, v: int) -> Rotation:
    rows = [list(row) for row in graph]
    for vertex, other in ((u, v), (v, u)):
        row = rows[vertex]
        row.insert(row.index(face[face.index(vertex) - 1]) + 1, other)
    return tuple(map(tuple, rows))


def _triangulate_face(graph: Rotation, size: int) -> Iterator[Rotation]:
    if size == 3:
        yield graph
        return
    face = next((f for f in _faces(graph) if len(f) == size), None)
    if face is None or len(set(face)) != size:
        return
    for i, u in enumerate(face):
        v = face[(i + 2) % size]
        if v not in graph[u]:
            yield from _triangulate_face(_add_diagonal(graph, face, u, v), size - 1)


def _has_canonical_parent(graph: Rotation, parent_code: Rotation) -> bool:
    # Prefer reductions of smaller degree. This choice is invariant under
    # isomorphism; within the first valid degree, choose the least parent.
    for degree in (3, 4, 5):
        found = False
        matches = False
        for vertex, row in enumerate(graph):
            if len(row) != degree:
                continue
            reduced = _remove_vertex(graph, vertex)
            for parent in _triangulate_face(reduced, degree):
                if min(map(len, parent)) < 3:
                    continue
                found = True
                code = _canonical(parent)
                if code < parent_code:
                    return False
                if code == parent_code:
                    matches = True
        if found:
            return matches
    raise ValueError("No valid E3/E4/E5 reduction")


def _has_connectivity(graph: Rotation, connectivity: int) -> bool:
    if min(map(len, graph)) < connectivity:
        return False
    for size in range(3, connectivity):
        for removed in combinations(range(len(graph)), size):
            remaining = set(range(len(graph))) - set(removed)
            visited = {next(iter(remaining))}
            pending = list(visited)
            for u in pending:
                for v in graph[u]:
                    if v in remaining and v not in visited:
                        visited.add(v)
                        pending.append(v)
            if visited != remaining:
                return False
    return True


def _to_diagram(graph: Rotation) -> PlanarDiagram:
    diagram = PlanarDiagram()
    for u, row in enumerate(graph):
        diagram.add_vertex(u, degree=len(row))
    for u, row in enumerate(graph):
        for position, v in enumerate(reversed(row)):
            if u < v:
                diagram.set_arc(((u, position), (v, len(graph[v]) - 1 - graph[v].index(u))))
    return diagram


def generate_triangulations(
    vertices: int, *, connectivity: int = 3, min_degree: int = 3,
    max_degree: int | None = None, dual: bool = False,
) -> Iterator[PlanarDiagram]:
    """Yield simple triangulations or cubic duals, one per embedded isomorphism class.

    Mirror images are identified. ``vertices`` counts output vertices. With
    ``dual=True`` it must be even and counts cubic vertices. Degree bounds
    apply to the triangulation. Connectivity is vertex connectivity for the
    triangulation and cyclic edge connectivity for its cubic dual.
    """
    if not isinstance(vertices, int) or isinstance(vertices, bool):
        raise TypeError("vertices must be an integer")
    if connectivity not in (3, 4, 5):
        raise ValueError("connectivity must be 3, 4, or 5")
    if not isinstance(min_degree, int) or min_degree < 3 or (max_degree is not None and
            (not isinstance(max_degree, int) or max_degree < min_degree)):
        raise ValueError("invalid degree bounds")
    if dual:
        if vertices < 4 or vertices % 2:
            raise ValueError("dual cubic graphs require an even vertex count of at least 4")
        order = vertices // 2 + 2
    else:
        if vertices < 4:
            raise ValueError("simple triangulations require at least 4 vertices")
        order = vertices

    def visit(graph: Rotation) -> Iterator[PlanarDiagram]:
        if len(graph) == order:
            degrees = tuple(map(len, graph))
            if min(degrees) >= min_degree and (max_degree is None or max(degrees) <= max_degree) \
                    and _has_connectivity(graph, connectivity):
                diagram = _to_diagram(graph)
                if dual:
                    diagram = dual_planar_diagram(diagram)
                    diagram.relabel_nodes({face: i for i, face in enumerate(diagram.nodes)})
                yield diagram
            return
        parent_code = _canonical(graph)
        seen_children: set[Rotation] = set()
        for child in _extensions(graph):
            code = _canonical(child)
            if code not in seen_children:
                seen_children.add(code)
                if _has_canonical_parent(child, parent_code):
                    yield from visit(child)

    yield from visit(_K4)


__all__ = ["generate_triangulations"]
