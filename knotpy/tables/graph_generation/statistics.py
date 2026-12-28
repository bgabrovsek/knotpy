"""Statistics for generated Plantri output, including marked disk classes."""

from __future__ import annotations

__all__ = ["OutputStatistics", "format_statistics"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from knotpy.classes.planardiagram import PlanarDiagram

from .disktriangulations import _marked_code
from .symmetry import _marked_map
from .triangulations import Code, _canonical


@dataclass(slots=True)
class OutputStatistics:
    """Accumulate counts for the graphs actually accepted by a writer."""

    total: int = 0
    vertices: int | None = None
    by_outer_size: Counter[int] = field(default_factory=Counter)
    by_edges: Counter[int] = field(default_factory=Counter)
    _classes: set[Code] = field(default_factory=set, repr=False)
    _outer_classes: dict[int, set[Code]] = field(default_factory=lambda: defaultdict(set), repr=False)
    _edge_classes: dict[int, set[Code]] = field(default_factory=lambda: defaultdict(set), repr=False)

    @property
    def isomorphism_classes(self) -> int:
        """Number of mirror-identifying embedded-map classes."""
        return len(self._classes)

    @property
    def classes_by_outer_size(self) -> dict[int, int]:
        return {size: len(codes) for size, codes in self._outer_classes.items()}

    @property
    def classes_by_edges(self) -> dict[int, int]:
        return {edges: len(codes) for edges, codes in self._edge_classes.items()}

    def record(self, diagram: PlanarDiagram, *, dual: bool = False) -> None:
        """Include a generated diagram; all measurements refer to its primal."""
        graph, outer = _marked_map(diagram)
        if dual and outer is None:
            graph = graph.dual()
        if self.vertices is None:
            self.vertices = graph.order
        elif self.vertices != graph.order:
            raise ValueError("statistics cannot mix primal vertex orders")
        code = _marked_code(graph, outer, False) if outer is not None else _canonical(graph)
        self.total += 1
        self._classes.add(code)
        if outer is not None:
            size = len(outer)
            self.by_outer_size[size] += 1
            self._outer_classes[size].add(code)
        else:
            edges = graph.size
            self.by_edges[edges] += 1
            self._edge_classes[edges].add(code)


def format_statistics(
    statistics: OutputStatistics, *, family: str, orientation_preserving: bool = False,
) -> str:
    """Format the additional lines Plantri prints for ``-v``."""
    lines = []
    if family in ("disk_triangulation", "disk_quadrangulation", "general_disk_quadrangulation"):
        for size, count in sorted(statistics.by_outer_size.items()):
            suffix = (f" ({statistics.classes_by_outer_size[size]} classes)"
                      if orientation_preserving else "")
            lines.append(f" With {size:2d}-gon: {count}{suffix}")
    elif family in ("polytope", "bipartite_polytope"):
        for edges, count in sorted(statistics.by_edges.items()):
            faces = edges - statistics.vertices + 2
            suffix = (f" ({statistics.classes_by_edges[edges]} classes)"
                      if orientation_preserving else "")
            lines.append(f" With {edges:2d} edges and {faces:2d} faces: {count}{suffix}")
    if orientation_preserving:
        lines.append(f"{statistics.isomorphism_classes} isomorphism classes")
    return "\n".join(lines)
