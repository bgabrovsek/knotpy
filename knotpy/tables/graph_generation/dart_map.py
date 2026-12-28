"""Compact embedded graph with explicit darts and clockwise vertex rotations.

Darts ``2*e`` and ``2*e+1`` are the two ends of edge ``e``. An inactive
edge retains its IDs with origins ``-1``; local expansions can therefore
reuse the surviving rotation lists without renumbering their darts. This
representation distinguishes parallel edges and the two ends of a loop.
"""

from __future__ import annotations

__all__ = ["DartMap"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from dataclasses import dataclass
from typing import TypeAlias

from knotpy.algorithms.naming import generate_node_names
from knotpy.classes.planardiagram import PlanarDiagram

Face: TypeAlias = tuple[int, ...]


@dataclass(frozen=True, slots=True)
class DartMap:
    rotations: tuple[tuple[int, ...], ...]
    origins: tuple[int, ...]

    @classmethod
    def from_simple_rotations(cls, neighbors: tuple[tuple[int, ...], ...]) -> DartMap:
        """Construct a map from clockwise neighbor lists of a simple graph."""
        darts = {}
        origins = []
        for u, row in enumerate(neighbors):
            if len(set(row)) != len(row) or u in row:
                raise ValueError("Neighbor lists must describe a simple graph")
            for v in row:
                if v < 0 or v >= len(neighbors) or u not in neighbors[v]:
                    raise ValueError("Neighbor lists are not symmetric")
                if (u, v) not in darts:
                    dart = len(origins)
                    darts[u, v] = dart
                    darts[v, u] = dart ^ 1
                    origins.extend((u, v))
        graph = cls(tuple(tuple(darts[u, v] for v in row) for u, row in enumerate(neighbors)), tuple(origins))
        graph.validate()
        return graph

    @staticmethod
    def twin(dart: int) -> int:
        return dart ^ 1

    @property
    def order(self) -> int:
        return len(self.rotations)

    @property
    def size(self) -> int:
        return sum(origin >= 0 for origin in self.origins[::2])

    def degree(self, vertex: int) -> int:
        return len(self.rotations[vertex])

    def head(self, dart: int) -> int:
        return self.origins[dart ^ 1]

    def neighbors(self, vertex: int) -> tuple[int, ...]:
        return tuple(self.head(dart) for dart in self.rotations[vertex])

    def faces(self) -> tuple[Face, ...]:
        """Return face boundaries as directed-dart cycles."""
        seen: set[int] = set()
        faces = []
        for row in self.rotations:
            for first in row:
                if first in seen:
                    continue
                face = []
                dart = first
                while dart not in seen:
                    seen.add(dart)
                    face.append(dart)
                    opposite = dart ^ 1
                    endpoint = self.origins[opposite]
                    around = self.rotations[endpoint]
                    dart = around[(around.index(opposite) + 1) % len(around)]
                if dart != first:
                    raise ValueError("Invalid rotation system")
                faces.append(tuple(face))
        return tuple(faces)

    def face_vertices(self, face: Face) -> tuple[int, ...]:
        return tuple(self.origins[dart] for dart in face)

    def dual(self) -> DartMap:
        """Return the clockwise dual, retaining each primal edge ID."""
        faces = self.faces()
        origins = [-1] * len(self.origins)
        for vertex, face in enumerate(faces):
            for dart in face:
                origins[dart] = vertex
        return DartMap(tuple(tuple(reversed(face)) for face in faces), tuple(origins))

    def delete_edges(self, *darts: int) -> DartMap:
        rows = [list(row) for row in self.rotations]
        origins = list(self.origins)
        for dart in darts:
            opposite = dart ^ 1
            if origins[dart] < 0 or origins[opposite] < 0:
                raise ValueError("Edge is already inactive")
            rows[origins[dart]].remove(dart)
            rows[origins[opposite]].remove(opposite)
            origins[dart] = origins[opposite] = -1
        return DartMap(tuple(map(tuple, rows)), tuple(origins))

    def insert_vertex_in_face(self, face: Face) -> DartMap:
        """Join a new vertex to every corner of a simple face."""
        vertices = self.face_vertices(face)
        if len(set(vertices)) != len(vertices):
            raise ValueError("Face boundary is not simple")
        rows = [list(row) for row in self.rotations]
        origins = list(self.origins)
        new_vertex = len(rows)
        new_row = []
        for i, vertex in enumerate(vertices):
            incoming = face[i - 1] ^ 1
            following = face[i]
            row = rows[vertex]
            at = row.index(incoming)
            if row[(at + 1) % len(row)] != following:
                raise ValueError("Invalid face boundary")
            outgoing = len(origins)
            origins.extend((vertex, new_vertex))
            row.insert(at + 1, outgoing)
            new_row.append(outgoing ^ 1)
        rows.append(list(reversed(new_row)))
        return DartMap(tuple(map(tuple, rows)), tuple(origins))

    def delete_vertex(self, vertex: int) -> DartMap:
        """Delete a vertex and all incident edges, then compact vertex IDs."""
        reduced = self.delete_edges(*dict.fromkeys(dart & ~1 for dart in self.rotations[vertex]))
        rows = list(reduced.rotations)
        del rows[vertex]
        origins = tuple(origin - (origin > vertex) if origin >= 0 else -1 for origin in reduced.origins)
        return DartMap(tuple(rows), origins)

    def add_diagonal(
        self, face: Face, i: int, j: int, *, allow_parallel: bool = False, allow_loop: bool = False
    ) -> DartMap:
        """Split a face by joining two of its nonadjacent corners."""
        vertices = self.face_vertices(face)
        u, v = vertices[i], vertices[j]
        if (u == v and not allow_loop) or (u != v and not allow_parallel and v in self.neighbors(u)):
            raise ValueError("Diagonal would create a loop or parallel edge")
        rows = [list(row) for row in self.rotations]
        origins = self.origins + (u, v)
        new_dart = len(self.origins)
        if u == v:
            row = rows[u]
            positions = [(row.index(face[index - 1] ^ 1) + 1, dart) for index, dart in
                         ((i, new_dart), (j, new_dart ^ 1))]
            for position, dart in sorted(positions, reverse=True):
                row.insert(position, dart)
        else:
            for index, dart in ((i, new_dart), (j, new_dart ^ 1)):
                vertex = vertices[index]
                incoming = face[index - 1] ^ 1
                row = rows[vertex]
                row.insert(row.index(incoming) + 1, dart)
        return DartMap(tuple(map(tuple, rows)), origins)

    def to_diagram(self) -> PlanarDiagram:
        """Convert to KnotPy, reversing clockwise rows to its CCW positions. The vertices are named a, b, c, ..."""
        diagram = PlanarDiagram()
        names = generate_node_names(self.order)
        positions = {}
        for vertex, row in enumerate(self.rotations):
            diagram.add_vertex(names[vertex], degree=len(row))
            for position, dart in enumerate(reversed(row)):
                positions[dart] = (names[vertex], position)
        for dart in range(0, len(self.origins), 2):
            if self.origins[dart] >= 0:
                diagram.set_arc((positions[dart], positions[dart ^ 1]))
        return diagram

    @classmethod
    def from_diagram(cls, diagram: PlanarDiagram) -> DartMap:
        """Read a KnotPy vertex diagram, preserving loops and parallel edges."""
        if len(diagram.vertices) != len(diagram):
            raise ValueError("Only diagrams containing vertices are supported")
        names = list(diagram.nodes)
        index = {name: i for i, name in enumerate(names)}
        darts = {}
        origins = []
        rows = []
        for name in names:
            row = []
            for position in reversed(range(diagram.degree(name))):
                endpoint = (name, position)
                if endpoint not in darts:
                    twin = diagram.twin(endpoint)
                    other = (twin.node, twin.position)
                    dart = len(origins)
                    darts[endpoint] = dart
                    darts[other] = dart ^ 1
                    origins.extend((index[name], index[other[0]]))
                row.append(darts[endpoint])
            rows.append(tuple(row))
        return cls(tuple(rows), tuple(origins))

    def validate(self) -> None:
        """Check paired incidence and the sphere Euler characteristic."""
        if len(self.origins) % 2:
            raise ValueError("Unpaired dart")
        used = {}
        for vertex, row in enumerate(self.rotations):
            for dart in row:
                if dart < 0 or dart in used or dart >= len(self.origins) or self.origins[dart] != vertex:
                    raise ValueError("Invalid dart incidence")
                used[dart] = vertex
        if any(origin >= self.order for origin in self.origins):
            raise ValueError("Dart refers to a nonexistent vertex")
        for dart in range(0, len(self.origins), 2):
            if (dart in used) != ((dart ^ 1) in used):
                raise ValueError("Unpaired active edge")
            if (dart in used) != (self.origins[dart] >= 0 and self.origins[dart ^ 1] >= 0):
                raise ValueError("Inactive dart in rotation")
        if self.size and self.order - self.size + len(self.faces()) != 2:
            raise ValueError("Embedding is not on the sphere")
