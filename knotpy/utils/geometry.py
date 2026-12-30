"""Numerical geometry in the complex plane.

Circles, circular arcs, lines, segments and polylines, with intersections (operator ``*``),
bisectors, tangents and perpendicular arcs. Points are complex numbers, angles are in radians.
"""

from __future__ import annotations

import cmath
import math

__all__ = [
    "Circle",
    "CircularArc",
    "Line",
    "Segment",
    "PolySegment",
    "antipode",
    "arc_from_diameter",
    "perpendicular_line",
    "bisect",
    "tangent_line",
    "middle",
    "bisector",
    "is_angle_between",
    "perpendicular_arc_through_point",
    "perpendicular_arc",
    "circle_through_points",
    "weighted_circle_center_mean",
    "split",
]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"


DIAMETER_ERROR = 0.0001       # tolerance for testing whether a point lies on a curve
MIN_SEGMENT_SIZE = 1E-8       # smallest distance still considered a segment
MIN_DETERMINANT = 1E-8        # tolerance for treating lines as parallel
CIRCLE_DISTANCE_ERROR = 1E-6  # tolerance for tangency


class Circle:
    """Circle in the complex plane.

    The intersection ``circle * other`` with a circle or a line is a list of 0, 1 or 2 points.

    Attributes:
        center (complex): Center of the circle.
        radius (float): Radius of the circle.
    """

    def __init__(self, center: complex, radius: float):
        self.center = center
        self.radius = radius

    def __contains__(self, point: complex) -> bool:
        """Return True if the point lies on the circle (not inside), up to ``DIAMETER_ERROR``."""
        return abs(abs(point - self.center) - self.radius) <= DIAMETER_ERROR

    def __mul__(self, other):
        """Return the list of intersection points with a circle or a line."""
        if isinstance(other, Circle):
            return _intersection_circle_circle(self, other)
        if isinstance(other, Line):
            return _intersection_circle_line(self, other)
        raise TypeError(f"Intersection of a circle and {type(other)} not supported")

    def length(self) -> float:
        """Return the circumference."""
        return 2 * math.pi * self.radius

    def __call__(self, angle1, angle2):
        """Return the CCW arc of the circle from ``angle1`` to ``angle2``."""
        return CircularArc(self.center, self.radius, angle1, angle2)

    def __str__(self):
        return f"Circle at {self.center:.5f} with radius {self.radius:.5f}"


class CircularArc(Circle):
    """Circular arc running CCW from the angle ``theta1`` to the angle ``theta2``.

    Attributes:
        theta1 (float): Start angle in [0, 2π).
        theta2 (float): End angle in [0, 2π).
    """

    def __init__(self, center, radius, theta1, theta2):
        self.theta1 = theta1 % (2 * math.pi)
        self.theta2 = theta2 % (2 * math.pi)
        super().__init__(center, radius)

    def __contains__(self, point):
        """Return True if the point lies on the arc (endpoints included), up to ``DIAMETER_ERROR``."""
        if not super().__contains__(point):
            return False
        if is_angle_between(self.theta1, cmath.phase(point - self.center), self.theta2):
            return True
        return min(abs(point - self.A), abs(point - self.B)) <= DIAMETER_ERROR

    def angle(self) -> float:
        """Return the central angle in [0, 2π)."""
        return (self.theta2 - self.theta1) % (2 * math.pi)

    def length(self) -> float:
        """Return the arc length."""
        return self.angle() * self.radius

    def __call__(self, angle1, angle2=None):
        """Return the point at ``angle1``, or the arc from ``angle1`` to ``angle2`` if both are given.

        The angles refer to the whole circle and need not lie on the arc.
        """
        if angle2 is not None:
            return CircularArc(self.center, self.radius, angle1, angle2)
        return self.center + self.radius * math.cos(angle1) + 1j * self.radius * math.sin(angle1)

    def __neg__(self):
        """Return the complementary arc, i.e. the arc from ``theta2`` to ``theta1``."""
        return CircularArc(self.center, self.radius, self.theta2, self.theta1)

    @property
    def A(self):
        """Start point."""
        return self(self.theta1)

    @property
    def B(self):
        """End point."""
        return self(self.theta2)

    def __str__(self):
        return (
            f"Circular arc at {self.center:.5f} with radius {self.radius:.5f} "
            f"and angles {self.theta1:.5f} and {self.theta2:.5f}"
        )


