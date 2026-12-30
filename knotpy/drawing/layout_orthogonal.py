"""Orthogonal layouts of diagrams, where arcs consist of horizontal and vertical segments with rounded corners.

The layout is computed in three steps:

1. The number of bends is minimized by a minimum cost flow, see R. Tamassia, "On embedding a graph in the grid with the
   minimum number of bends", SIAM J. Comput. 16 (1987). We get the shape: the angles at the nodes and the bends of arcs.
2. The faces are divided into rectangles by auxiliary segments.
3. The total length is minimized by two minimum cost flows, one for the horizontal and one for the vertical direction.
4. The auxiliary segments are removed, and the drawing is compacted alternately in both directions. This removes large
   empty areas that are needed only by the auxiliary segments, and makes all distances between parallel strands at
   least 1.

The arcs are represented by darts, i.e. arcs with a direction. The face of a dart is on its left side.
"""

from __future__ import annotations

__all__ = ["layout_orthogonal"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import math
from collections.abc import Hashable
from itertools import count

from knotpy.algorithms.disjoint_union import number_of_disjoint_components
from knotpy.algorithms.sanity import sanity_check
from knotpy.classes.endpoint import Arc, Endpoint
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.drawing._paths import _layout_from_paths, _straight_pair
from knotpy.drawing.layout_circle_packing import _external_face
from knotpy.utils.disjoint_union_set import DisjointSetUnion
from knotpy.utils.geometry import PolySegment
from knotpy.utils.min_cost_flow import min_cost_flow

# minimal lengths of segments, multiplied by _SCALE, since the minimum cost flow is exact for integers
_SCALE = 10
_ARC_LENGTH = 10
_PART_LENGTH = 5  # parts of arcs that are divided by auxiliary segments
_FRAME_LENGTH = 5  # auxiliary segments
_LEAF_LENGTH = 3  # sides of the square around a leaf

_CORNER_RADIUS = 0.4

# Length of the part of an arc that belongs to an endpoint. It is the same for all endpoints, since it is the largest
# possible gap at an under-passing. It is less than half of the shortest arc and does not reach the corners.
_ENDPOINT_LENGTH = 0.3


class _Darts:
    """Planar diagram given by darts, with functions for adding auxiliary nodes and arcs.

    Attributes:
        twin: Dictionary {dart: dart with the opposite direction}.
        node: Dictionary {dart: node where the dart starts}.
        rotation: Dictionary {node: list of darts that start at the node, in CCW order}.
        kind: Dictionary {dart: "arc", "part" (of an arc), "leaf", or "frame"}.
        angles: Dictionary {node: list of fixed angles between consecutive darts, in multiples of 90°}.
    """

    def __init__(self, k: Diagram):
        self._names = count()
        self.twin, self.node, self.rotation, self.kind, self.angles = {}, {}, {}, {}, {}
        self.dart_of = {ep: self._new_name() for ep in k.endpoints}
        for ep, dart in self.dart_of.items():
            self.twin[dart] = self.dart_of[k.twin(ep)]
            self.node[dart] = ep.node
            self.kind[dart] = "arc"
        for node in k.nodes:
            self.rotation[node] = [self.dart_of[ep] for ep in k.endpoints[node]]
            if isinstance(k.nodes[node], (Crossing, VirtualCrossing)):
                self.angles[node] = [1, 1, 1, 1]
            elif pair := _straight_pair(k, node):
                degree = k.degree(node)
                self.angles[node] = [2 if {i, (i + 1) % degree} == set(pair) else 1 for i in range(degree)]

    def _new_name(self):
        """Return a name that differs from the names of the nodes of the diagram."""
        return "_dart", next(self._names)

    def add_arc(self, node1: Hashable, node2: Hashable, kind: str) -> tuple:
        """Return two new darts between the nodes. They must be added to the rotations of the nodes."""
        dart1, dart2 = self._new_name(), self._new_name()
        self.twin[dart1], self.twin[dart2] = dart2, dart1
        self.node[dart1], self.node[dart2] = node1, node2
        self.kind[dart1] = self.kind[dart2] = kind
        return dart1, dart2

    def add_cycle(self, nodes: list[Hashable], kind: str) -> list:
        """Connect the nodes by a CCW cycle and return its CCW darts. The rotations of new nodes are created."""
        darts = [self.add_arc(v, w, kind) for v, w in zip(nodes, nodes[1:] + nodes[:1])]
        for i, node in enumerate(nodes):
            self.rotation.setdefault(node, []).extend([darts[i][0], darts[i - 1][1]])
        return [dart for dart, _ in darts]

    def subdivide(self, dart) -> Hashable:
        """Subdivide the arc of the dart by a new node. The first dart at the node continues the given dart."""
        node, twin, kind = self._new_name(), self.twin[dart], self.kind[dart]
        forward, backward = self._new_name(), self._new_name()
        for a, b in ((dart, backward), (twin, forward)):
            self.twin[a], self.twin[b] = b, a
            self.node[b], self.kind[b] = node, kind
        self.rotation[node] = [forward, backward]
        return node

    def successors(self) -> dict:
        """Return the dictionary {dart: next dart of the same face}."""
        result = {}
        for node, darts in self.rotation.items():
            for i, dart in enumerate(darts):
                result[self.twin[dart]] = darts[i - 1]
        return result

    def add_leaf_squares(self) -> None:
        """Make each leaf a corner of a small square, so that there are no angles of 360°."""
        for node in [node for node, darts in self.rotation.items() if len(darts) == 1]:
            self.add_cycle([node] + [self._new_name() for _ in range(3)], "leaf")

    def add_frame(self, dart) -> tuple[Hashable, object]:
        """Surround the diagram by a frame, connected to the arc of the given dart of the external face.

        All faces of the diagram become internal. Return the node that subdivides the arc and a dart of the new
        external face.
        """
        node = self.subdivide(dart)
        for part in self.rotation[node]:
            self.kind[part] = self.kind[self.twin[part]] = "part"
        side, *_ = self.add_cycle([self._new_name() for _ in range(4)], "frame")
        frame_node = self.subdivide(side)
        dart1, dart2 = self.add_arc(node, frame_node, "frame")
        self.rotation[node].insert(1, dart1)
        self.angles[node] = [1, 1, 2]  # the subdivided arc is straight at the node
        self.rotation[frame_node].insert(1, dart2)
        return node, self.twin[side]


def _cycles(successor: dict) -> list[list]:
    """Return the cycles of a permutation."""
    remaining = dict.fromkeys(successor)
    result = []
    while remaining:
        dart = next(iter(remaining))
        cycle = []
        while dart in remaining:
            del remaining[dart]
            cycle.append(dart)
            dart = successor[dart]
        result.append(cycle)
    return result


def _minimize_bends(darts: _Darts, external_dart) -> tuple[dict, dict]:
    """Return the angles and the bends with the minimal number of bends.

    Returns:
        tuple: Dictionary {dart: angle from the dart to the next dart in CCW order}, in multiples of 90°, and
            dictionary {dart: number of left bends along the dart}.
    """
    faces = _cycles(darts.successors())
    face_of = {dart: i for i, face in enumerate(faces) for dart in face}

    # Each angle is at least 1. A node distributes the rest of 360° among its faces, a face with n angles needs
    # n - 4 (or n + 4 if it is external). A bend moves one unit from the face on its left to the face on its right.
    supply = {("face", i): 4 - len(face) for i, face in enumerate(faces)}
    supply["face", face_of[external_dart]] -= 8
    edges, keys = [], []
    angles = {}
    for node, rotation in darts.rotation.items():
        fixed = darts.angles.get(node)
        for i, dart in enumerate(rotation):
            angles[dart] = fixed[i] if fixed else 1
            if fixed:
                supply["face", face_of[dart]] += fixed[i] - 1
            else:
                edges.append((("node", node), ("face", face_of[dart]), 0))
                keys.append((angles, dart))
        if not fixed:
            supply["node", node] = 4 - len(rotation)

    bends = dict.fromkeys(darts.twin, 0)
    for dart, twin in darts.twin.items():
        if face_of[dart] != face_of[twin]:
            cost = 0 if darts.kind[dart] == "frame" else 1
            edges.append((("face", face_of[twin]), ("face", face_of[dart]), cost))
            keys.append((bends, twin))

    flow, _ = min_cost_flow(supply, edges)
    for (dictionary, dart), value in zip(keys, flow):
        dictionary[dart] += value

    # opposite bends of the same arc are not needed
    for dart, twin in darts.twin.items():
        common = min(bends[dart], bends[twin])
        bends[dart] -= common
        bends[twin] -= common
    return angles, bends


class _Shape:
    """Faces of an orthogonal drawing, where all darts are straight.

    Attributes:
        next: Dictionary {dart: next dart of the same face}.
        turn: Dictionary {dart: turn at the end of the dart, 1 = left, 0 = straight, -1 = right}.
        twin: Dictionary {dart: dart with the opposite direction}.
        node: Dictionary {dart: node where the dart starts}.
        kind: Dictionary {dart: kind of the dart}.
        path_nodes: Dictionary {dart of the diagram: nodes and bends along the dart}.
    """

    def __init__(self, darts: _Darts, angles: dict, bends: dict):
        self._names = count()
        self.next, self.turn, self.twin, self.node, self.kind, self.path_nodes = {}, {}, {}, {}, {}, {}
        first, last = {}, {}

        # split the darts at bends
        for dart, twin in darts.twin.items():
            if dart in first:
                continue
            turns = [1] * bends[dart] + [-1] * bends[twin]
            nodes = [darts.node[dart], *(self._new_name() for _ in turns), darts.node[twin]]
            forward = [self._new_name() for _ in nodes[1:]]
            backward = [self._new_name() for _ in nodes[1:]]
            for i, (a, b) in enumerate(zip(forward, backward)):
                self.twin[a], self.twin[b] = b, a
                self.node[a], self.node[b] = nodes[i], nodes[i + 1]
                self.kind[a] = self.kind[b] = darts.kind[dart]
            for i, turn in enumerate(turns):
                self.next[forward[i]], self.turn[forward[i]] = forward[i + 1], turn
                self.next[backward[i + 1]], self.turn[backward[i + 1]] = backward[i], -turn
            first[dart], last[dart], first[twin], last[twin] = forward[0], forward[-1], backward[-1], backward[0]
            self.path_nodes[dart], self.path_nodes[twin] = nodes, nodes[::-1]

        for dart, following in darts.successors().items():
            self.next[last[dart]] = first[following]
            self.turn[last[dart]] = 2 - angles[following]
        self.first = first

    def _new_name(self):
        return "_shape", next(self._names)

    def _split(self, dart) -> tuple[Hashable, object]:
        """Subdivide a dart by a new node. Return the node and the second part of the dart."""
        twin = self.twin[dart]
        node, second, twin_second = self._new_name(), self._new_name(), self._new_name()
        for old, new in ((dart, second), (twin, twin_second)):
            self.node[new], self.kind[new] = node, self.kind[old]
            self.next[new], self.turn[new] = self.next[old], self.turn[old]
            self.next[old], self.turn[old] = new, 0
        self.twin[dart], self.twin[twin_second] = twin_second, dart
        self.twin[twin], self.twin[second] = second, twin
        return node, second

    def divide_into_rectangles(self, external_dart) -> None:
        """Divide the internal faces into rectangles.

        At each right turn, extend the dart straight ahead up to the first segment of the face that it hits.
        """
        external = set()
        dart = self.first[external_dart]
        while dart not in external:
            external.add(dart)
            dart = self.next[dart]

        remaining = [dart for dart in self.next if self.turn[dart] == -1 and dart not in external]
        while remaining:
            dart = remaining.pop()
            if self.turn[dart] != -1:
                continue
            following = front = self.next[dart]
            total = -1
            while total != 1:
                total += self.turn[front]
                front = self.next[front]

            front_twin = self.twin[front]
            node, second = self._split(front)
            twin_second = self.twin[front]
            if front_twin in external:
                external.add(twin_second)
            remaining += [d for d in (second, twin_second) if self.turn[d] == -1 and d not in external]

            forward, backward = self._new_name(), self._new_name()
            self.twin[forward], self.twin[backward] = backward, forward
            self.node[forward], self.node[backward] = self.node[following], node
            self.kind[forward] = self.kind[backward] = "frame"
            self.next[dart], self.turn[dart] = forward, 0
            self.next[forward], self.turn[forward] = second, 1
            self.next[front], self.turn[front] = backward, 1
            self.next[backward], self.turn[backward] = following, 1

    def positions(self) -> dict[Hashable, complex]:
        """Return the positions of the nodes and bends with the minimal total length of arcs."""
        # directions of the darts, 0 = right, 1 = up, 2 = left, 3 = down
        start = next(iter(self.next))
        direction = {start: 0}
        stack = [start]
        while stack:
            dart = stack.pop()
            for other, turn in ((self.next[dart], self.turn[dart]), (self.twin[dart], 2)):
                if other not in direction:
                    direction[other] = (direction[dart] + turn) % 4
                    stack.append(other)

        minimal_length = {"arc": _ARC_LENGTH, "part": _PART_LENGTH, "leaf": _LEAF_LENGTH, "frame": _FRAME_LENGTH}
        coordinates = []
        for axis in (0, 1):
            # nodes connected by perpendicular segments have the same coordinate
            classes = DisjointSetUnion(self.node.values())
            for dart, twin in self.twin.items():
                if direction[dart] == 1 - axis:
                    classes[self.node[dart]] = self.node[twin]
            class_of = {node: i for i, nodes in enumerate(classes.classes()) for node in nodes}

            # The dual problem of minimizing the length is a flow, the coordinates are its potentials.
            supply = dict.fromkeys(class_of.values(), 0)
            edges = []
            for dart, twin in self.twin.items():
                if direction[dart] == axis:
                    i, j = class_of[self.node[dart]], class_of[self.node[twin]]
                    edges.append((i, j, -minimal_length[self.kind[dart]]))
                    if self.kind[dart] != "frame":
                        supply[i] += 1
                        supply[j] -= 1
            _, potential = min_cost_flow(supply, edges)
            coordinates.append({node: -potential[i] / _SCALE for node, i in class_of.items()})

        return {node: complex(x, coordinates[1][node]) for node, x in coordinates[0].items()}


def _compact_axis(positions: dict[Hashable, complex], segments: list[tuple], axis: int) -> dict[Hashable, complex]:
    """Move the nodes in the direction of the axis, so that the total length of the segments is minimal.

    The order of any two strands that are perpendicular to the axis and face each other does not change, so the result
    is a drawing of the same diagram. The distance between them is at least 1.
    """
    along = {node: (z.real, z.imag)[axis] for node, z in positions.items()}
    across = {node: (z.imag, z.real)[axis] for node, z in positions.items()}

    # nodes connected by segments perpendicular to the axis move together
    classes = DisjointSetUnion(positions)
    for v, w in segments:
        if along[v] == along[w]:
            classes[v] = w
    strands = sorted((list(nodes) for nodes in classes.classes()), key=lambda nodes: along[nodes[0]])
    strand_of = {node: i for i, nodes in enumerate(strands) for node in nodes}
    place = [along[nodes[0]] for nodes in strands]
    low = [min(across[node] for node in nodes) for nodes in strands]
    high = [max(across[node] for node in nodes) for nodes in strands]

    edges = []
    before = []  # sets of strands that must be before the given strand, represented by bits
    for j in range(len(strands)):
        mask = 0
        for i in range(j - 1, -1, -1):
            if mask >> i & 1:  # follows from other edges
                continue
            if place[i] < place[j] and low[i] - high[j] < 1 - 1e-9 and low[j] - high[i] < 1 - 1e-9:
                edges.append((i, j, -1))
                mask |= before[i] | 1 << i
        before.append(mask)

    supply = dict.fromkeys(range(len(strands)), 0)
    for v, w in segments:
        i, j = sorted((strand_of[v], strand_of[w]))
        supply[i] += 1
        supply[j] -= 1
    _, potential = min_cost_flow(supply, edges)
    moved = {node: -potential[i] for node, i in strand_of.items()}
    return {node: complex(*((moved[node], z.imag) if axis == 0 else (z.real, moved[node])))
            for node, z in positions.items()}


def _compact(positions: dict[Hashable, complex], segments: list[tuple]) -> dict[Hashable, complex]:
    """Compact the drawing alternately in both directions, until the total length does not decrease anymore."""
    best = math.inf
    while True:
        new_positions = positions
        for axis in (0, 1):
            new_positions = _compact_axis(new_positions, segments, axis)
        length = sum(abs(new_positions[v] - new_positions[w]) for v, w in segments)
        if length >= best - 1e-6:
            return positions
        positions, best = new_positions, length


def _round_corners(points: list[complex], radius: float) -> PolySegment:
    """Return the polyline with corners replaced by quarter circles, where consecutive segments are perpendicular."""
    steps = 16
    result = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        size = min(radius, abs(a - b) / 2, abs(c - b) / 2)
        to_a, to_c = (a - b) / abs(a - b), (c - b) / abs(c - b)
        if abs((to_a * to_c.conjugate()).imag) < 1e-9:  # not a corner
            continue
        center = b + size * (to_a + to_c)
        result += [
            center - size * (math.cos(t) * to_c + math.sin(t) * to_a)
            for t in (math.pi / 2 * i / steps for i in range(steps + 1))
        ]
    return PolySegment(result + [points[-1]])


def _orthogonal_paths(
    k: Diagram, corner_radius: float = _CORNER_RADIUS
) -> tuple[dict[Hashable, complex], dict[Arc, tuple[Endpoint, PolySegment]]]:
    """Return the positions of the nodes and the paths of the arcs, see :mod:`knotpy.drawing._paths`.

    Raises:
        ValueError: If the diagram is not suitable for the orthogonal layout.
    """
    if any(k.degree(node) > 4 for node in k.nodes):
        raise ValueError('Orthogonal layout failed: the diagram has a node of degree more than 4, use layout="relaxed"')
    if number_of_disjoint_components(k) > 1:
        raise ValueError("Orthogonal layout failed: the diagram contains disjoint components")
    if not k.endpoints:
        return dict.fromkeys(k.nodes, 0j), {}

    external_ep = _external_face(k, list(k.faces))[0]
    darts = _Darts(k)
    external_dart = darts.twin[darts.dart_of[external_ep]]  # the arc ends at the endpoint of the face
    darts.add_leaf_squares()
    frame_node, external_dart_of_frame = darts.add_frame(external_dart)

    shape = _Shape(darts, *_minimize_bends(darts, external_dart_of_frame))
    shape.divide_into_rectangles(external_dart_of_frame)
    positions = shape.positions()

    arc_nodes = {}  # nodes and bends along the arcs
    for arc in k.arcs:
        dart = darts.dart_of[next(iter(arc))]
        nodes = list(shape.path_nodes[dart])
        if nodes[-1] == frame_node:  # continue on the other side of the node where the frame is connected
            forward, _, backward = darts.rotation[frame_node]
            other = forward if darts.twin[dart] == backward else backward
            nodes[-1:] = shape.path_nodes[other][1:]
        arc_nodes[arc] = nodes
    segments = [pair for nodes in arc_nodes.values() for pair in zip(nodes, nodes[1:])]
    positions = _compact({node: positions[node] for pair in segments for node in pair}, segments)

    # the longer side should be horizontal
    points = positions.values()
    if max(z.imag for z in points) - min(z.imag for z in points) > \
            max(z.real for z in points) - min(z.real for z in points):
        positions = {node: z * -1j for node, z in positions.items()}

    paths = {
        arc: (next(iter(arc)), _round_corners([positions[node] for node in nodes], corner_radius))
        for arc, nodes in arc_nodes.items()
    }
    return {node: positions[node] for node in k.nodes}, paths


def layout_orthogonal(k: Diagram, rotation: float = 0.0) -> dict:
    """Return the orthogonal layout of a connected diagram, with the minimal number of bends for its external face.

    The layout is a dictionary, where a node is given by a point (complex number), and an endpoint or an arc by a
    :class:`PolySegment`.

    Args:
        k: Connected diagram with nodes of degree at most 4. The external face can be given by the attribute
            ``external=True`` (or ``outer=True``) of its endpoints, by default it is a longest face.
        rotation: Rotation in degrees, counterclockwise.

    Raises:
        ValueError: If the diagram is not suitable for the orthogonal layout.

    Example:
        >>> import knotpy as kp
        >>> k = kp.knot("4_1")
        >>> layout = layout_orthogonal(k)
        >>> kp.draw_from_layout(k, layout, show=True)  # doctest: +SKIP
    """
    if not sanity_check(k):
        raise ValueError("Diagram is not a valid knotted diagram.")
    return _layout_from_paths(*_orthogonal_paths(k), rotation=rotation, endpoint_length=_ENDPOINT_LENGTH)
