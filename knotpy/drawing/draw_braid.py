"""Layouts of braids, used by :func:`~knotpy.drawing.draw.draw`.

- "vertical": the open braid, which runs from the top to the bottom in the order of the word. The first strand is on the
  left.
- "annular": the closed braid, which runs counterclockwise around a center, starting at the top. The first strand is the
  outer one.

In both cases, a diagram is drawn: the closure of the braid, or the open braid with leaves at the ends of the strands.

Each strand is a smooth curve through its crossings, which is computed as an elastic rod that is attracted to its place
between the other strands. So it is almost straight if it passes several strands one after another, e.g. in σ₁σ₂σ₃.

With a colormap, each strand of an open braid and each component of a closed braid has its own color.
"""

from __future__ import annotations

__all__ = []
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import cmath
import math
from collections.abc import Callable
from itertools import pairwise
from typing import NamedTuple

from knotpy.classes.braid import Braid, _crossing_positions
from knotpy.classes.endpoint import Arc
from knotpy.classes.planardiagram import PlanarDiagram
from knotpy.drawing._paths import _layout_from_paths
from knotpy.utils.geometry import PolySegment

_BRAID_LAYOUTS = ("vertical", "annular")

# The distance between neighbour strands is 1.
_END_LENGTH = 0.75  # length of the parts before the first and after the last letter of an open braid
_MINIMAL_RADIUS = 1.0  # radius of the inner strand in the annular layout
_ENDPOINT_LENGTH = 0.4  # length of the parts of strands next to the crossings, where the gaps are
_LARGEST_GAP = 0.35  # the default gap is not widened to more than this
_STIFFNESS = 0.65  # length on which a strand bends between a crossing and its place, larger values give softer curves
_LARGEST_STIFFNESS = 1.0  # the stiffness increases to this value if the letters are long
_TWIST_WIDTH = 0.42  # distance of a strand from the crossings in the middle between σᵢ and σᵢ, if the letters are short
_SHORT_LETTER = 1.5
_SAMPLES = 24  # number of segments of a strand per unit of length, a multiple of 4

_LARGEST_COLOR_LIST = 20  # colormaps with at most so many colors (e.g. "tab10", "tab20") are used as lists of colors


class _Passage(NamedTuple):
    """Place where a strand passes a crossing or ends.

    The time increases by 1 with each letter of the word. The height is i on the i-th place from the left and i + 1/2 at a
    crossing of the strands on the places i and i + 1.
    """

    node: object
    time: float
    height: float
    ingoing: int  # position at the node where the strand enters
    outgoing: int
    place: int  # place of the strand after the passage


def _follow_strand(b: Braid, nodes: list, place: int) -> list[_Passage]:
    """Return the crossings on the strand that starts at the given place."""
    passages = []
    for time, (node, i) in enumerate(zip(nodes, b.word)):
        ingoing, outgoing = _crossing_positions(i)
        if place in ingoing:
            position = ingoing[place]
            place = 2 * abs(i) + 1 - place
            passages.append(_Passage(node, time + 0.5, abs(i) + 0.5, position, outgoing[place], place))
    return passages


def _solve(diagonal: list[float], first: list[float], second: list[float], right: list[float]) -> list[float]:
    """Solve a symmetric positive definite system with five diagonals by the LDLᵀ decomposition.

    The entries (j, j + 1) are ``first[j]`` and the entries (j, j + 2) are ``second[j]``.
    """
    n = len(diagonal)
    d, l1, l2, x = [0.0] * n, [0.0] * n, [0.0] * n, list(right)
    for j in range(n):
        d[j] = diagonal[j]
        if j > 1:
            l2[j] = second[j - 2] / d[j - 2]
            d[j] -= l2[j] ** 2 * d[j - 2]
            x[j] -= l2[j] * x[j - 2]
        if j > 0:
            l1[j] = (first[j - 1] - (l2[j] * d[j - 2] * l1[j - 1] if j > 1 else 0)) / d[j - 1]
            d[j] -= l1[j] ** 2 * d[j - 1]
            x[j] -= l1[j] * x[j - 1]
    for j in reversed(range(n)):
        x[j] /= d[j]
        if j + 1 < n:
            x[j] -= l1[j + 1] * x[j + 1]
        if j + 2 < n:
            x[j] -= l2[j + 2] * x[j + 2]
    return x