class OrientedCircularArc(CircularArc):
    """Circular arc with a direction.

    The arc runs from A to B. If ``reversed`` is True, it is traversed CW, from ``theta2`` to ``theta1``.
    """

    def __init__(self, center, radius, theta1, theta2, reversed=False):
        self.reversed = reversed
        super().__init__(center, radius, theta1, theta2)

    def set_orientation(self, start_point=None, end_point=None):
        """Orient the arc so that A is closer to ``start_point`` and B is closer to ``end_point``.

        Raises:
            ValueError: If neither of the points is given.
        """
        self.reversed = _is_wrongly_oriented(self(self.theta1), self(self.theta2), start_point, end_point)

    def shorten(self, length, side, inplace=False):
        """Cut off a piece of given length at the side 'A' or 'B'.

        Return the new arc, or None if ``inplace`` is True or the arc is not longer than ``length``.
        """
        if side not in ("A", "B"):
            raise ValueError(f"side must be 'A' or 'B', not {side}")
        if self.length() <= length:
            return None

        delta = length / self.radius
        theta1, theta2 = self.theta1, self.theta2
        if self.reversed == (side == "A"):
            theta2 = (theta2 - delta) % (2 * math.pi)
        else:
            theta1 = (theta1 + delta) % (2 * math.pi)

        if inplace:
            self.theta1, self.theta2 = theta1, theta2
            return None
        return OrientedCircularArc(self.center, self.radius, theta1, theta2, reversed=self.reversed)

    @property
    def A(self):
        """Start point with respect to the orientation."""
        return self(self.theta2) if self.reversed else self(self.theta1)

    @property
    def B(self):
        """End point with respect to the orientation."""
        return self(self.theta1) if self.reversed else self(self.theta2)

    def __str__(self):
        return (
            f"Oriented Circular arc at {self.center:.5f} with radius {self.radius:.5f} "
            f"and angles {self.theta1:.5f} and {self.theta2:.5f}" + (" reversed" if self.reversed else "")
        )


class Line:
    """Line through the points A and B, parametrized by A + t(B - A).

    The intersection ``line * other`` is a list of points if ``other`` is a circle, and
    a point or None if ``other`` is a line.

    Raises:
        ValueError: If A and B (almost) coincide.
    """

    def __init__(self, A, B):
        self.A = A
        self.B = B
        if abs(self.B - self.A) < MIN_SEGMENT_SIZE:
            raise ValueError(f"Points {A} and {B} too close to each other.")

    def __contains__(self, point):
        """Return True if the point lies on the line, i.e. (point - A) / (B - A) is real."""
        return self.parameter_from_point(point) is not None

    def __mul__(self, other):
        """Return the intersection with a circle (list of points) or a line (point or None)."""
        if isinstance(other, Circle):
            return _intersection_circle_line(other, self)
        if isinstance(other, Line):
            return _intersection_line_line(self, other)
        raise TypeError(f"Intersection of a line and {type(other)} not supported")

    def parameter_from_point(self, point):
        """Return t such that point = A + t(B - A), or None if the point is not on the line."""
        t = (point - self.A) / (self.B - self.A)
        if abs(t.imag) > DIAMETER_ERROR:
            return None
        return t.real

    def __neg__(self):
        """Return the line (or segment) with A and B swapped."""
        return type(self)(self.B, self.A)

    def length(self) -> float:
        """Return infinity."""
        return float("inf")

    def __call__(self, t):
        """Return the point A + t(B - A)."""
        return self.A + t * (self.B - self.A)

    def __str__(self):
        return f"Line through points {self.A:.5f} and {self.B:.5f}"


