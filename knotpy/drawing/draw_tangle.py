"""Drawing of algebraic tangles.

An algebraic tangle is an expression with sums and products of the elementary tangles -1, 0, and 1. The expression is
converted to polylines, which are drawn directly (:func:`draw`) or by B-splines (:func:`draw_smooth`, needs SciPy).

Example:
    >>> tangle = integral(3) * 0 + integral(2)
    >>> tangle
    (((1 + (1 + 1)) * 0) + (1 + 1))
    >>> crossings(tangle)
    5
    >>> draw_smooth(tangle)  # doctest: +SKIP
"""

from __future__ import annotations

__all__ = [
    "TangleExpr", "TangleSum", "TangleProduct", "integral", "ZigZag", "connect", "crossings", "to_zigzag",
    "add_corners_and_smoothen", "draw", "draw_smooth",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from itertools import combinations

GAP = 0.475  # gap at under-passing
LINE_WIDTH = 4.0
ENDPOINT_SIZE = 60
SUBTANGLE_DISTANCE = 0.75  # distance between subtangles in a sum or product

FIT_INTO_SQUARE = True
SHOW_GRID = False
SHOW_AXIS = False

STRAND_COLOR = "black"
EP_COLOR = "gray"


class TangleExpr:
    """Algebraic expression, a binary tree of sums and products with leaves -1, 0, and 1."""

    def __init__(self, term1: TangleExpr | int, term2: TangleExpr | int):
        self.terms = (term1, term2)

    def __add__(self, other):
        return TangleSum(self, other)

    def __radd__(self, other):
        return TangleSum(other, self)

    def __mul__(self, other):
        return TangleProduct(self, other)

    def __rmul__(self, other):
        return TangleProduct(other, self)

    def __iter__(self):
        return iter(self.terms)


class TangleSum(TangleExpr):
    """Sum of two tangles."""

    def __repr__(self):
        return f"({self.terms[0]} + {self.terms[1]})"


class TangleProduct(TangleExpr):
    """Product of two tangles."""

    def __repr__(self):
        return f"({self.terms[0]} * {self.terms[1]})"


def integral(n: int) -> TangleExpr | int:
    """Return the integral tangle n as a nested sum of n tangles 1 or -n tangles -1.

    If n is -1, 0, or 1, return the integer. Between two integers, use ``TangleSum`` and ``TangleProduct`` instead of
    ``+`` and ``*``.
    """
    if -1 <= n <= 1:
        return n
    sign = 1 if n > 0 else -1
    return TangleSum(sign, integral(n - sign))


class ZigZag:
    """Tangle given by polylines.

    Attributes:
        lines: List of polylines, a polyline is a list of points (complex numbers).
        NW, SW, SE, NE: Endpoints of the tangle.
    """

    def __init__(self):
        self.lines: list[list[complex]] = []
        self.set_compass(0j, 0j, 0j, 0j)

    # positions of the sides, given by the endpoints
    @property
    def N(self) -> complex:
        """North side, a purely imaginary number."""
        return 1j * max(self.NE.imag, self.NW.imag)

    @property
    def S(self) -> complex:
        """South side, a purely imaginary number."""
        return 1j * min(self.SW.imag, self.SE.imag)

    @property
    def W(self) -> float:
        """West side."""
        return min(self.NW.real, self.SW.real)

    @property
    def E(self) -> float:
        """East side."""
        return max(self.NE.real, self.SE.real)

    @property
    def height(self) -> float:
        return (self.N - self.S).imag

    @property
    def width(self) -> float:
        return (self.E - self.W).real

    def bounding_box(self, compass: str) -> complex | float:
        """Return the side "N", "S", "W", or "E" of the bounding box of all polylines."""
        if compass == "N":
            return 1j * max(z.imag for line in self.lines for z in line)
        if compass == "S":
            return 1j * min(z.imag for line in self.lines for z in line)
        if compass == "W":
            return min(z.real for line in self.lines for z in line)
        if compass == "E":
            return max(z.real for line in self.lines for z in line)
        raise ValueError(f"Unknown direction {compass}")

    def __bool__(self):
        return bool(self.lines)

    def add_line(self, line: list[complex]):
        """Add a polyline, if it is not a point, and join it with the other ones."""
        if len(line) > 1 and not all(z == line[0] for z in line):
            self.lines.append(line if isinstance(line, list) else list(line))
            self.join()

    def set_compass(self, NW: complex, SW: complex, SE: complex, NE: complex):
        """Set the endpoints."""
        self.NW, self.SW, self.SE, self.NE = NW, SW, SE, NE

    def __add__(self, other: "ZigZag") -> "ZigZag":
        """Return the union, with the west endpoints of the first and the east endpoints of the second tangle."""
        z = ZigZag()
        z.lines = self.lines + other.lines
        z.join()
        z.NW, z.SW, z.SE, z.NE = self.NW, self.SW, other.SE, other.NE
        return z

    def mirror(self):
        """Reflect through the y-axis."""
        self.lines = [[complex(-z.real, z.imag) for z in line] for line in self.lines]
        self.set_compass(
            NW=complex(-self.NE.real, self.NE.imag),
            SW=complex(-self.SE.real, self.SE.imag),
            SE=complex(-self.SW.real, self.SW.imag),
            NE=complex(-self.NW.real, self.NW.imag),
        )

    def rotate(self):
        """Rotate by 90° CCW."""
        self.lines = [[z * 1j for z in line] for line in self.lines]
        self.set_compass(NW=self.NE * 1j, SW=self.NW * 1j, SE=self.SW * 1j, NE=self.SE * 1j)

    def reflect(self):
        """Reflect through the line y = -x."""
        self.mirror()
        self.rotate()

    def move(self, dz: complex):
        """Translate by ``dz``."""
        self.lines = [[z + dz for z in line] for line in self.lines]
        self.set_compass(self.NW + dz, self.SW + dz, self.SE + dz, self.NE + dz)

    def join(self):
        """Join the polylines that have a common end."""
        changes = True
        while changes:
            changes = False
            length = len(self.lines)
            for i, j in combinations(range(length), 2):
                if self.lines[i][-1] == self.lines[j][0]:
                    self.lines[i] = self.lines[i] + self.lines[j][1:]
                    del self.lines[j]
                elif self.lines[i][0] == self.lines[j][-1]:
                    self.lines[i] = self.lines[j] + self.lines[i][1:]
                    del self.lines[j]
                elif self.lines[i][0] == self.lines[j][0]:
                    self.lines[i] = list(reversed(self.lines[i][1:])) + self.lines[j]
                    del self.lines[j]
                elif self.lines[i][-1] == self.lines[j][-1]:
                    self.lines[i] = self.lines[i] + list(reversed(self.lines[j][:-1]))
                    del self.lines[j]

                if len(self.lines) != length:
                    changes = True
                    break

    def __iter__(self):
        return iter(self.lines)

    def __repr__(self):
        return f"Zig-zag {self.NW}, {self.SW}, {self.SE}, {self.NE}"


def connect(z: complex, w: complex, pos: str) -> list[complex]:
    """Return the polyline from z to the point w on the right, made of a diagonal and a horizontal or vertical segment.

    If a part would be shorter than 1, return the segment from z to w. If z = w, return an empty list.

    Args:
        z: Left point.
        w: Right point.
        pos: "N" or "S", the side of the tangle to which the polyline is as close as possible.
    """
    if z == w:
        return []

    def sign(i):
        return 1 if i > 0 else (-1 if i < 0 else 0)

    d = w - z
    dx, dy = d.real, d.imag

    # horizontal, vertical, or diagonal segment
    if z.real == w.real or z.imag == w.imag or abs(dx) == abs(dy):
        return [z, w]

    if abs(dx) > abs(dy):  # diagonal + horizontal
        if (pos == "N" and dy > 0) or (pos == "S" and dy < 0):
            result = [z, z + abs(dy) + 1j * dy, w]
        else:
            result = [z, w - abs(dy) - 1j * dy, w]
    else:  # diagonal + vertical
        if (pos == "N" and dy < 0) or (pos == "S" and dy > 0):
            result = [z, z + dx + 1j * sign(dy) * dx, w]
        else:
            result = [z, w - dx - 1j * sign(dy) * dx, w]

    if abs(result[1] - result[0]) < 1 or abs(result[2] - result[1]) < 1:
        return [result[0], result[2]]
    return result


def crossings(expr: TangleExpr | int) -> int:
    """Return the number of crossings of the expression."""
    if isinstance(expr, int):
        return abs(expr)
    return sum(crossings(t) for t in expr)


def to_zigzag(expr: TangleExpr | int) -> ZigZag:
    """Convert an algebraic expression to polylines.

    Raises:
        NotImplementedError: If an integer in the expression is not -1, 0, or 1, see :func:`integral`.
        TypeError: If the expression is not an integer or a ``TangleExpr``.
    """
    if isinstance(expr, int):
        zz = ZigZag()
        if expr in (1, -1):
            zz.add_line([1j, 0.5 + 0.5j + (-0.5 + 0.5j) * GAP])
            zz.add_line([1, 0.5 + 0.5j - (-0.5 + 0.5j) * GAP])
            zz.add_line([0j, 1 + 1j])
            zz.set_compass(NW=1j, SW=0j, SE=1 + 0j, NE=1 + 1j)
            if expr == -1:
                zz.mirror()
        elif expr == 0:
            zz.add_line([1j, 0.5 + 0.5j, 1 + 1j])
            zz.add_line([0j, 0.5 + 0.5j, 1 + 0j])
            zz.set_compass(NW=1j, SW=0j, SE=1 + 0j, NE=1 + 1j)
        else:
            raise NotImplementedError("Can only layout integral tangles −1, 0, or 1")
        return zz

    if isinstance(expr, TangleExpr) and isinstance(expr.terms[1], int) and expr.terms[1] == 0:
        # adding 0 does not change the tangle, multiplying by 0 reflects it
        zz = to_zigzag(expr.terms[0])
        if isinstance(expr, TangleProduct):
            zz.reflect()
        return zz

    if isinstance(expr, TangleExpr):
        L, R = expr.terms
        zl = to_zigzag(L)
        zr = to_zigzag(R)

        if isinstance(expr, TangleProduct):
            zl.reflect()

        # center the two subtangles vertically
        zr.move(0.5 * (zl.N + zl.S - zr.N - zr.S))
        # move the right tangle to the right
        if zl.height == 1 and zr.height == 1:
            zr.move(zl.bounding_box("E") - zr.bounding_box("W"))
        else:
            zr.move(zl.bounding_box("E") - zr.bounding_box("W") + SUBTANGLE_DISTANCE)

        zz = zl + zr
        # connecting arcs (north and south)
        zz.add_line(connect(zl.NE, zr.NW, "N"))
        zz.add_line(connect(zl.SE, zr.SW, "S"))
        return zz

    raise TypeError(f"Cannot convert to zig-zag: unsupported type {type(expr)}")


def add_corners_and_smoothen(zz: ZigZag) -> None:
    """Extend the endpoints to the corners of the bounding box with a margin, or of a square if ``FIT_INTO_SQUARE``."""
    additional_corner_length = 0.5

    N = zz.bounding_box("N") + additional_corner_length * 1j
    S = zz.bounding_box("S") - additional_corner_length * 1j
    W = zz.bounding_box("W") - additional_corner_length
    E = zz.bounding_box("E") + additional_corner_length

    if FIT_INTO_SQUARE:
        w, h = E.real - W.real, N.imag - S.imag
        if h < w:
            N += (w - h) * 0.5j
            S -= (w - h) * 0.5j
        elif h > w:
            W -= (h - w) * 0.5
            E += (h - w) * 0.5

    if zz.NW != N + W:
        zz.add_line(connect(N + W, zz.NW, "S"))
    if zz.SW != S + W:
        zz.add_line(connect(S + W, zz.SW, "N"))
    if zz.SE != S + E:
        zz.add_line(connect(zz.SE, S + E, "S"))
    if zz.NE != N + E:
        zz.add_line(connect(zz.NE, N + E, "N"))

    zz.set_compass(NW=N + W, SW=S + W, SE=S + E, NE=N + E)


def _finish_axes() -> None:
    """Set the grid, the coordinate axes, and equal aspect ratio."""
    import matplotlib.pyplot as plt

    plt.grid(SHOW_GRID)
    plt.axis("on" if SHOW_AXIS else "off")
    plt.gca().set_aspect("equal", adjustable="box")


def draw(expr: TangleExpr | int, translate: complex = 0j) -> None:
    """Draw a tangle by polylines on the current axes, translated by ``translate``."""
    import matplotlib.pyplot as plt  # imported here to keep the import of knotpy fast

    z = to_zigzag(expr)
    add_corners_and_smoothen(z)

    for line in z.lines:
        x_values = [pt.real + translate.real for pt in line]
        y_values = [pt.imag + translate.imag for pt in line]
        plt.plot(x_values, y_values, lw=LINE_WIDTH, color=STRAND_COLOR)

    _finish_axes()


def draw_smooth(expr: TangleExpr | int) -> None:
    """Draw a tangle by quadratic B-splines on the current axes. The points of the polylines are the control points."""
    import matplotlib.pyplot as plt
    import numpy as np
    from scipy.interpolate import BSpline

    samples_per_unit = 10

    z = to_zigzag(expr)
    add_corners_and_smoothen(z)

    for line in z.lines:
        degree = min(len(line) - 1, 2)
        control_points = np.array(line)
        length = np.sum(np.abs(np.diff(control_points)))

        x = np.real(control_points)
        y = np.imag(control_points)

        n = len(control_points)
        t = np.concatenate(([0] * degree, np.linspace(0, 1, n - degree + 1), [1] * degree))
        t_fine = np.linspace(0, 1, max(int(length * samples_per_unit), 2))

        spline_x = BSpline(t, x, degree)(t_fine)
        spline_y = BSpline(t, y, degree)(t_fine)

        plt.plot(spline_x, spline_y, linewidth=LINE_WIDTH, color=STRAND_COLOR)

    if ENDPOINT_SIZE > 0:
        endpoints = np.array([z.NW, z.SW, z.SE, z.NE])
        x = np.real(endpoints)
        y = np.imag(endpoints)
        plt.scatter(x, y, color=EP_COLOR, marker="o", s=ENDPOINT_SIZE, zorder=10)

    _finish_axes()
