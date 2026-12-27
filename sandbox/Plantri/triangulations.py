"""Canonical E3/E4/E5 generation of simple plane triangulations."""

from __future__ import annotations

from functools import lru_cache
from itertools import combinations
from typing import Iterator

from knotpy.algorithms.duality import dual_planar_diagram
from knotpy.classes.planardiagram import PlanarDiagram

from .map import DartMap, Face

Code = tuple[tuple[int, ...], ...]
_K4 = DartMap.from_simple_rotations(((1, 2, 3), (0, 3, 2), (0, 1, 3), (0, 2, 1)))


@lru_cache(maxsize=8192)
def _faces(graph: DartMap) -> tuple[Face, ...]:
    return graph.faces()


def _simple_face(graph: DartMap, face: Face, size: int) -> bool:
    return len(face) == size and len(set(graph.face_vertices(face))) == size


def _extensions(graph: DartMap, apollonian: bool = False) -> Iterator[DartMap]:
    # E3: insert in a triangle.
    for face in _faces(graph):
        yield graph.insert_vertex_in_face(face)
    if apollonian:
        return
    # E4: delete an edge and insert in the resulting quadrilateral.
    for dart in range(0, len(graph.origins), 2):
        if graph.origins[dart] < 0:
            continue
        reduced = graph.delete_edges(dart)
        for face in _faces(reduced):
            if _simple_face(reduced, face, 4):
                yield reduced.insert_vertex_in_face(face)
    # E5: delete two consecutive edges and insert in the pentagon.
    for row in graph.rotations:
        for i, first in enumerate(row):
            second = row[(i + 1) % len(row)]
            reduced = graph.delete_edges(first, second)
            if not reduced.rotations[graph.origins[first]]:
                continue
            for face in _faces(reduced):
                if _simple_face(reduced, face, 5):
                    yield reduced.insert_vertex_in_face(face)


def _rooted_code(graph: DartMap, root: int, first: int, direction: int, ceiling: Code | None = None) -> Code | None:
    """Encode a map from a dart, numbering edges as first encountered."""
    vertex_labels = {root: 0}
    edge_labels = {}
    order = [root]
    anchors = {root: first}
    result = []
    equal_prefix = True
    for vertex in order:
        row = graph.rotations[vertex]
        offset = row.index(anchors[vertex])
        oriented = [row[(offset + direction * i) % len(row)] for i in range(len(row))]
        encoded_row = []
        for dart in oriented:
            edge = dart >> 1
            if edge not in edge_labels:
                edge_labels[edge] = len(edge_labels)
            encoded_row.append(edge_labels[edge])
            neighbor = graph.head(dart)
            if neighbor not in vertex_labels:
                vertex_labels[neighbor] = len(vertex_labels)
                anchors[neighbor] = dart ^ 1
                order.append(neighbor)
        encoded = tuple(encoded_row)
        if ceiling is not None and equal_prefix:
            if encoded > ceiling[len(result)]:
                return None
            if encoded < ceiling[len(result)]:
                equal_prefix = False
        result.append(encoded)
    return tuple(result)


@lru_cache(maxsize=16384)
def _canonical(graph: DartMap, orientation_preserving: bool = False) -> Code:
    least_degree = min(map(len, graph.rotations))
    best = None
    for direction in ((1,) if orientation_preserving else (1, -1)):
        for vertex, row in enumerate(graph.rotations):
            if len(row) != least_degree:
                continue
            for dart in row:
                code = _rooted_code(graph, vertex, dart, direction, best)
                if code is not None and (best is None or code < best):
                    best = code
    if best is None:
        raise ValueError("Cannot canonically encode an empty graph")
    return best


def _triangulate_face(graph: DartMap, size: int) -> Iterator[DartMap]:
    if size == 3:
        yield graph
        return
    face = next((f for f in _faces(graph) if len(f) == size), None)
    if face is None or not _simple_face(graph, face, size):
        return
    vertices = graph.face_vertices(face)
    for i, u in enumerate(vertices):
        j = (i + 2) % size
        if vertices[j] not in graph.neighbors(u):
            yield from _triangulate_face(graph.add_diagonal(face, i, j), size - 1)


def _has_canonical_parent(graph: DartMap, parent_code: Code, orientation_preserving: bool) -> bool:
    # Prefer reductions of smaller degree. This choice is invariant under
    # isomorphism; within the first valid degree, choose the least parent.
    for degree in (3, 4, 5):
        found = False
        matches = False
        for vertex, row in enumerate(graph.rotations):
            if len(row) != degree:
                continue
            reduced = graph.delete_vertex(vertex)
            for parent in _triangulate_face(reduced, degree):
                if min(map(len, parent.rotations)) < 3:
                    continue
                found = True
                code = _canonical(parent, orientation_preserving)
                if code < parent_code:
                    return False
                if code == parent_code:
                    matches = True
        if found:
            return matches
    raise ValueError("No valid E3/E4/E5 reduction")