class Segment(Line):
    """Line segment from A to B."""

    def __contains__(self, point):
        """Return True if the point lies on the segment (endpoints included)."""
        t = self.parameter_from_point(point)
        return t is not None and 0 <= t <= 1

    def length(self) -> float:
        """Return the distance between A and B."""
        return abs(self.B - self.A)

    def set_orientation(self, start_point=None, end_point=None):
        """Swap A and B if needed, so that A is closer to ``start_point`` and B is closer to ``end_point``.

        Raises:
            ValueError: If neither of the points is given.
        """
        if _is_wrongly_oriented(self.A, self.B, start_point, end_point):
            self.A, self.B = self.B, self.A

    def shorten(self, length, side, inplace=False):
        """Cut off a piece of given length at the side 'A' or 'B'.

        Return the new segment, or None if ``inplace`` is True or the segment is not longer than ``length``.
        """
        if side not in ("A", "B"):
            raise ValueError(f"side must be 'A' or 'B', not {side}")
        if self.length() <= length:
            return None

        cut = length * _normalize(self.B - self.A)
        A, B = (self.A + cut, self.B) if side == "A" else (self.A, self.B - cut)

        if inplace:
            self.A, self.B = A, B
            return None
        return Segment(A, B)

    def __call__(self, t1, t2=None):
        """Return the point at ``t1``, or the subsegment from ``t1`` to ``t2`` if both are given.

        Return None if a parameter is not in [0, 1].
        """
        if not 0 <= t1 <= 1 or (t2 is not None and not 0 <= t2 <= 1):
            return None
        if t2 is None:
            return super().__call__(t1)
        return Segment(self(t1), self(t2))

    def sample(self, n):
        """Return n ≥ 2 evenly spaced points from A to B."""
        if n < 2:
            raise ValueError("n must be at least 2")
        return [self.A + (self.B - self.A) * i / (n - 1) for i in range(n)]

    def __str__(self):
        return f"Segment through points {self.A:.5f} and {self.B:.5f}"


class PolySegment:
    """Polyline through a list of points.

    Attributes:
        points: List of the points.
        middle_distance: Distance from the start point, along the polyline, to the point that is returned by
            :func:`middle`. If None, this is half of the length.
    """

    def __init__(self, points, middle_distance: float | None = None):
        self.points = [complex(p) for p in points]
        self.middle_distance = middle_distance

    def length(self) -> float:
        """Return the total length."""
        return sum(abs(q - p) for p, q in zip(self.points, self.points[1:]))

    @property
    def A(self):
        """Start point."""
        return self.points[0]

    @property
    def B(self):
        """End point."""
        return self.points[-1]

    def __neg__(self):
        """Return the polyline with the opposite direction."""
        distance = self.middle_distance
        return PolySegment(self.points[::-1], None if distance is None else self.length() - distance)

    def subpath(self, start: float, end: float) -> PolySegment:
        """Return the part between two distances from the start point, where 0 ≤ start < end ≤ length."""
        points = []
        position = 0.0
        for p, q in zip(self.points, self.points[1:]):
            step = abs(q - p)
            if step == 0:
                continue
            if position + step > start and position < end:
                if not points:
                    points.append(p + (q - p) * max((start - position) / step, 0))
                points.append(p + (q - p) * min((end - position) / step, 1))
            position += step
        return PolySegment(points)

    def shorten(self, length, side):
        """Cut off a piece of given length at the side 'A' or 'B'.

        Return the new polyline, or None if the polyline is not longer than ``length``.
        """
        if side not in ("A", "B"):
            raise ValueError(f"side must be 'A' or 'B', not {side}")
        total = self.length()
        if total <= length + 1e-9:  # a remaining part due to rounding errors has no direction
            return None
        return self.subpath(length, total) if side == "A" else self.subpath(0, total - length)

    def sample(self, n):
        """Return n ≥ 2 points on the polyline, evenly spaced by arc length, both ends included."""
        if n < 2:
            raise ValueError("n must be at least 2")

        dist = self.length() / (n - 1)
        if dist == 0:
            return [self.points[0]] * n

        result = [self.points[0]]
        i = 0
        current_pos = self.points[0]
        remaining = dist

        while len(result) < n:
            if i >= len(self.points) - 1:
                break  # out of segments due to rounding

            start, end = self.points[i], self.points[i + 1]
            to_end = abs(end - current_pos)

            if remaining <= to_end:
                current_pos += _normalize(end - start) * remaining
                result.append(current_pos)
                remaining = dist
            else:
                current_pos = end
                remaining -= to_end
                i += 1

        if len(result) < n:
            result.append(self.points[-1])

        return result

    def __str__(self):
        return f"PolySegment through points {', '.join(str(p) for p in self.points)}"


# Intersections

