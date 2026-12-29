"""Relaxed layouts of diagrams, where arcs are smooth curves that repel each other.

The diagram is treated as a physical system. Each arc is an elastic wire, given by a sequence of points, and nodes are
points where the wires are joined. We start from another layout of the diagram and move the points in the direction of
the forces until they are in balance.

Start. The first layout is the circle packing. In large diagrams, the smallest parts of a circle packing are too small
to grow in a reasonable number of steps, so we start from the orthogonal layout if all nodes have degree at most 4. The
points are placed evenly along the arcs, at distance approximately _BEAD_DISTANCE.

Forces. The following forces act on the points:

- Tension: consecutive points attract each other, so arcs tend to be short.
- Stiffness: three consecutive points tend to be on a line, so arcs tend to be straight. This also holds for the points
  before and after a crossing on the same strand, so strands pass smoothly through crossings.
- Repulsion of curves: a point and a segment of a curve that are closer than _CURVE_REPULSION_DISTANCE repel each other.
  The force grows as 1 / distance^2, so small parts of the diagram grow. Points and segments that are neighbours along
  the curves are ignored.
- Repulsion of nodes: nodes that are closer than _NODE_REPULSION_DISTANCE repel each other.
- Growth of loops and bigons: a loop, or the boundary of a bigon, that is shorter than _LOOP_LENGTH gets longer.
  Otherwise, the tension could shrink it.
- Angles: the angles between consecutive arcs at a node tend to be equal. If two of the three arcs at a node form a
  smooth strand, the angles tend to be 180, 90, and 90 degrees.

Step. In each step, the points move by _TIME_STEP * force, there is no velocity (gradient descent). The tension and the
stiffness are linear functions of the points and are very strong for close points, so they are computed at the new
positions (implicit Euler method), i.e. we solve a linear system, which is stable also for long steps. The other forces
are computed at the old positions. After every _RESAMPLE_STEPS steps, the points are again placed evenly along the arcs,
since the lengths of the arcs change.

The diagram does not change. A point moves by at most a fraction of its distance to the closest other curve. We also
check that the curves intersect only at nodes and that the cyclic order of the arcs at each node is the same. If this
does not hold after a step, the step is halved until it does.

End. After at least _MIN_STEPS steps, we stop when no point moves by more than _MIN_MOVEMENT, or after _MAX_STEPS steps.
The final arcs are smooth curves through the points (Catmull-Rom splines).

The time of a step grows approximately with the square of the number of points, and the time of placing the points again
with its cube, since we invert a matrix.
"""

from __future__ import annotations