def _smooth_heights(heights: list[float], fixed: set[int], lengths: list[float], samples: int) -> list[float]:
    """Return the heights of an elastic rod that is attracted to the given heights.

    Args:
        heights: Heights at equally spaced times.
        fixed: Indices at which the rod must have the given height.
        lengths: Length of one letter at each of these times.
        samples: Number of times per letter.
    """
    n = len(heights)
    steps = [length / samples for length in lengths]
    stiffness = [min(max(_STIFFNESS, _STIFFNESS * length), _LARGEST_STIFFNESS) for length in lengths]
    # minimize the sum of h''² + 1.2(2/s)²h'² + (2/s)⁴(h - height)², where s is the stiffness. With the tension (the
    # middle term), a strand approaches its place without visible oscillations.
    pull = [(2 / s) ** 4 * step + (1e9 if j in fixed else 0) for j, (s, step) in enumerate(zip(stiffness, steps))]
    diagonal, first, second = list(pull), [0.0] * n, [0.0] * n
    for j in range(n - 1):
        tension = 1.2 * (2 / stiffness[j]) ** 2 / steps[j]
        diagonal[j] += tension
        diagonal[j + 1] += tension
        first[j] -= tension
    for j in range(1, n - 1):
        bend = steps[j] ** -3
        diagonal[j - 1] += bend
        diagonal[j] += 4 * bend
        diagonal[j + 1] += bend
        first[j - 1] -= 2 * bend
        first[j] -= 2 * bend
        second[j - 1] += bend
    return _solve(diagonal, first, second, [p * height for p, height in zip(pull, heights)])