def _intersection_circle_circle(a: Circle, b: Circle):
    """Return the list of intersection points of two circles or arcs (empty if the circles coincide).

    Let d be the distance between the centers, h the (signed) distance from the center of b to the common
    chord, and 2m the length of the chord. Then h² + m² = r_b² and (d - h)² + m² = r_a².
    """
    d = abs(a.center - b.center)
    r_sum, r_diff = a.radius + b.radius, abs(a.radius - b.radius)

    if d < CIRCLE_DISTANCE_ERROR or d > r_sum + CIRCLE_DISTANCE_ERROR or d < r_diff - CIRCLE_DISTANCE_ERROR:
        # concentric, disjoint or nested circles
        solutions = []
    elif d >= r_sum - CIRCLE_DISTANCE_ERROR:
        # externally tangent circles
        solutions = [(b.center * a.radius + a.center * b.radius) / r_sum]
    elif d <= r_diff + CIRCLE_DISTANCE_ERROR:
        # internally tangent circles
        big, small = (a, b) if a.radius > b.radius else (b, a)
        solutions = [big.center + big.radius * _normalize(small.center - big.center)]
    else:
        h = (d ** 2 + b.radius ** 2 - a.radius ** 2) / (2 * d)
        m = math.sqrt(b.radius ** 2 - h ** 2)
        v = _normalize(a.center - b.center)
        solutions = [b.center + h * v + m * 1j * v, b.center + h * v - m * 1j * v]

    return [point for point in solutions if point in a and point in b]  # needed for arcs


def _intersection_line_line(a: Line, b: Line):
    """Return the intersection point of two lines or segments, or None if there is none.

    Solve a.A + t(a.B - a.A) = b.A + s(b.B - b.A) by Cramer's rule.
    """
    det = _complex_determinant(a.B - a.A, b.A - b.B)
    if abs(det) < MIN_DETERMINANT:
        return None
    point = a(_complex_determinant(b.A - a.A, b.A - b.B) / det)
    return point if point is not None and point in a and point in b else None


def _intersection_circle_line(c: Circle, l: Line):
    """Return the list of intersection points of a circle (or arc) and a line (or segment)."""
    direction = _normalize(l.B - l.A)
    foot = l.A + ((c.center - l.A) / direction).real * direction  # projection of the center onto the line
    d = abs(foot - c.center)

    if d > c.radius + CIRCLE_DISTANCE_ERROR:
        solutions = []
    elif d >= c.radius - CIRCLE_DISTANCE_ERROR:
        solutions = [foot]  # tangent line
    else:
        m = math.sqrt(c.radius ** 2 - d ** 2)  # half of the chord
        solutions = [foot + m * direction, foot - m * direction]

    return [point for point in solutions if point in c and point in l]


# Helpers

def _normalize(z: complex) -> complex:
    """Return the unit vector in the direction of z."""
    return z / abs(z)


def _complex_determinant(z: complex, w: complex) -> float:
    """Return the determinant of the vectors z and w, i.e. Im(z̄w)."""
    return (z.conjugate() * w).imag


def _is_wrongly_oriented(A, B, start_point, end_point) -> bool:
    """Return True if the pair (B, A) is closer to (start_point, end_point) than the pair (A, B)."""
    if start_point is None and end_point is None:
        raise ValueError("start_point and/or end_point must be specified")
    difference = 0.0
    if start_point is not None:
        difference += abs(A - start_point) - abs(B - start_point)
    if end_point is not None:
        difference += abs(B - end_point) - abs(A - end_point)
    return difference > 0


def is_angle_between(theta1: float, theta2: float, theta3: float) -> bool:
    """Return True if ``theta2`` lies on the CCW arc from ``theta1`` to ``theta3`` (mod 2π)."""
    theta1 = theta1 % (2 * math.pi)
    theta2 = theta2 % (2 * math.pi)
    theta3 = theta3 % (2 * math.pi)

    if theta1 <= theta3:
        return theta1 <= theta2 <= theta3
    return theta1 <= theta2 or theta2 <= theta3


def angle_between(z1, z2, z3) -> float:
    """Return the angle z1 z2 z3 at the vertex ``z2``, in [0, π]."""
    return abs(cmath.phase((z3 - z2) / (z1 - z2)))


# Constructions

def perpendicular_line(l: Line, p: complex) -> Line:
    """Return the line through ``p`` perpendicular to ``l``."""
    return Line(p, p + 1j * (l.B - l.A))


