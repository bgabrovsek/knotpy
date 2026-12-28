"""Constructive search for general plane quadrangulations.

Implements the D1, P0, and P1 local extensions from Plantri's ``-Q`` mode.
Layer-wide canonical deduplication is used until a canonical parent rule is
available for this family.
"""

from __future__ import annotations

__all__ = ["generate_general_quadrangulation_maps"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterator

from .dart_map import DartMap, Face
from .polytopes import _has_connectivity
from .triangulations import Code, _canonical

_P3 = DartMap.from_simple_rotations(((1,), (0, 2), (1,)))


def _p0(graph: DartMap, face: Face, offset: int) -> DartMap:
    """Split a quadrangle with a path through a new degree-two vertex."""
    rows = [list(row) for row in graph.rotations]
    origins = list(graph.origins)
    new_vertex = graph.order
    new_row = []
    for index in (offset, (offset + 2) % 4):
        dart = face[index]
        vertex = graph.origins[dart]
        incoming = face[(index - 1) % 4] ^ 1
        outgoing = len(origins)
        origins.extend((vertex, new_vertex))
        row = rows[vertex]
        row.insert(row.index(incoming) + 1, outgoing)
        new_row.append(outgoing ^ 1)
    rows.append(list(reversed(new_row)))
    return DartMap(tuple(map(tuple, rows)), tuple(origins))


def _d1(graph: DartMap, dart: int) -> DartMap:
    """Add a leaf and a parallel edge next to an existing edge."""
    a, b = graph.origins[dart], graph.head(dart)
    rows = [list(row) for row in graph.rotations]
    origins = list(graph.origins)
    new_vertex = graph.order
    leaf = len(origins)
    parallel = leaf + 2
    origins.extend((a, new_vertex, a, b))
    at_a = rows[a].index(dart)
    rows[a][at_a:at_a] = [parallel, leaf]
    rows[b].insert(rows[b].index(dart ^ 1) + 1, parallel ^ 1)
    rows.append([leaf ^ 1])
    return DartMap(tuple(map(tuple, rows)), tuple(origins))


def _p1(graph: DartMap, dart: int) -> DartMap:
    """Split the tail of an edge, joining its two adjacent neighbors."""
    rows = [list(row) for row in graph.rotations]
    origins = list(graph.origins)
    center = origins[dart]
    row = rows[center]
    if len(row) < 2:
        raise ValueError("P1 requires a vertex of degree at least two")
    at = row.index(dart)
    before, after = row[at - 1], row[(at + 1) % len(row)]
    a, b = graph.head(before), graph.head(after)
    row.pop(at)
    new_vertex = graph.order
    origins[dart] = new_vertex
    edge_a = len(origins)
    edge_b = edge_a + 2
    origins.extend((a, new_vertex, b, new_vertex))
    rows[a].insert(rows[a].index(before ^ 1), edge_a)
    rows[b].insert(rows[b].index(after ^ 1) + 1, edge_b)
    rows.append([dart, edge_b ^ 1, edge_a ^ 1])
    return DartMap(tuple(map(tuple, rows)), tuple(origins))


def _extensions(graph: DartMap) -> Iterator[DartMap]:
    for face in graph.faces():
        if len(face) == 4:
            for offset in (0, 1):
                yield _p0(graph, face, offset)
    for row in graph.rotations:
        for dart in row:
            yield _d1(graph, dart)
            if len(row) >= 2:
                yield _p1(graph, dart)


def generate_general_quadrangulation_maps(
    vertices: int, *, connectivity: int = 1, min_degree: int = 1,
    max_degree: int | None = None, orientation_preserving: bool = False,
    exact_connectivity: bool = False,
) -> Iterator[DartMap]:
    """Generate ``-Q`` maps by D1/P0/P1 extension and canonical deduplication."""
    if vertices < 3 or connectivity not in (1, 2, 3) or min_degree not in (1, 2, 3):
        raise ValueError("general quadrangulations require order >=3, connectivity 1-3, and minimum degree 1-3")
    if exact_connectivity:
        raise ValueError("exact connectivity is not supported for general quadrangulations")
    if max_degree is not None and max_degree < min_degree:
        raise ValueError("max_degree must be at least min_degree")
    if vertices * max(min_degree, connectivity) > 4 * vertices - 8:
        raise ValueError("requested minimum degree is impossible at this order")
    layer: dict[Code, DartMap] = {_canonical(_P3, orientation_preserving): _P3}
    for _ in range(3, vertices):
        next_layer: dict[Code, DartMap] = {}
        for graph in layer.values():
            for child in _extensions(graph):
                if child.size != 2 * child.order - 4:
                    continue
                if any(len(face) != 4 for face in child.faces()):
                    continue
                code = _canonical(child, orientation_preserving)
                next_layer.setdefault(code, child)
        layer = next_layer
    for graph in layer.values():
        degrees = tuple(map(len, graph.rotations))
        if min(degrees) >= min_degree and (max_degree is None or max(degrees) <= max_degree) \
                and _has_connectivity(graph, connectivity):
            yield graph
