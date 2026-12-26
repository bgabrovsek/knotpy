"""Choose the twins of endpoints if the notation does not distinguish parallel arcs."""

from __future__ import annotations

from collections.abc import Hashable

from knotpy.utils.disjoint_union_set import DisjointSetUnion

Pair = tuple[Hashable, int]  # endpoint (node, position)


def is_planar(twins: dict[Pair, Pair]) -> bool:
    """Return True if the arcs, given by twins, form a planar diagram. Other endpoints are ignored."""
    positions: dict[Hashable, list[int]] = {}
    for node, position in sorted(twins, key=lambda ep: ep[1]):
        positions.setdefault(node, []).append(position)
    previous = {
        (node, position): (node, node_positions[i - 1])
        for node, node_positions in positions.items()
        for i, position in enumerate(node_positions)
    }

    number_of_faces = 0
    unused = set(twins)
    while unused:
        ep = unused.pop()
        number_of_faces += 1
        while (ep := previous[twins[ep]]) in unused:
            unused.remove(ep)

    components = DisjointSetUnion(positions)
    for ep, twin in twins.items():
        components[ep[0]] = twin[0]
    return len(positions) - len(twins) // 2 + number_of_faces == 2 * len(list(components.classes()))


def planar_twins(
    parallel_arcs: list[tuple[list[Pair], list[Pair]]], known_twins: dict[Pair, Pair] | None = None
) -> dict[Pair, Pair]:
    """Return the twins of endpoints, such that the diagram is planar.

    Args:
        parallel_arcs: Pairs of lists of endpoints (node, position) at the nodes u and v, one pair for each
            pair of adjacent nodes. If there is more than one arc between u and v, the arcs appear at v in the reverse
            cyclic order as at u. For loops, both lists are the same.
        known_twins: Pairs of endpoints that are known to be twins. They are ignored if there is no such planar diagram.

    Returns:
        dict: The twin of each endpoint. If the planar diagram is not unique, one of them is returned. If there
            is none, the diagram is not planar.
    """

    known_twins = known_twins or {}

    def is_valid(twins: dict[Pair, Pair]) -> bool:
        return all(twins.get(ep, twin) == twin for ep, twin in known_twins.items()) and is_planar(twins)

    def connect(us: list[Pair], vs: list[Pair], rotation: int) -> dict[Pair, Pair]:
        twins = {}
        for i, u in enumerate(us):
            v = vs[(rotation - 1 - i) % len(vs)]
            twins[u], twins[v] = v, u
        return twins

    def extend(twins: dict[Pair, Pair], remaining: list[tuple[list[Pair], list[Pair]]]) -> dict[Pair, Pair] | None:
        """Add the remaining arcs, or return None if this is not possible."""
        if not remaining:
            return twins
        us, vs = remaining[0]
        for rotation in range(0, len(us), 2 if us == vs else 1):  # an odd rotation connects a loop to itself
            new_twins = twins | connect(us, vs, rotation)
            if is_valid(new_twins) and (result := extend(new_twins, remaining[1:])):
                return result
        return None

    twins = {}
    for us, vs in parallel_arcs:
        twins |= connect(us, vs, 0)

    ambiguous = [(us, vs) for us, vs in parallel_arcs if len(us) > 1]
    if ambiguous and not is_valid(twins):
        unique = {}
        for us, vs in parallel_arcs:
            if len(us) == 1:
                unique |= connect(us, vs, 0)
        if result := extend(unique, ambiguous):
            return result
        if known_twins:
            return planar_twins(parallel_arcs)
    return twins