def _targets(
    passages: list[_Passage], samples: int, length: Callable[[float], float]
) -> tuple[list[float], set[int], list[float]]:
    """Return the heights to which a strand is attracted, the indices where they are fixed, and the lengths of a letter.

    There are ``samples`` values per letter, starting with the first passage. The last passage is not included.

    Args:
        length: Length of one letter as a function of the height.
    """
    heights, fixed, lengths = [], set(), []
    for p, q in pairwise(passages):
        n = round((q.time - p.time) * samples)
        fixed.add(len(heights))
        if n == samples and p.height == q.height and length(p.height) < _SHORT_LETTER:
            # without this, the rod would be almost straight between two equal generators
            fixed.add(len(heights) + n // 2)
            middle = p.height + 2 * _TWIST_WIDTH * (p.place - p.height)
        else:
            middle = p.place
        heights += [p.height] + [middle] * (n - 1)
        lengths += [length(p.height + (q.height - p.height) * j / n) for j in range(n)]
    return heights, fixed, lengths


def _add_paths(
    k: PlanarDiagram, passages: list[_Passage], heights: list[float], samples: int,
    point: Callable[[float, float], complex], positions: dict, paths: dict,
) -> list[Arc]:
    """Add the nodes and the arcs of a strand to the positions and paths, and return the arcs."""
    arcs = []
    for p, q in pairwise(passages):
        start, end = (round((r.time - passages[0].time) * samples) for r in (p, q))
        points = [point(p.time + (j - start) / samples, heights[j]) for j in range(start, end + 1)]
        points[0], points[-1] = point(p.time, p.height), point(q.time, q.height)
        ep = k.endpoint_from_pair((p.node, p.outgoing))
        paths[k.arcs[ep]] = ep, PolySegment(points)
        positions |= {p.node: points[0], q.node: points[-1]}
        arcs.append(k.arcs[ep])
    return arcs


def _vertical_layout(b: Braid, rotation: float) -> tuple[PlanarDiagram, dict, list[list[Arc]]]:
    """Return the diagram of the open braid, its layout, and the arcs of each strand.

    The leaves are not in the layout, so they are not drawn.
    """
    k = PlanarDiagram()
    strands = range(1, b.strands + 1)
    k.add_vertices_from((("start", i) for i in strands), degree=1)
    k.add_crossings_from(range(len(b.word)))
    k.add_vertices_from((("end", i) for i in strands), degree=1)

    positions, paths, arcs = {}, {}, []
    for place in strands:
        passages = [_Passage(("start", place), -_END_LENGTH, place, 0, 0, place)]
        passages += _follow_strand(b, list(k.crossings), place)
        place = passages[-1].place
        passages.append(_Passage(("end", place), len(b.word) + _END_LENGTH, place, 0, 0, place))
        for p, q in pairwise(passages):
            k.set_arc(((p.node, p.outgoing), (q.node, q.ingoing)))

        targets, fixed, lengths = _targets(passages, _SAMPLES, lambda height: 1)
        last = len(targets)
        fixed |= {1, last - 1, last}  # vertical at the ends
        heights = _smooth_heights([*targets, place], fixed, [*lengths, 1], _SAMPLES)
        arcs.append(
            _add_paths(k, passages, heights, _SAMPLES, lambda time, height: complex(height, -time), positions, paths)
        )

    layout = _layout_from_paths(positions, paths, rotation, endpoint_length=_ENDPOINT_LENGTH)
    for leaf in k.vertices:
        del layout[leaf]
    return k, layout, arcs


def _annular_layout(b: Braid, rotation: float) -> tuple[PlanarDiagram, dict, list[list[Arc]]]:
    """Return the diagram of the closed braid, its layout, and the arcs of each component."""
    k = b.closure()
    duration = max(len(b.word), 1)
    angle = 2 * math.pi / duration  # of one letter
    # the letters have lengths at least 1 on the inner strand
    inner_radius = max(_MINIMAL_RADIUS, duration / (2 * math.pi))
    samples = 2 * math.ceil(_SAMPLES / 2 * angle * (inner_radius + b.strands - 1))

    def radius(height: float) -> float:
        return inner_radius + b.strands - height

    def point(time: float, height: float) -> complex:
        return cmath.rect(radius(height), math.pi / 2 + time * angle)

    crossings, unknots = list(k.crossings), iter(k.vertices)  # the unknots are the strands without crossings
    positions, paths, arcs = {}, {}, []
    remaining = list(range(1, b.strands + 1))
    while remaining:
        # follow the strand around the center until it returns to the first place
        first_place = place = remaining[0]
        passages, turns = [], 0
        while place in remaining:
            remaining.remove(place)
            passages += [p._replace(time=p.time + turns * duration) for p in _follow_strand(b, crossings, place)]
            turns += 1
            place = passages[-1].place if passages else first_place
        if not passages:
            passages = [_Passage(next(unknots), 0, place, 0, 1, place)]
        period = turns * duration * samples
        passages.append(passages[0]._replace(time=passages[0].time + turns * duration))

        # the rod is extended on both sides, so that its ends have no influence
        targets, fixed, lengths = _targets(passages, samples, lambda height: angle * radius(height))
        margin = math.ceil(6 * samples / (angle * inner_radius))
        indices = [j % period for j in range(-margin, period + margin + 1)]
        heights = _smooth_heights(
            [targets[j] for j in indices],
            {i for i, j in enumerate(indices) if j in fixed},
            [lengths[j] for j in indices],
            samples,
        )
        arcs.append(_add_paths(k, passages, heights[margin:], samples, point, positions, paths))
    return k, _layout_from_paths(positions, paths, rotation, endpoint_length=_ENDPOINT_LENGTH), arcs


def _strand_colors(cmap, n: int) -> list[tuple]:
    """Return the colors of ``n`` strands.

    These are the first colors of a colormap that is a list of colors, or evenly spaced colors of other colormaps.
    """
    if isinstance(cmap, str):
        from matplotlib.pyplot import get_cmap
        cmap = get_cmap(cmap)
    if cmap.N <= _LARGEST_COLOR_LIST:
        return [cmap(i % cmap.N) for i in range(n)]
    return [cmap((i + 0.5) / n) for i in range(n)]  # the ends are not used, since they are equal in cyclic colormaps


def _braid_layout(b: Braid, layout: str, rotation: float = 0.0, cmap=None) -> tuple[PlanarDiagram, dict]:
    """Return the diagram that is drawn for a braid, and its layout.

    Args:
        b: Braid.
        layout: "vertical" or "annular".
        rotation: Rotation in degrees, counterclockwise.
        cmap: Colormap, if not None, the attribute "color" of the endpoints is the color of the strand or component.
    """
    k, elements, strands = (_annular_layout if layout == "annular" else _vertical_layout)(b, rotation)
    if cmap is not None:
        for arcs, color in zip(strands, _strand_colors(cmap, len(strands))):
            for arc in arcs:
                for ep in arc:
                    ep.attr["color"] = color
    return k, elements
