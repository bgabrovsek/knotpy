"""Reidemeister move 4 (R4): slide a strand over or under a vertex.

A strand that has only virtual crossings with the arcs at the vertex can also be moved past the vertex.
"""

from __future__ import annotations

__all__ = ["find_reidemeister_4_slide", "choose_reidemeister_4_slide", "reidemeister_4_slide"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable, Iterator

from knotpy._settings import settings
from knotpy.algorithms.remove import remove_bivalent_vertex
from knotpy.algorithms.subdivide import subdivide_endpoint, subdivide_endpoint_by_crossing
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister._utils import _choose, _insert_crossing, _is_virtual, _prepare, _remove_crossing, _trace
from knotpy.utils.dict_utils import common_dict

# conditions for the number of crossings added by the move
_CHANGES = {
    "any": lambda n: True,
    "increase": lambda n: n > 0,
    "decrease": lambda n: n < 0,
    "reduce": lambda n: n < 0,
    "preserve": lambda n: n == 0,
    "constant": lambda n: n == 0,
    "nonincrease": lambda n: n <= 0,
    "nondecrease": lambda n: n >= 0,
}


def _strand_positions(k: Diagram, v: Hashable, position: int) -> list[int]:
    """Return the positions of a vertex, in CCW order, whose arcs are crossed by the same strand.

    The strand is over all of these arcs, under all of them, or has only virtual crossings with them.

    The arcs must be crossed right next to the vertex. The maximal list that contains the given position is returned,
    it is empty if the endpoint is not adjacent to a crossing.
    """
    v_inst = k.nodes[v]
    degree = len(v_inst)
    if not isinstance(k.nodes[v_inst[position].node], (Crossing, VirtualCrossing)):
        return []

    def is_same_strand(position1: int, position2: int) -> bool:
        """Return True if the strand that crosses the arc at one position continues to the next position (in CCW)."""
        (node1, i), (node2, j) = v_inst[position1], v_inst[position2]
        is_same_type = (
            i % 2 == j % 2
            and isinstance(k.nodes[node2], Crossing)
            and isinstance(k.nodes[node1], Crossing)
        ) or (_is_virtual(k, node1) and _is_virtual(k, node2))
        return (
            is_same_type
            and tuple(k.nodes[node1][(i - 1) % 4]) == (node2, (j + 1) % 4)
        )

    positions = [position]
    crossings = {v_inst[position].node}
    for step in (1, -1):  # expand in the CCW and CW direction
        while len(positions) < degree:
            last = positions[-1 if step == 1 else 0]
            new = (last + step) % degree
            if v_inst[new].node in crossings or not is_same_strand(*((last, new) if step == 1 else (new, last))):
                break
            positions.insert(len(positions) if step == 1 else 0, new)
            crossings.add(v_inst[new].node)
    return positions


def find_reidemeister_4_slide(k: Diagram, change: str = "any") -> Iterator[tuple[Hashable, list[int]]]:
    """Iterate over all R4 moves.

    A move is given by a pair (vertex, positions), where the arcs at these positions are crossed by the same over- or
    under-strand, or by the same strand with virtual crossings. The strand is moved to the other side of the vertex, so
    that it crosses the other arcs.

    Args:
        k: Diagram.
        change: How the number of crossings changes: "any", "increase", "decrease" (or "reduce"), "preserve" (or
            "constant"), "nonincrease", or "nondecrease". Forms such as "increasing" are also allowed.

    Raises:
        ValueError: If ``change`` is not one of the options.
    """
    if "R4" not in settings.allowed_moves:
        return

    change = (change or "any").lower().strip()
    if change.endswith("ing"):
        change = change[:-3] + "e"
    if change not in _CHANGES:
        raise ValueError(f"Unknown change {change!r}, it must be one of {', '.join(_CHANGES)}.")
    is_allowed = _CHANGES[change]

    for v in k.vertices:
        degree = k.degree(v)
        visited = set()
        for position in range(degree):
            if position in visited:
                continue
            positions = _strand_positions(k, v, position)
            visited.update(positions)
            if positions and is_allowed(degree - 2 * len(positions)):
                yield v, positions


def choose_reidemeister_4_slide(
    k: Diagram, change: str = "any", random: bool = False
) -> tuple[Hashable, list[int]] | None:
    """Return the first (or a random) R4 move, or None if it does not exist, see :func:`find_reidemeister_4_slide`."""
    return _choose(find_reidemeister_4_slide(k, change), random)


def reidemeister_4_slide(
    k: Diagram, vertex_positions_pair: tuple[Hashable, list[int]], inplace: bool = False
) -> Diagram:
    """Slide a strand over or under a vertex, so that it crosses the arcs on the other side of the vertex.

    If the strand has virtual crossings, the new crossings are also virtual.

    Args:
        k: Diagram.
        vertex_positions_pair: Pair (vertex, positions), see :func:`find_reidemeister_4_slide`.
        inplace: If True, change ``k``, otherwise return a copy.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b0 b3 c0) b=X(a0 c3 d0 a1) c=X(a2 d2 d1 b1) d=V(b2 c2 c1)")
        >>> kp.reidemeister_4_slide(k, ("d", [0, 1])).number_of_crossings
        1
    """
    k = _prepare(k, "R4", inplace)
    v, positions = vertex_positions_pair
    degree = k.degree(v)
    old_crossings = [k.nodes[v][position].node for position in positions]
    attr = common_dict(*(k.nodes[crossing].attr for crossing in old_crossings))

    is_virtual = _is_virtual(k, old_crossings[0])

    # mark the strand by a temporary vertex, placed after the last crossing in CCW order
    crossing, crossing_position = k.nodes[v][positions[-1]]
    parity = crossing_position % 2
    marker = subdivide_endpoint(k, (crossing, (crossing_position - 1) % 4))
    for crossing in old_crossings:
        _remove_crossing(k, crossing)

    # lead the strand through the other arcs
    endpoint = (marker, 0)
    for i in range(1, degree - len(positions) + 1):
        crossing = subdivide_endpoint_by_crossing(k, (v, (positions[-1] + i) % degree), parity, **attr)
        if is_virtual:
            k.convert_node(crossing, VirtualCrossing)
        _insert_crossing(k, endpoint, crossing, parity + 1)
        endpoint = (crossing, (parity - 1) % 4)
    remove_bivalent_vertex(k, marker)

    _trace(k, "R4 ")
    return k
