"""Keyword-argument API using Plantri's primal-order convention."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from knotpy.algorithms.duality import dual_planar_diagram
from knotpy.classes.planardiagram import PlanarDiagram

from .map import DartMap
from .multitriangulations import generate_two_connected_maps
from .triangulations import generate_triangulation_maps

_PLANNED_FAMILIES = {
    "disk_triangulation", "quadrangulation", "general_quadrangulation", "disk_quadrangulation",
    "polytope", "bipartite_polytope",
}


@dataclass(frozen=True, slots=True)
class PlantriOptions:
    vertices: int
    family: str = "triangulation"
    connectivity: int = 3
    min_degree: int = 3
    max_degree: int | None = None
    dual: bool = False
    orientation_preserving: bool = False
    exact_connectivity: bool = False

    def maps(self) -> Iterator[DartMap]:
        if self.family in ("triangulation", "apollonian", "eulerian_triangulation"):
            if self.family == "triangulation" and self.connectivity == 2:
                yield from generate_two_connected_maps(
                    self.vertices,
                    max_degree=self.max_degree,
                    orientation_preserving=self.orientation_preserving,
                    exact_connectivity=self.exact_connectivity,
                    min_degree=self.min_degree,
                )
                return
            yield from generate_triangulation_maps(
                self.vertices,
                connectivity=self.connectivity,
                min_degree=self.min_degree,
                max_degree=self.max_degree,
                orientation_preserving=self.orientation_preserving,
                apollonian=self.family == "apollonian",
                eulerian=self.family == "eulerian_triangulation",
                exact_connectivity=self.exact_connectivity,
            )
        elif self.family in _PLANNED_FAMILIES:
            raise NotImplementedError(f"{self.family} is not implemented yet")
        else:
            raise ValueError(f"unknown graph family: {self.family}")


def generate_planar_graphs(
    vertices: int,
    *,
    family: str = "triangulation",
    connectivity: int = 3,
    min_degree: int = 3,
    max_degree: int | None = None,
    dual: bool = False,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
) -> Iterator[PlanarDiagram]:
    """Yield native KnotPy diagrams using Plantri's primal vertex count.

    Implemented families are ``"triangulation"`` (simple 3-connected and
    2-connected triangulations of minimum degree at least three),
    ``"apollonian"``, and ``"eulerian_triangulation"``. Eulerian output is
    currently filtered from the full simple-triangulation search.
    ``dual=True`` returns cubic graphs with ``2*n-4``
    vertices, where ``n`` is the supplied primal vertex count. All filters
    refer to the primal graph. ``orientation_preserving=True`` corresponds
    to Plantri's ``-o``.
    """
    options = PlantriOptions(
        vertices=vertices, family=family, connectivity=connectivity,
        min_degree=min_degree, max_degree=max_degree, dual=dual,
        orientation_preserving=orientation_preserving,
        exact_connectivity=exact_connectivity,
    )
    for graph in options.maps():
        diagram = graph.to_diagram()
        if dual:
            diagram = dual_planar_diagram(diagram)
            diagram.relabel_nodes({face: i for i, face in enumerate(diagram.nodes)})
        yield diagram


def count_planar_graphs(
    vertices: int,
    *,
    family: str = "triangulation",
    connectivity: int = 3,
    min_degree: int = 3,
    max_degree: int | None = None,
    dual: bool = False,
    orientation_preserving: bool = False,
    exact_connectivity: bool = False,
) -> int:
    """Count generated graphs without constructing KnotPy diagrams."""
    options = PlantriOptions(
        vertices=vertices, family=family, connectivity=connectivity,
        min_degree=min_degree, max_degree=max_degree, dual=dual,
        orientation_preserving=orientation_preserving,
        exact_connectivity=exact_connectivity,
    )
    return sum(1 for _ in options.maps())


__all__ = ["generate_planar_graphs", "count_planar_graphs"]
