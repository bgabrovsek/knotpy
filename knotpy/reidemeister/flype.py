"""Flypes. A flype moves a crossing to the other side of a tangle by rotating the tangle in space by 180°."""

from __future__ import annotations

__all__ = ["find_flypes", "choose_flype", "flype"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import Counter
from collections.abc import Collection, Hashable, Iterator, Sequence
from itertools import product

from knotpy._settings import settings
from knotpy.algorithms.cut_set import arc_cut_sets
from knotpy.algorithms.symmetry import flip
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister._utils import _choose, _insert_crossing, _prepare, _trace


def _path_within_nodes(k: Diagram, nodes: Collection[Hashable], endpoint: Endpoint) -> list[Hashable]:
    """Return the nodes on the strand that starts at an endpoint, until it leaves the given nodes or meets a vertex."""
    node, position = endpoint
    path = [node]
    while isinstance(k.nodes[node], Crossing):
        node, position = k.nodes[node][(position + 2) % 4]
        if node not in nodes:
            break
        path.append(node)
    return path


def _is_integer_tangle(k: Diagram, nodes: Collection[Hashable], endpoint1: Endpoint, endpoint2: Endpoint) -> bool:
    """Return True if the strands that start at both endpoints visit the same nodes in the same order."""
    return _path_within_nodes(k, nodes, endpoint1) == _path_within_nodes(k, nodes, endpoint2)


def find_flypes(k: Diagram) -> Iterator[tuple[set[Hashable], list[Endpoint]]]:
    """Iterate over all flypes.

    A flype is given by a pair (nodes, endpoints). The nodes consist of a crossing and a tangle and the four endpoints,
    in CCW order, are the ones where the nodes are connected to the rest of the diagram. The first two endpoints belong
    to the crossing. Flypes of integer tangles are skipped, since they do not change the diagram.

    If ``settings.flype_crossings_only`` is True, only tangles without vertices are used. Tangles with virtual crossings
    are never used, since a flype of such a tangle can change the virtual knot.
    """
    if "FLYPE" not in settings.allowed_moves:
        return

    for _, partition, endpoints in arc_cut_sets(
        k, order=4, minimum_partition_nodes=2, return_partition=True, return_ccw_ordered_endpoints=True
    ):
        # three arcs of the cut-set are at the same node
        if max(Counter(ep.node for part in endpoints for ep in part).values()) > 2:
            continue

        for i, rotation in product((0, 1), range(4)):
            nodes, other_nodes = partition[i], partition[1 - i]
            if any(isinstance(k.nodes[node], VirtualCrossing) for node in nodes):
                continue
            if settings.flype_crossings_only and not all(isinstance(k.nodes[node], Crossing) for node in nodes):
                continue

            ep1, ep2, ep3, ep4 = endpoints[i][rotation:] + endpoints[i][:rotation]
            if ep1.node != ep2.node or not isinstance(k.nodes[ep1.node], Crossing):
                continue
            other = endpoints[1 - i][rotation:] + endpoints[1 - i][:rotation]
            if _is_integer_tangle(k, nodes, ep1, ep2) or _is_integer_tangle(k, other_nodes, other[0], other[1]):
                continue

            yield nodes, [ep1, ep2, ep3, ep4]


def choose_flype(k: Diagram, random: bool = False) -> tuple[set[Hashable], list[Endpoint]] | None:
    """Return the first (or a random) flype, or None if it does not exist, see :func:`find_flypes`."""
    return _choose(find_flypes(k), random)


def flype(
    k: Diagram, partition_endpoints_pair: tuple[Collection[Hashable], Sequence[Endpoint]], inplace: bool = False
) -> Diagram:
    """Make a flype.

    Args:
        k: Diagram.
        partition_endpoints_pair: Pair (nodes, endpoints), see :func:`find_flypes`.
        inplace: If True, change ``k``, otherwise return a copy.

    Raises:
        ValueError: If the first two endpoints do not belong to the same crossing.
    """
    nodes, endpoints = partition_endpoints_pair
    if endpoints[0].node != endpoints[1].node:
        raise ValueError("The first two endpoints must belong to the same crossing.")

    k = _prepare(k, "FLYPE", inplace)
    ep1, ep2, ep3, ep4 = (k.endpoint_from_pair(tuple(ep)) for ep in endpoints)
    crossing = ep1.node

    # remove the crossing from its strands and insert it on the other side of the tangle
    for ep in (ep1, ep2):
        k.set_arc((k.twin(ep), k.nodes[crossing][(ep.position + 2) % 4]))
    for ep, position in ((ep4, ep1.position), (ep3, ep2.position)):
        _insert_crossing(k, tuple(ep), crossing, position)

    flip(k, nodes, inplace=True)
    _trace(k, "FLYPE ")
    return k