def _has_connectivity(graph: DartMap, connectivity: int) -> bool:
    if min(map(len, graph.rotations)) < connectivity:
        return False
    for size in range(3, connectivity):
        for removed in combinations(range(graph.order), size):
            remaining = set(range(graph.order)) - set(removed)
            visited = {next(iter(remaining))}
            pending = list(visited)
            for u in pending:
                for v in graph.neighbors(u):
                    if v in remaining and v not in visited:
                        visited.add(v)
                        pending.append(v)
            if visited != remaining:
                return False
    return True


def generate_triangulations(
    vertices: int,
    *,
    connectivity: int = 3,
    min_degree: int = 3,
    max_degree: int | None = None,
    dual: bool = False,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
) -> Iterator[PlanarDiagram]:
    """Yield simple triangulations or cubic duals, one per embedded isomorphism class.

    By default mirror images are identified. Set ``orientation_preserving``
    to emit both when they are distinct under orientation-preserving
    isomorphism (Plantri's ``-o``). ``vertices`` counts output vertices. With
    ``dual=True`` it must be even and counts cubic vertices. Degree bounds
    apply to the triangulation. Connectivity is vertex connectivity for the
    triangulation and cyclic edge connectivity for its cubic dual.
    """
    if not isinstance(vertices, int) or isinstance(vertices, bool):
        raise TypeError("vertices must be an integer")
    if dual:
        if vertices < 4 or vertices % 2:
            raise ValueError("dual cubic graphs require an even vertex count of at least 4")
        order = vertices // 2 + 2
    else:
        if vertices < 4:
            raise ValueError("simple triangulations require at least 4 vertices")
        order = vertices

    if connectivity == 2:
        from .multitriangulations import generate_two_connected_maps

        maps = generate_two_connected_maps(
            order,
            max_degree=max_degree,
            orientation_preserving=orientation_preserving,
            exact_connectivity=exact_connectivity,
            min_degree=min_degree,
        )
    else:
        maps = generate_triangulation_maps(
            order,
            connectivity=connectivity,
            min_degree=min_degree,
            max_degree=max_degree,
            orientation_preserving=orientation_preserving,
            exact_connectivity=exact_connectivity,
        )

    for graph in maps:
        diagram = graph.to_diagram()
        if dual:
            diagram = dual_planar_diagram(diagram)
            diagram.relabel_nodes({face: i for i, face in enumerate(diagram.nodes)})
        yield diagram


def generate_triangulation_maps(
    vertices: int,
    *,
    connectivity: int = 3,
    min_degree: int = 3,
    max_degree: int | None = None,
    orientation_preserving: bool = False,
    apollonian: bool = False,
    eulerian: bool = False,
    exact_connectivity: bool = False,
) -> Iterator[DartMap]:
    """Internal primal-order stream; avoids KnotPy construction for counting."""
    if not isinstance(vertices, int) or isinstance(vertices, bool) or vertices < 4:
        raise ValueError("simple triangulations require at least 4 vertices")
    if connectivity not in (3, 4, 5):
        raise ValueError("connectivity must be 3, 4, or 5")
    if not isinstance(min_degree, int) or min_degree < 3 or (
        max_degree is not None and (not isinstance(max_degree, int) or max_degree < min_degree)
    ):
        raise ValueError("invalid degree bounds")
    effective_min_degree = max(min_degree, 4) if eulerian else min_degree
    if exact_connectivity and not (
        (connectivity == 3 and effective_min_degree >= 4)
        or (connectivity == 4 and effective_min_degree >= 5)
    ):
        raise ValueError("this exact-connectivity combination is not supported by Plantri")

    def visit(graph: DartMap) -> Iterator[DartMap]:
        if graph.order == vertices:
            degrees = tuple(map(len, graph.rotations))
            if min(degrees) >= min_degree and (max_degree is None or max(degrees) <= max_degree) \
                    and _has_connectivity(graph, connectivity) \
                    and (not exact_connectivity or not _has_connectivity(graph, connectivity + 1)) \
                    and (not eulerian or all(d % 2 == 0 for d in degrees)):
                yield graph
            return
        parent_code = _canonical(graph, orientation_preserving)
        seen_children: set[Code] = set()
        for child in _extensions(graph, apollonian):
            code = _canonical(child, orientation_preserving)
            if code not in seen_children:
                seen_children.add(code)
                if _has_canonical_parent(child, parent_code, orientation_preserving):
                    yield from visit(child)

    yield from visit(_K4)


__all__ = ["generate_triangulations"]