__all__ = ["layout_relaxed"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import math
from collections.abc import Hashable

from knotpy.algorithms.disjoint_union import number_of_disjoint_components
from knotpy.algorithms.sanity import sanity_check
from knotpy.algorithms.topology import is_unknot
from knotpy.classes.endpoint import Arc, Endpoint
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.drawing._paths import _layout_from_paths, _straight_pair
from knotpy.drawing._support import _add_support_arcs, _visible
from knotpy.drawing.layout_circle_packing import layout_circle_packing
from knotpy.drawing.layout_orthogonal import _orthogonal_paths
from knotpy.utils.geometry import CircularArc, PolySegment, Segment

_BEAD_DISTANCE = 0.3  # distance between consecutive points on a curve
_MIN_SEGMENTS = 4  # minimal number of segments of an arc
_TIME_STEP = 0.04
_TENSION = 1.0
_STIFFNESS = 0.5
_CURVE_REPULSION = 1.2
_CURVE_REPULSION_DISTANCE = 1.3
_NODE_REPULSION = 3.0
_NODE_REPULSION_DISTANCE = 1.6
_LOOP_LENGTH = 5.0  # shorter loops and boundaries of bigons grow
_ANGLE_FORCE = 2.0
_MAX_STEPS = 300
_MIN_STEPS = 60
_MIN_MOVEMENT = 0.002  # stop if no point moves more than this
_RESAMPLE_STEPS = 4  # the points are distributed again after this number of steps
_SMOOTH_STEPS = 6  # number of segments between two points of the final curve

_LARGE_DIAGRAM = 16  # from this number of nodes on, start from the orthogonal layout if possible


def _sample(element: CircularArc | Segment, number_of_points: int = 24) -> list[complex]:
    """Return evenly spaced points on an element of a circle packing layout."""
    parameters = [i / (number_of_points - 1) for i in range(number_of_points)]
    if isinstance(element, CircularArc):
        return [element(element.theta1 + t * element.angle()) for t in parameters]
    return [element.A + t * (element.B - element.A) for t in parameters]


def _circle_packing_paths(k: Diagram) -> tuple[dict[Hashable, complex], dict[Arc, tuple[Endpoint, PolySegment]]]:
    """Return the positions of the nodes and the paths of the arcs in the circle packing layout.

    The size is changed so that it is suitable for the relaxation.
    """
    supported_k = _add_support_arcs(k)
    layout = layout_circle_packing(supported_k)

    paths = {}
    for arc in k.arcs:
        ep1, _ = arc
        # support arcs do not change the cyclic order of the visible endpoints
        ep = [ep for ep in supported_k.endpoints[ep1.node] if _visible(ep)][ep1.position]
        points = [layout[ep1.node]]
        while True:
            twin = supported_k.twin(ep)
            for key in (ep, supported_k.arcs[ep], twin):
                if layout.get(key) is not None:
                    part = _sample(layout[key])
                    if abs(part[0] - points[-1]) > abs(part[-1] - points[-1]):
                        part.reverse()
                    points += part
            if _visible(supported_k.nodes[twin.node]):
                break
            ep = next(e for e in supported_k.endpoints[twin.node] if _visible(e) and e != twin)
        paths[arc] = ep1, points + [layout[twin.node]]

    x = [point.real for _, points in paths.values() for point in points]
    y = [point.imag for _, points in paths.values() for point in points]
    scale = 2 * max(1.0, math.sqrt(len(k))) / max(max(x) - min(x), max(y) - min(y))
    return (
        {node: layout[node] * scale for node in k.nodes},
        {arc: (ep, PolySegment([point * scale for point in points])) for arc, (ep, points) in paths.items()},
    )


def _target_angles(k: Diagram, node: Hashable) -> list[float]:
    """Return the ideal angles between consecutive endpoints of the node."""
    degree = k.degree(node)
    pair = None if isinstance(k.nodes[node], (Crossing, VirtualCrossing)) else _straight_pair(k, node)
    if pair and degree == 3:
        return [math.pi if {i, (i + 1) % 3} == set(pair) else math.pi / 2 for i in range(3)]
    return [2 * math.pi / degree] * degree


def _opposite_positions(k: Diagram, node: Hashable) -> list[tuple[int, int]]:
    """Return the pairs of positions that form smooth strands through the node."""
    if isinstance(k.nodes[node], (Crossing, VirtualCrossing)):
        return [(0, 2), (1, 3)]
    pair = _straight_pair(k, node)
    return [pair] if pair else []


class _Relaxation:
    """Points on the curves of a diagram and the forces between them.

    The first points are the nodes of the diagram, in the same order.

    Attributes:
        z: Array of points (complex numbers).
        paths: Dictionary {arc: (endpoint, list of indices of the points)}.
        neighbours: Dictionary {endpoint: index of the first point after the node}.
    """

    def __init__(self, k: Diagram, positions: dict, paths: dict):
        import numpy as np  # imported here to keep the import of knotpy fast

        self.np = np
        self.k = k
        self.index = {node: i for i, node in enumerate(k.nodes)}
        self.straight = [
            (k.endpoints[node, i], node, k.endpoints[node, j])
            for node in k.nodes for i, j in _opposite_positions(k, node)
        ]
        self.corners = [
            (k.endpoints[node, i], node, k.endpoints[node, (i + 1) % k.degree(node)], angle)
            for node in k.nodes if k.degree(node) > 1 for i, angle in enumerate(_target_angles(k, node))
        ]
        self.bigons = [face for face in k.faces if len(face) == 2 and k.arcs[face[0]] != k.arcs[face[1]]]
        self.z = np.array([positions[node] for node in k.nodes], dtype=complex)
        self.curves = {arc: (ep, np.array(path.points)) for arc, (ep, path) in paths.items()}
        self.resample(_BEAD_DISTANCE)

    def resample(self, bead_distance: float) -> None:
        """Distribute the points evenly along the curves and prepare the data that depends on their number."""
        np = self.np
        nodes = self.z[:len(self.k)]
        points = list(nodes)
        self.paths, self.neighbours = {}, {}
        segments, triplets = [], []
        for arc, (ep1, curve) in self.curves.items():
            ep2 = next(ep for ep in arc if ep != ep1)
            distance = np.concatenate([[0], np.cumsum(np.abs(np.diff(curve)))])
            n = max(_MIN_SEGMENTS, round(distance[-1] / bead_distance))
            t = np.linspace(0, distance[-1], n + 1)[1:-1]
            indices = [self.index[ep1.node], *range(len(points), len(points) + n - 1), self.index[ep2.node]]
            points += list(np.interp(t, distance, curve.real) + 1j * np.interp(t, distance, curve.imag))
            self.paths[arc] = ep1, indices
            self.neighbours[ep1], self.neighbours[ep2] = indices[1], indices[-2]
            segments += zip(indices, indices[1:])
            triplets += zip(indices, indices[1:], indices[2:])
        triplets += [
            (self.neighbours[ep1], self.index[node], self.neighbours[ep2]) for ep1, node, ep2 in self.straight
        ]

        self.loops = [np.array(indices) for _, indices in self.paths.values() if indices[0] == indices[-1]]
        for ep1, ep2 in self.bigons:
            (start1, path1), (start2, path2) = (self.paths[self.k.arcs[ep]] for ep in (ep1, ep2))
            path1 = path1 if start1 != ep1 else path1[::-1]  # both paths end at the endpoint of the face
            path2 = path2 if start2 != ep2 else path2[::-1]
            self.loops.append(np.array(path1 + path2[1:]))
        self.z = np.array(points)
        self.segments = np.array(segments)
        size = len(points)
        start, end = self.segments.T

        # The tension and the stiffness are linear, so that we can use a stable implicit step.
        laplacian = np.zeros((size, size))
        np.add.at(laplacian, (start, start), 1)
        np.add.at(laplacian, (end, end), 1)
        np.add.at(laplacian, (start, end), -1)
        np.add.at(laplacian, (end, start), -1)
        second_difference = np.zeros((len(triplets), size))
        for i, (a, b, c) in enumerate(triplets):
            second_difference[i, a] += 1
            second_difference[i, b] -= 2
            second_difference[i, c] += 1
        matrix = _TENSION / bead_distance * laplacian
        matrix += _STIFFNESS / bead_distance ** 3 * second_difference.T @ second_difference
        self.implicit_step = np.linalg.inv(np.eye(size) + _TIME_STEP * matrix)

        # a point is not repelled by segments that are at most three steps away along the curves
        adjacent = laplacian != 0
        near = adjacent @ adjacent @ adjacent
        self.ignored = near[:, start] | near[:, end]
        self.shares_point = np.arange(size)[:, None] == start
        self.shares_point |= np.arange(size)[:, None] == end
        self.disjoint_segments = ~(self.shares_point[start] | self.shares_point[end])

        self.corner_indices = np.array(
            [(self.neighbours[ep1], self.index[node], self.neighbours[ep2]) for ep1, node, ep2, _ in self.corners],
            dtype=int,
        ).reshape(-1, 3)
        self.corner_angles = np.array([angle for *_, angle in self.corners])

    def _closest_points(self) -> tuple:
        """Return the closest point to each point on each segment, and its parameter from 0 to 1."""
        np = self.np
        a, b = self.z[self.segments[:, 0]], self.z[self.segments[:, 1]]
        direction = b - a
        squared_length = np.maximum(np.abs(direction) ** 2, 1e-30)
        t = np.clip(((self.z[:, None] - a) * direction.conj()).real / squared_length, 0, 1)
        return a + t * direction, t

    def _forces(self, closest, t):
        """Return the forces, except the tension and the stiffness."""
        np = self.np
        z = self.z
        start, end = self.segments.T

        # repulsion between points and segments
        difference = z[:, None] - closest
        distance = np.abs(difference)
        active = (distance < _CURVE_REPULSION_DISTANCE) & (distance > 0) & ~self.ignored
        distance = np.where(active, distance, 1.0)
        size = _CURVE_REPULSION * _BEAD_DISTANCE ** 2 * (1 / distance ** 2 - 1 / _CURVE_REPULSION_DISTANCE ** 2)
        repulsion = np.where(active, difference / distance * size, 0)
        force = repulsion.sum(axis=1)
        np.add.at(force, start, -(repulsion * (1 - t)).sum(axis=0))
        np.add.at(force, end, -(repulsion * t).sum(axis=0))

        # repulsion between nodes
        n = len(self.k)
        difference = z[:n, None] - z[None, :n]
        distance = np.abs(difference)
        active = (distance < _NODE_REPULSION_DISTANCE) & (distance > 0)
        distance = np.where(active, distance, 1.0)
        size = _NODE_REPULSION * (_NODE_REPULSION_DISTANCE / distance - 1)
        force[:n] += np.where(active, difference / distance * size, 0).sum(axis=1)

        # growth of loops and bigons
        for loop in self.loops:
            direction = np.diff(z[loop])
            length = np.abs(direction)
            pressure = _NODE_REPULSION * max(_LOOP_LENGTH / length.sum() - 1, 0)
            push = pressure * direction / np.maximum(length, 1e-15)
            np.add.at(force, loop[1:], push)
            np.add.at(force, loop[:-1], -push)

        # angles at nodes
        a, b, c = self.corner_indices.T
        u, v = z[a] - z[b], z[c] - z[b]
        size = _ANGLE_FORCE * (self.corner_angles - np.angle(v / u) % (2 * np.pi))
        force_a, force_c = -1j * u / np.abs(u) * size, 1j * v / np.abs(v) * size
        np.add.at(force, a, force_a)
        np.add.at(force, c, force_c)
        np.add.at(force, b, -force_a - force_c)
        return force

    def is_plane(self, z=None) -> bool:
        """Return True if the curves intersect only at nodes and the arcs at nodes are in the right cyclic order.

        Args:
            z: Array of points, by default the current ones.
        """
        np = self.np
        z = self.z if z is None else z
        a, b, c = self.corner_indices.T
        angles = np.zeros(len(self.k))
        np.add.at(angles, b, np.angle((z[c] - z[b]) / (z[a] - z[b])) % (2 * np.pi))
        if (angles > 2 * np.pi + 0.01).any():
            return False

        a, b = z[self.segments[:, 0]], z[self.segments[:, 1]]
        direction = (b - a)[:, None].conj()
        side_a = (direction * (a - a[:, None])).imag
        side_b = (direction * (b - a[:, None])).imag
        separated = side_a * side_b < 0
        return not (separated & separated.T & self.disjoint_segments).any()

    def step(self) -> float:
        """Move the points and return the largest movement."""
        np = self.np
        closest, t = self._closest_points()
        movement = self.implicit_step @ (self.z + _TIME_STEP * self._forces(closest, t)) - self.z

        # points and segments should not come too close to each other
        distance = np.where(self.shares_point, np.inf, np.abs(self.z[:, None] - closest))
        clearance = distance.min(axis=1)
        for ends in self.segments.T:
            np.minimum.at(clearance, ends, distance.min(axis=0))
        movement *= np.minimum(1, 0.35 * clearance / np.maximum(np.abs(movement), 1e-15))

        for _ in range(12):
            if self.is_plane(self.z + movement):
                break
            movement /= 2
        else:
            return 0.0

        self.z = self.z + movement
        self.curves = {arc: (ep, self.z[indices]) for arc, (ep, indices) in self.paths.items()}
        return float(np.abs(movement).max())

    def run(self) -> None:
        """Move the points until they are in balance, or until the maximal number of steps."""
        for i in range(1, _MAX_STEPS + 1):
            movement = self.step()
            if i >= _MIN_STEPS and movement < _MIN_MOVEMENT:
                break
            if i % _RESAMPLE_STEPS == 0 and i < _MAX_STEPS:
                previous = dict(self.__dict__)
                self.resample(_BEAD_DISTANCE)
                if not self.is_plane():  # the points are too sparse to describe the new curves
                    self.__dict__ = previous

    def smooth_paths(self) -> dict[Arc, tuple[Endpoint, PolySegment]]:
        """Return the paths of the arcs, smooth curves through the points (Catmull-Rom splines)."""
        np = self.np
        # the point before the node, for strands that are smooth at the node
        before = {}
        for ep1, _, ep2 in self.straight:
            before[ep1], before[ep2] = self.neighbours[ep2], self.neighbours[ep1]

        result = {}
        t = (np.arange(_SMOOTH_STEPS) / _SMOOTH_STEPS)[:, None]
        for arc, (ep1, indices) in self.paths.items():
            ep2 = next(ep for ep in arc if ep != ep1)
            p = self.z[indices]
            first, last = 2 * p[0] - p[1], 2 * p[-1] - p[-2]
            if ep1 in before:
                direction = self.z[before[ep1]] - p[0]
                first = p[0] + direction / abs(direction) * abs(p[1] - p[0])
            if ep2 in before:
                direction = self.z[before[ep2]] - p[-1]
                last = p[-1] + direction / abs(direction) * abs(p[-2] - p[-1])
            q = np.concatenate([[first], p, [last]])
            p0, p1, p2, p3 = q[:-3], q[1:-2], q[2:-1], q[3:]
            curve = p1 + 0.5 * t * (p2 - p0 + t * (2 * p0 - 5 * p1 + 4 * p2 - p3 + t * (3 * p1 - p0 - 3 * p2 + p3)))
            result[arc] = ep1, PolySegment([*curve.T.ravel(), p[-1]])
        return result


def _initial_relaxation(k: Diagram) -> _Relaxation:
    """Return the points from which the relaxation starts.

    In a circle packing, the smallest parts of a diagram can be too small to grow in a reasonable number of steps, or
    even smaller than the distance between points. In this case, start from the orthogonal layout, if it exists.
    """
    has_orthogonal_layout = all(k.degree(node) <= 4 for node in k.nodes)
    if len(k) < _LARGE_DIAGRAM or not has_orthogonal_layout:
        relaxation = _Relaxation(k, *_circle_packing_paths(k))
        if relaxation.is_plane() or not has_orthogonal_layout:
            return relaxation
    return _Relaxation(k, *_orthogonal_paths(k))


def _relaxed_paths(k: Diagram) -> tuple[dict[Hashable, complex], dict[Arc, tuple[Endpoint, PolySegment]]]:
    """Return the positions of the nodes and the paths of the arcs, see :mod:`knotpy.drawing._paths`."""
    if number_of_disjoint_components(k) > 1:
        raise ValueError("Relaxed layout failed: the diagram contains disjoint components")
    if not k.endpoints:
        return dict.fromkeys(k.nodes, 0j), {}
    if is_unknot(k):
        node, = k.nodes
        arc, = k.arcs
        circle = PolySegment(_sample(CircularArc(0j, 1, 0, 2 * math.pi - 1e-9), 97)[:-1] + [1 + 0j])
        return {node: 1 + 0j}, {arc: (k.endpoints[node, 0], circle)}

    relaxation = _initial_relaxation(k)
    relaxation.run()
    return dict(zip(k.nodes, map(complex, relaxation.z))), relaxation.smooth_paths()


def layout_relaxed(k: Diagram, rotation: float = 0.0) -> dict:
    """Return the relaxed layout of a connected diagram, where nodes can have any degree.

    The layout is a dictionary, where a node is given by a point (complex number), and an endpoint or an arc by a
    :class:`PolySegment`. The relaxation starts from the circle packing layout, or, for large diagrams with nodes of
    degree at most 4, from the orthogonal layout.

    Args:
        k: Connected diagram. The external face can be given by the attribute ``external=True`` (or ``outer=True``) of
            its endpoints, by default it is a longest face.
        rotation: Rotation in degrees, counterclockwise.

    Raises:
        ValueError: If the diagram is not valid or not connected.

    Example:
        >>> import knotpy as kp
        >>> k = kp.knot("4_1")
        >>> layout = layout_relaxed(k)
        >>> kp.draw_from_layout(k, layout, show=True)  # doctest: +SKIP
    """
    if not sanity_check(k):
        raise ValueError("Diagram is not a valid knotted diagram.")
    return _layout_from_paths(*_relaxed_paths(k), rotation=rotation)
