"""Triangulations of a disk with a distinguished outer face."""

from __future__ import annotations

__all__ = ["generate_disk_maps", "disk_to_diagram"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterator

from knotpy.algorithms.duality import dual_planar_diagram
from knotpy.algorithms.naming import generate_node_names
from knotpy.classes.planardiagram import PlanarDiagram

from .dart_map import DartMap, Face
from .triangulations import Code, _rooted_code, generate_triangulation_maps


def _outer_after_deletion(parent: DartMap, vertex: int) -> tuple[DartMap, Face]:
    original_dart = next(
        dart for face in parent.faces() if vertex in parent.face_vertices(face)
        for dart in face if parent.origins[dart] != vertex and parent.head(dart) != vertex
    )
    disk = parent.delete_vertex(vertex)
    outer = next(face for face in disk.faces() if original_dart in face)
    return disk, outer


def _marked_code(graph: DartMap, outer: Face, orientation_preserving: bool) -> Code:
    """Canonicalize a map with a face fixed under isomorphism."""
    best = None
    roots = ((dart, 1) for dart in outer)
    if not orientation_preserving:
        roots = (*roots, *((dart ^ 1, -1) for dart in outer))
    for dart, direction in roots:
        code = _rooted_code(graph, graph.origins[dart], dart, direction, best)
        if code is not None and (best is None or code < best):
            best = code
    if best is None:
        raise ValueError("An outer face must have at least one edge")
    return best


def _is_connected_without(graph: DartMap, removed: set[int]) -> bool:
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


def _three_connected(graph: DartMap) -> bool:
    if graph.order < 4 or min(map(len, graph.rotations)) < 3:
        return False
    for u in range(graph.order):
        for v in range(u + 1, graph.order):
            if not _is_connected_without(graph, {u, v}):
                return False
    return True


def generate_disk_maps(
    vertices: int,
    *,
    connectivity: int = 3,
    min_degree: int = 3,
    outer_size_min: int | None = None,
    outer_size_max: int | None = None,
    boundary_min_degree: int = 2,
    max_degree: int | None = None,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
) -> Iterator[tuple[DartMap, Face]]:
    """Yield disk triangulations and the marked outer face as dart cycles."""
    if vertices < 3:
        raise ValueError("disk triangulations require at least three vertices")
    if connectivity not in (2, 3) or min_degree not in (2, 3):
        raise ValueError("disk triangulations require connectivity 2/3 and minimum degree 2/3")
    if exact_connectivity and connectivity != 2:
        raise ValueError("exact connectivity is only supported with connectivity=2")
    if boundary_min_degree not in (2, 3):
        raise ValueError("boundary_min_degree must be 2 or 3")
    if max_degree is not None and max_degree < min_degree:
        raise ValueError("max_degree must be at least min_degree")
    if outer_size_min is not None and outer_size_min < 3:
        raise ValueError("outer_size_min must be at least three")
    if outer_size_max is not None and outer_size_max < (outer_size_min or 3):
        raise ValueError("outer size bounds are inconsistent")

    for parent in generate_triangulation_maps(vertices + 1, orientation_preserving=orientation_preserving):
        seen: set[Code] = set()
        for vertex in range(parent.order):
            disk, outer = _outer_after_deletion(parent, vertex)
            if len(outer) < (outer_size_min or 3) or (outer_size_max is not None and len(outer) > outer_size_max):
                continue
            if min(map(len, disk.rotations)) < min_degree:
                continue
            if max_degree is not None and max(map(len, disk.rotations)) > max_degree:
                continue
            if min(disk.degree(u) for u in disk.face_vertices(outer)) < boundary_min_degree:
                continue
            is_three_connected = _three_connected(disk)
            if (connectivity == 3 and not is_three_connected) or (exact_connectivity and is_three_connected):
                continue
            code = _marked_code(disk, outer, orientation_preserving)
            if code not in seen:
                seen.add(code)
                yield disk, outer


def disk_to_diagram(graph: DartMap, outer: Face, *, dual: bool = False) -> PlanarDiagram:
    """Convert a marked disk map to KnotPy, keeping the outer face identifiable."""
    diagram = graph.to_diagram()
    names = generate_node_names(graph.order)
    outer_endpoints = tuple(
        (names[graph.origins[dart ^ 1]], len(graph.rotations[graph.origins[dart ^ 1]]) - 1
         - graph.rotations[graph.origins[dart ^ 1]].index(dart ^ 1))
        for dart in outer
    )
    outer_set = set(outer_endpoints)
    outer_face = next(face for face in diagram.faces if {tuple(endpoint) for endpoint in face} == outer_set)
    if not dual:
        diagram.attr["outer_face"] = outer_endpoints
        return diagram
    dual_diagram = dual_planar_diagram(diagram)
    faces = [outer_face] + [face for face in dual_diagram.nodes if face != outer_face]
    names = generate_node_names(len(faces))
    dual_diagram.relabel_nodes(dict(zip(faces, names)))
    dual_diagram.attr["outer_vertex"] = names[0]
    return dual_diagram