def tangent_line(c: Circle, p: complex) -> Line:
    """Return the tangent to the circle ``c`` at the point ``p``.

    If ``p`` is not on the circle, return the line through ``p`` perpendicular to the radius.
    """
    return perpendicular_line(Line(c.center, p), p)


def bisector(s: Segment) -> Line:
    """Return the perpendicular bisector of a segment."""
    return perpendicular_line(s, 0.5 * (s.A + s.B))


def antipode(circle: Circle, point: complex) -> complex:
    """Return the reflection of the point through the center of the circle."""
    return 2 * circle.center - point


def inverse_point_through_circle(circle: Circle, point: complex) -> complex:
    """Return the inversion P' of a point P through a circle with center C and radius r.

    P' is the point on the ray CP with CP · CP' = r².
    """
    d = abs(circle.center - point)
    return circle.center + (circle.radius ** 2 / d ** 2) * (point - circle.center)


def circle_through_points(A, B, C):
    """Return the circle through three points, or None if they are collinear."""
    center = bisector(Segment(A, B)) * bisector(Segment(B, C))
    if center is None:
        return None
    radius = (abs(center - A) + abs(center - B) + abs(center - C)) / 3
    return Circle(center, radius)


def perpendicular_arc_through_point(circle: Circle, circle_point: complex, point: complex):
    """Return the arc between ``circle_point`` and ``point`` that is perpendicular to the circle at ``circle_point``.

    If ``point`` also lies on the circle, the arc is perpendicular to the circle at both ends.
    Return a segment if the arc degenerates to a line. The direction of the arc is not
    determined, use :func:`orient_arc`.
    """
    segment = Segment(circle_point, point)
    center = tangent_line(circle, circle_point) * bisector(segment)

    if center is None:
        return segment

    theta1 = cmath.phase(circle_point - center)
    theta2 = cmath.phase(point - center)
    return _shorter_arc(CircularArc(center, abs(center - circle_point), theta1, theta2))


def perpendicular_arc(circle: Circle, circle1: Circle, circle2: Circle):
    """Return the arc inside ``circle`` that connects its tangent points with ``circle1`` and ``circle2``.

    The arc is perpendicular to all three circles. Its center is the inversion of the midpoint of
    the tangent points through ``circle``. Return a segment if the arc is a diameter. The direction
    of the arc is not determined, use :func:`orient_arc`.

    Raises:
        ValueError: If ``circle1`` or ``circle2`` is not tangent to ``circle``.
    """
    points1 = circle * circle1
    points2 = circle * circle2
    if not points1 or not points2:
        raise ValueError("No intersection point computing perpendicular arc")
    if len(points1) == 2 or len(points2) == 2:
        raise ValueError("Two intersection points of tangent circles")
    point1, point2 = points1[0], points2[0]
    midpoint = 0.5 * (point1 + point2)

    if abs(midpoint - circle.center) <= MIN_SEGMENT_SIZE:
        return Segment(point1, point2)

    center = inverse_point_through_circle(circle, midpoint)
    theta1 = cmath.phase(point1 - center)
    theta2 = cmath.phase(point2 - center)
    return _shorter_arc(CircularArc(center, abs(center - point1), theta1, theta2))


def _shorter_arc(arc: CircularArc) -> CircularArc:
    """Return the shorter of the arc and its complementary arc."""
    return -arc if arc.angle() > math.pi else arc


def arc_from_circle_and_points(circle: Circle, point1: complex, point2: complex) -> CircularArc:
    """Return the CCW arc of the circle from ``point1`` to ``point2``.

    Raises:
        ValueError: If a point does not lie on the circle.
    """
    if point1 not in circle or point2 not in circle:
        raise ValueError("The points do not lie on the circle")
    return CircularArc(
        circle.center,
        abs(circle.center - point1),
        cmath.phase(point1 - circle.center),
        cmath.phase(point2 - circle.center),
    )


def arc_from_diameter(point1: complex, point2: complex) -> CircularArc:
    """Return the CCW half-circle from ``point1`` to ``point2``."""
    return arc_from_circle_and_points(Circle((point1 + point2) / 2, abs(point1 - point2) / 2), point1, point2)


