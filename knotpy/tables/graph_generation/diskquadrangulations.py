"""Quadrangulations of a disk with a distinguished outer face."""

from __future__ import annotations

__all__ = ["generate_disk_quadrangulation_maps"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterator

from .disktriangulations import _marked_code
from .generalquadrangulations import generate_general_quadrangulation_maps
from .dart_map import DartMap, Face
from .polytopes import _connected_without, _has_connectivity
from .quadrangulations import generate_simple_quadrangulation_maps
from .triangulations import Code


def _delete_and_mark(parent: DartMap, vertex: int) -> tuple[DartMap, Face] | None:
    witnesses = [dart for face in parent.faces() if vertex in parent.face_vertices(face)
                 for dart in face if parent.origins[dart] != vertex and parent.head(dart) != vertex]
    if not witnesses:
        return None
    disk = parent.delete_vertex(vertex)
    if not _connected_without(disk, frozenset()):
        return None
    outer = next((face for face in disk.faces() if witnesses[0] in face), None)
    if outer is None:
        return None
    return disk, outer


def _has_chord(graph: DartMap, outer: Face) -> bool:
    boundary_edges = {dart >> 1 for dart in outer}
    boundary_vertices = set(graph.face_vertices(outer))
    return any(graph.origins[dart] in boundary_vertices and graph.head(dart) in boundary_vertices
               and dart >> 1 not in boundary_edges
               for dart in range(0, len(graph.origins), 2) if graph.origins[dart] >= 0)


def _has_internal_straight_circuit(graph: DartMap, outer: Face) -> bool:
    dual = graph.dual()
    outer_vertex = next(i for i, face in enumerate(graph.faces()) if face == outer)
    for row in dual.rotations:
        for start in row:
            if dual.origins[start] == outer_vertex:
                continue
            seen = set()
            dart = start
            while dart not in seen:
                seen.add(dart)
                vertex = dual.head(dart)
                if vertex == outer_vertex:
                    break
                around = dual.rotations[vertex]
                if len(around) != 4:
                    raise ValueError("An inner face is not quadrangular")
                incoming = dart ^ 1
                dart = around[(around.index(incoming) + 2) % 4]
            else:
                return True
    return False


def generate_disk_quadrangulation_maps(
    vertices: int,
    *,
    simple: bool = True,
    connectivity: int = 2,
    min_degree: int = 2,
    max_degree: int | None = None,
    outer_size_min: int | None = None,
    outer_size_max: int | None = None,
    boundary_min_degree: int = 2,
    no_chords: bool = False,
    no_straight_circuits: bool = False,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
) -> Iterator[tuple[DartMap, Face]]:
    """Yield marked disk quadrangulations from one-vertex-larger parent maps."""
    if vertices < (4 if simple else 3) or connectivity not in ((2, 3) if simple else (1, 2, 3)):
        raise ValueError("invalid disk quadrangulation order or connectivity")
    if min_degree not in ((2, 3) if simple else (1, 2, 3)):
        raise ValueError("invalid disk quadrangulation minimum degree")
    if exact_connectivity:
        raise ValueError("exact connectivity is not supported for disk quadrangulations")
    if max_degree is not None and max_degree < min_degree:
        raise ValueError("max_degree must be at least min_degree")
    minimum_outer = 4 if simple else 2
    if outer_size_min is not None and outer_size_min < minimum_outer:
        raise ValueError(f"outer_size_min must be at least {minimum_outer}")
    if outer_size_max is not None and outer_size_max < (outer_size_min or minimum_outer):
        raise ValueError("outer size bounds are inconsistent")
    if boundary_min_degree not in (1, 2, 3):
        raise ValueError("boundary_min_degree must be 1, 2, or 3")

    if simple:
        parents = generate_simple_quadrangulation_maps(
            vertices + 1, connectivity=2, min_degree=2,
            orientation_preserving=orientation_preserving,
        )
    else:
        parents = generate_general_quadrangulation_maps(
            vertices + 1, orientation_preserving=orientation_preserving,
        )
    seen: set[Code] = set()
    for parent in parents:
        for vertex in range(parent.order):
            result = _delete_and_mark(parent, vertex)
            if result is None:
                continue
            graph, outer = result
            if len(set(graph.face_vertices(outer))) != len(outer):
                continue
            if len(outer) > vertices or len(outer) < (outer_size_min or minimum_outer) \
                    or (outer_size_max is not None and len(outer) > outer_size_max):
                continue
            degrees = tuple(map(len, graph.rotations))
            if min(degrees) < min_degree or (max_degree is not None and max(degrees) > max_degree):
                continue
            if min(graph.degree(u) for u in graph.face_vertices(outer)) < boundary_min_degree:
                continue
            if not _has_connectivity(graph, connectivity):
                continue
            if no_chords and _has_chord(graph, outer):
                continue
            if no_straight_circuits and _has_internal_straight_circuit(graph, outer):
                continue
            code = _marked_code(graph, outer, orientation_preserving)
            if code not in seen:
                seen.add(code)
                yield graph, outer
