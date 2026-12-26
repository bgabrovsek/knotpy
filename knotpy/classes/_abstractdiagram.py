"""Abstract base classes of planar diagrams, one for each type of nodes."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Hashable, Iterable
from functools import cached_property
from typing import Any

from knotpy.classes.node import Crossing, Node, Vertex, VirtualCrossing
from knotpy.classes.views import FilteredNodeView

__all__ = [
    "_NodeDiagram",
    "_CrossingDiagram",
    "_VirtualCrossingDiagram",
    "_VertexDiagram",
]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


class _NodeDiagram(ABC):
    """Diagram with nodes.

    Attributes:
        _nodes (dict[Hashable, Node]): Mapping from node identifiers to nodes.
        frozen (bool | str): True if the diagram is frozen, ``"locked"`` if it is locked.
    """

    _nodes: dict[Hashable, Node]
    frozen: bool | str = False

    @abstractmethod
    def add_node(self, node_for_adding: Hashable, create_using: type, degree: int | None = None, **attr: Any) -> None:
        """Add or update a node."""

    def is_frozen(self) -> bool:
        """Return True if the diagram is frozen or locked, see :func:`freeze`."""
        return bool(self.frozen)

    def is_locked(self) -> bool:
        """Return True if the diagram is locked, see :func:`lock`."""
        return self.frozen == "locked"


class _CrossingDiagram(_NodeDiagram):
    """Diagram with classical crossings."""

    @cached_property
    def crossings(self) -> FilteredNodeView:
        """View of the classical crossings."""
        return FilteredNodeView(self._nodes, node_type=Crossing)

    def add_crossing(self, crossing_for_adding: Hashable, **attr: Any) -> None:
        """Add or update a classical crossing.

        Args:
            crossing_for_adding: Crossing identifier.
            **attr: Crossing attributes (e.g., color).
        """
        self.add_node(crossing_for_adding, create_using=Crossing, **attr)

    def add_crossings_from(self, crossings_for_adding: Iterable[Hashable], **attr: Any) -> None:
        """Add or update multiple classical crossings with common attributes."""
        for crossing in crossings_for_adding:
            self.add_crossing(crossing, **attr)

    def sign(self, crossing: Hashable) -> int:
        """Return the sign (+1 or -1) of a crossing.

        Raises:
            TypeError: If the diagram is not oriented.
        """
        return self._nodes[crossing].sign()


class _VirtualCrossingDiagram(_NodeDiagram):
    """Diagram with virtual crossings."""

    @cached_property
    def virtual_crossings(self) -> FilteredNodeView:
        """View of the virtual crossings."""
        return FilteredNodeView(self._nodes, node_type=VirtualCrossing)

    def add_virtual_crossing(self, crossing_for_adding: Hashable, **attr: Any) -> None:
        """Add or update a virtual crossing.

        Args:
            crossing_for_adding: Crossing identifier.
            **attr: Crossing attributes (e.g., color).
        """
        self.add_node(crossing_for_adding, create_using=VirtualCrossing, **attr)

    def add_virtual_crossings_from(self, crossings_for_adding: Iterable[Hashable], **attr: Any) -> None:
        """Add or update multiple virtual crossings with common attributes."""
        for crossing in crossings_for_adding:
            self.add_virtual_crossing(crossing, **attr)


class _VertexDiagram(_NodeDiagram):
    """Diagram with vertices."""

    @cached_property
    def vertices(self) -> FilteredNodeView:
        """View of the vertices."""
        return FilteredNodeView(self._nodes, node_type=Vertex)

    def add_vertex(self, vertex_for_adding: Hashable, degree: int | None = None, **attr: Any) -> None:
        """Add or update a vertex.

        Args:
            vertex_for_adding: Vertex identifier.
            degree: Degree of a new vertex, 0 by default. The degree grows when arcs are added.
            **attr: Vertex attributes (e.g., color).
        """
        self.add_node(vertex_for_adding, create_using=Vertex, degree=degree, **attr)

    def add_vertices_from(self, vertices_for_adding: Iterable[Hashable], **attr: Any) -> None:
        """Add or update multiple vertices with common attributes."""
        for vertex in vertices_for_adding:
            self.add_vertex(vertex, **attr)