def weighted_circle_center_mean(circle1: Circle, circle2: Circle) -> complex:
    """Return the point dividing the segment between the centers in the ratio r₁ : r₂.

    For externally tangent circles this is the tangent point.
    """
    radii = circle1.radius + circle2.radius
    return circle1.center * (circle2.radius / radii) + circle2.center * (circle1.radius / radii)


# Operations on arcs and segments

def orient_arc(g: CircularArc | Segment, start_point=None, end_point=None):
    """Return the arc (or segment) oriented from ``start_point`` to ``end_point``.

    The points need not lie on the arc, the closer end is chosen. One of them can be omitted.
    """
    if isinstance(g, CircularArc):
        oriented = OrientedCircularArc(g.center, g.radius, g.theta1, g.theta2)
    elif isinstance(g, Segment):
        oriented = Segment(g.A, g.B)
    else:
        raise TypeError("Can only orient an arc or a segment.")
    oriented.set_orientation(start_point, end_point)
    return oriented


def split(g, point):
    """Return the two parts of an arc or a segment, split at a point on it."""
    if isinstance(g, Segment):
        return Segment(g.A, point), Segment(point, g.B)
    if isinstance(g, CircularArc):
        angle = cmath.phase(point - g.center)
        return CircularArc(g.center, g.radius, g.theta1, angle), CircularArc(g.center, g.radius, angle, g.theta2)
    raise TypeError("Can only split an arc or a segment.")


def middle(g) -> complex:
    """Return the midpoint of an arc, a segment, or a polyline (a point is its own midpoint)."""
    if isinstance(g, Segment):
        return 0.5 * (g.A + g.B)
    if isinstance(g, CircularArc):
        return g(g.theta1 + 0.5 * g.angle())
    if isinstance(g, PolySegment):
        return g.sample(3)[1] if g.middle_distance is None else g.subpath(0, g.middle_distance).B
    if isinstance(g, complex):
        return g
    raise TypeError("Can only compute the middle of an arc, a segment, a polyline or a point.")


def bisect(g):
    """Return the two halves of an arc or a segment."""
    if isinstance(g, (Segment, CircularArc)):
        return split(g, middle(g))
    raise TypeError("Can only bisect an arc or a segment.")


def translate(element, displacement: complex):
    """Return the element (point, line, segment, polyline, circle or arc) translated by ``displacement``.

    The translation of None is None.
    """
    if element is None:
        return None
    if isinstance(element, (int, float, complex)):
        return element + displacement
    if isinstance(element, Line):
        return type(element)(element.A + displacement, element.B + displacement)
    if isinstance(element, PolySegment):
        return PolySegment([p + displacement for p in element.points], element.middle_distance)
    if isinstance(element, OrientedCircularArc):
        return OrientedCircularArc(
            element.center + displacement, element.radius, element.theta1, element.theta2, element.reversed
        )
    if isinstance(element, CircularArc):
        return CircularArc(element.center + displacement, element.radius, element.theta1, element.theta2)
    if isinstance(element, Circle):
        return Circle(element.center + displacement, element.radius)
    raise TypeError(f"Translation is not defined for {type(element)}")


def bounding_box(g) -> tuple[complex, complex]:
    """Return the bottom-left and the top-right corner of the smallest axis-aligned box containing ``g``.

    Args:
        g: Point, segment, polyline, circle, arc, or an iterable of these (None elements are ignored).
            For a line, the box of the points A and B is returned.
    """
    if g is None:
        return 0j, 0j
    if isinstance(g, (int, float, complex)):
        points = [complex(g)]
    elif isinstance(g, CircularArc):
        points = [g.A, g.B]
        points += [g(angle) for angle in (0, math.pi / 2, math.pi, math.pi * 3 / 2)
                   if is_angle_between(g.theta1, angle, g.theta2)]
    elif isinstance(g, Circle):
        points = [g.center - (1 + 1j) * g.radius, g.center + (1 + 1j) * g.radius]
    elif isinstance(g, Line):
        points = [g.A, g.B]
    elif isinstance(g, PolySegment):
        points = g.points
    else:
        points = [corner for element in g if element is not None for corner in bounding_box(element)]
        if not points:
            return 0j, 0j

    return (
        complex(min(p.real for p in points), min(p.imag for p in points)),
        complex(max(p.real for p in points), max(p.imag for p in points)),
    )
