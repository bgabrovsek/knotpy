"""Automorphism counts of embedded maps, including marked disk faces."""

from __future__ import annotations

__all__ = ["AutomorphismGroup", "automorphism_group"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from dataclasses import dataclass

from knotpy.classes.planardiagram import PlanarDiagram

from .dart_map import DartMap, Face
from .triangulations import _rooted_code


@dataclass(frozen=True, slots=True)
class AutomorphismGroup:
    orientation_preserving: int
    orientation_reversing: int

    @property
    def order(self) -> int:
        return self.orientation_preserving + self.orientation_reversing

    @property
    def mirror_symmetric(self) -> bool:
        return self.orientation_reversing > 0


def _marked_map(diagram: PlanarDiagram) -> tuple[DartMap, Face | None]:
    graph = DartMap.from_diagram(diagram)
    if "outer_face" in diagram.attr:
        names = {name: index for index, name in enumerate(diagram.nodes)}
        vertex, position = diagram.attr["outer_face"][0]
        row = graph.rotations[names[vertex]]
        dart = row[len(row) - 1 - position] ^ 1
        return graph, next(face for face in graph.faces() if dart in face)
    if "outer_vertex" in diagram.attr:
        outer_vertex = diagram.attr["outer_vertex"]
        if outer_vertex not in diagram.nodes:
            raise ValueError("marked outer vertex does not exist")
        # A marked vertex in the dual corresponds to a marked face in the primal.
        dual = graph.dual()
        marked_darts = {dart ^ 1 for dart in graph.rotations[list(diagram.nodes).index(outer_vertex)]}
        return dual, next(face for face in dual.faces() if set(face) == marked_darts)
    return graph, None


def automorphism_group(graph: DartMap | PlanarDiagram, *, outer: Face | None = None) -> AutomorphismGroup:
    """Count sphere automorphisms preserving and reversing rotation order."""
    if isinstance(graph, PlanarDiagram):
        if outer is not None:
            raise ValueError("outer may only be supplied with a DartMap")
        graph, outer = _marked_map(graph)
    darts = tuple(dart for row in graph.rotations for dart in row)
    if not darts:
        raise ValueError("automorphism counts require an edge")
    if outer is None:
        roots = darts
        reverse_roots = darts
    else:
        roots = outer
        reverse_roots = tuple(dart ^ 1 for dart in outer)
    root = roots[0]
    code = _rooted_code(graph, graph.origins[root], root, 1)
    preserving = sum(_rooted_code(graph, graph.origins[dart], dart, 1) == code for dart in roots)
    reversing = sum(_rooted_code(graph, graph.origins[dart], dart, -1) == code for dart in reverse_roots)
    return AutomorphismGroup(preserving, reversing)
