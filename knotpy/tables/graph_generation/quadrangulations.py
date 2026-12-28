"""Simple plane quadrangulations with Plantri's ``-q`` filters.

Simple maps are selected from the general quadrangulation D1/P0/P1 search.
"""

from __future__ import annotations

__all__ = ["generate_simple_quadrangulation_maps"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from itertools import combinations
from collections.abc import Iterator

from .generalquadrangulations import generate_general_quadrangulation_maps
from .dart_map import DartMap


def _is_simple(graph: DartMap) -> bool:
    return all(vertex not in graph.neighbors(vertex)
               and len(set(graph.neighbors(vertex))) == graph.degree(vertex)
               for vertex in range(graph.order))


def _cycle_code(vertices: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    return min(*(vertices[i:] + vertices[:i] for i in range(4)),
               *(tuple(reversed(vertices))[i:] + tuple(reversed(vertices))[:i] for i in range(4)))


def _has_nonfacial_four_cycle(graph: DartMap) -> bool:
    facial = {_cycle_code(graph.face_vertices(face)) for face in graph.faces() if len(face) == 4}
    neighbors = tuple(set(graph.neighbors(vertex)) for vertex in range(graph.order))
    for a, b, c, d in combinations(range(graph.order), 4):
        for cycle in ((a, b, c, d), (a, b, d, c), (a, c, b, d)):
            if all(cycle[(i + 1) % 4] in neighbors[cycle[i]] for i in range(4)) \
                    and _cycle_code(cycle) not in facial:
                return True
    return False


def generate_simple_quadrangulation_maps(
    vertices: int,
    *,
    connectivity: int = 3,
    min_degree: int = 3,
    max_degree: int | None = None,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
) -> Iterator[DartMap]:
    """Yield simple quadrangulations; ``connectivity=4`` means no nonfacial 4-cycle."""
    if vertices < 4 or connectivity not in (2, 3, 4) or min_degree not in (2, 3):
        raise ValueError("simple quadrangulations require order >=4, connectivity 2-4, and minimum degree 2/3")
    if exact_connectivity:
        raise ValueError("exact connectivity is not supported for simple quadrangulations")
    if max_degree is not None and max_degree < min_degree:
        raise ValueError("max_degree must be at least min_degree")
    if vertices * max(min_degree, min(connectivity, 3)) > 4 * vertices - 8:
        raise ValueError("requested minimum degree is impossible at this order")

    for graph in generate_general_quadrangulation_maps(
        vertices,
        connectivity=min(connectivity, 3),
        min_degree=min_degree,
        max_degree=max_degree,
        orientation_preserving=orientation_preserving,
    ):
        if _is_simple(graph) and (connectivity != 4 or not _has_nonfacial_four_cycle(graph)):
            yield graph
