"""Paths of the arcs of a diagram, shared by the layouts that do not use circles.

A path goes along the whole arc, from node to node. The paths of a diagram are a dictionary {arc: (endpoint, path)},
where the path starts at the node of the given endpoint.
"""

from __future__ import annotations

__all__ = []
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import cmath
import math
from collections import defaultdict
from collections.abc import Hashable
from itertools import accumulate

from knotpy.classes.endpoint import Arc, Endpoint
from knotpy.classes.planardiagram import Diagram
from knotpy.utils.geometry import PolySegment, bounding_box

# length of the part of an arc that belongs to an endpoint: relative to the length of the arc and the largest one
_ENDPOINT_FRACTION = 0.25
_MAX_ENDPOINT_LENGTH = 0.75


def _straight_pair(k: Diagram, node: Hashable) -> tuple[int, int] | None:
    """Return the positions of two endpoints that should form a smooth strand through the vertex, or None.

    These are both endpoints of a bivalent vertex, or, at a trivalent vertex, the only two endpoints of the same color,
    e.g. a strand of a bonded knot where a bond is attached.
    """
    endpoints = k.endpoints[node]
    if len(endpoints) == 2:
        return 0, 1
    if len(endpoints) == 3:
        groups = defaultdict(list)
        for ep in endpoints:
            groups[ep.attr.get("color")].append(ep.position)
        return next((tuple(group) for group in groups.values() if len(group) == 2), None)
    return None


def _middle_of_longest_segment(path: PolySegment) -> float:
    """Return the distance along the path from its start to the middle of its longest segment."""
    lengths = [abs(q - p) for p, q in zip(path.points, path.points[1:])]
    middles = [end - length / 2 for end, length in zip(accumulate(lengths), lengths)]
    center = sum(lengths) / 2
    # among equally long segments, take the one closest to the center
    return min(zip(lengths, middles), key=lambda pair: (-round(pair[0], 6), abs(pair[1] - center)))[1]


def _layout_from_paths(
    positions: dict[Hashable, complex],
    paths: dict[Arc, tuple[Endpoint, PolySegment]],
    rotation: float = 0.0,
    endpoint_length: float | None = None,
) -> dict:
    """Return the layout with the given positions of nodes and paths of arcs, with the center at 0.

    A path is split into the part of the arc and the parts of its two endpoints, which start at the nodes.

    Args:
        positions: Positions of the nodes.
        paths: Dictionary {arc: (endpoint, path)}.
        rotation: Rotation in degrees, counterclockwise.
        endpoint_length: Length of the parts of the endpoints, less than half of the shortest path. The middle of the
            part of the arc, where arrows and labels are drawn, is then at the middle of its longest segment. If None,
            the length depends on the length of the path, and the middle is at the middle of the path.
    """
    factor = cmath.exp(1j * math.radians(rotation))
    corner1, corner2 = bounding_box([*positions.values(), *(path for _, path in paths.values())])
    center = (corner1 + corner2) / 2
    layout = {node: (complex(point) - center) * factor for node, point in positions.items()}
    for arc, (ep1, path) in paths.items():
        ep2 = next(ep for ep in arc if ep != ep1)
        path = PolySegment([(point - center) * factor for point in path.points])
        length = path.length()
        cut = min(_ENDPOINT_FRACTION * length, _MAX_ENDPOINT_LENGTH) if endpoint_length is None else endpoint_length
        layout[ep1] = path.subpath(0, cut)
        layout[arc] = path.subpath(cut, length - cut)
        layout[ep2] = -path.subpath(length - cut, length)
        if endpoint_length is not None:
            layout[arc].middle_distance = _middle_of_longest_segment(layout[arc])
    return layout
