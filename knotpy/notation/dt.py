"""Dowker-Thistlethwaite (DT) notation, see https://knotinfo.org/descriptions/dt_notation.html.

Travel along the knot and label the passes through crossings by 1, 2, 3, .... Every crossing gets an odd and an even
label. The notation is the list of even labels that are paired with 1, 3, 5, ..., e.g. ``[4, 6, 2]`` for the trefoil.
The even label is negative if the odd label is on the under-arc. For links, continue labeling along the next component,
so the notation is a list for each component, e.g. ``[[6, 8], [2, 4]]``.

The notation determines prime knots and prime non-split links up to mirror image, but not composite knots and split
links.
"""

import re
from collections.abc import Iterable

from knotpy.classes.endpoint import IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import OrientedPlanarDiagram, PlanarDiagram
from knotpy.notation._planar import Pair, is_planar

__all__ = ["from_dt_notation", "to_dt_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


def _parse_components(notation: str | Iterable[int] | Iterable[Iterable[int]]) -> list[list[int]]:
    """Return the even labels of each component.

    Example:
        >>> _parse_components("[4, 6, 2]"), _parse_components("[{6, 8}, {2, 4}]")
        ([[4, 6, 2]], [[6, 8], [2, 4]])
    """
    if isinstance(notation, str):
        pattern = r"[\[{(]([^\[\]{}()]*)[\]})]"
        if re.search(r"[^\[\]{}(),\s]", re.sub(pattern, "", notation)) and re.search(r"[\[{(]", notation):
            raise ValueError(f"Invalid DT notation: {notation}")
        components = [re.findall(r"[^,\s]+", s) for s in re.findall(pattern, notation) or [notation]]
        components = [component for component in components if component]
    else:
        components = list(notation)
        if components and not isinstance(components[0], Iterable):
            components = [components]

    try:
        components = [[int(label) for label in component] for component in components]
    except (TypeError, ValueError) as error:
        raise ValueError(f"Invalid DT notation: {notation}") from error

    labels = sorted(abs(label) for component in components for label in component)
    if labels != list(range(2, 2 * len(labels) + 1, 2)) or not all(components):
        raise ValueError(f"Invalid DT notation, the labels must be 2, 4, ..., 2n in some order: {notation}")
    return components


def _over_arc_positions(arcs: dict[int, int], crossings: dict[int, tuple[int, bool]]) -> dict[int, int]:
    """Return the position (1 or 3) at which the over-arc enters each crossing, such that the diagram is planar.

    Args:
        arcs: Arcs, given by the consecutive labels {label: next label}.
        crossings: Crossing and True for over-arcs (False for under-arcs) for each label.

    Raises:
        ValueError: If there is no such diagram.
    """
    neighbors = {crossing: [] for crossing, _ in crossings.values()}
    for label, next_label in arcs.items():
        neighbors[crossings[label][0]].append(crossings[next_label][0])
        neighbors[crossings[next_label][0]].append(crossings[label][0])

    # add crossings one by one, start with those with most neighbors, since they have less freedom
    order = []
    number_of_neighbors = dict.fromkeys(neighbors, 0)
    while number_of_neighbors:
        crossing = max(number_of_neighbors, key=number_of_neighbors.get)
        del number_of_neighbors[crossing]
        order.append(crossing)
        for neighbor in neighbors[crossing]:
            if neighbor in number_of_neighbors:
                number_of_neighbors[neighbor] += 1

    stack = [{}]
    while stack:
        positions = stack.pop()
        if len(positions) == len(order):
            return positions
        for position in (1, 3):
            new_positions = positions | {order[len(positions)]: position}
            ends = _connect(arcs, crossings, new_positions)
            if is_planar(ends | {end: start for start, end in ends.items()}):
                stack.append(new_positions)

    raise ValueError("Invalid DT notation, there is no planar diagram with these labels.")


def _connect(
    arcs: dict[int, int], crossings: dict[int, tuple[int, bool]], over_positions: dict[int, int]
) -> dict[Pair, Pair]:
    """Return the arcs {start: end} between crossings in ``over_positions``, an endpoint is (crossing, position)."""
    ends = {}
    for label, next_label in arcs.items():
        (crossing, over), (next_crossing, next_over) = crossings[label], crossings[next_label]
        if crossing in over_positions and next_crossing in over_positions:
            start = crossing, 4 - over_positions[crossing] if over else 2
            ends[start] = next_crossing, over_positions[next_crossing] if next_over else 0
    return ends


def from_dt_notation(
    notation: str | Iterable[int] | Iterable[Iterable[int]], oriented: bool = False
) -> PlanarDiagram | OrientedPlanarDiagram:
    """Return a diagram of a knot or link from the DT notation.

    The notation does not determine the mirror image, so one of the two is returned.

    Args:
        notation: List of even labels, for links a list for each component. Strings are also accepted, e.g.
            ``"[4, 6, 2]"`` (KnotInfo), ``"[{6, 8}, {2, 4}]"`` (LinkInfo), or ``"4 6 2"``.
        oriented: If True, the diagram is oriented in the direction of the labels.

    Raises:
        ValueError: If the notation is not valid.

    Example:
        >>> from_dt_notation([4, 6, 2])
        Diagram a → X(b1 c0 c3 b2), b → X(c1 a0 a3 c2), c → X(a1 b0 b3 a2)
    """
    from knotpy.algorithms.naming import generate_node_names  # avoids a circular import

    crossings = {}  # {label: (crossing, True for over-arcs)}
    arcs = {}  # {label: next label}
    odd_label = 1
    for component in _parse_components(notation):
        first_label = odd_label
        for even_label in component:
            crossing = (odd_label - 1) // 2
            crossings[odd_label] = crossing, even_label > 0
            crossings[abs(even_label)] = crossing, even_label < 0
            arcs |= {odd_label: odd_label + 1, odd_label + 1: odd_label + 2}
            odd_label += 2
        arcs[odd_label - 1] = first_label

    ends = _connect(arcs, crossings, _over_arc_positions(arcs, crossings))
    names = generate_node_names(len(crossings) // 2)

    k = OrientedPlanarDiagram() if oriented else PlanarDiagram()
    k.add_crossings_from(names)
    for (crossing, position), (end_crossing, end_position) in ends.items():
        start, end = (names[crossing], position), (names[end_crossing], end_position)
        k.set_arc((OutgoingEndpoint(*start), IngoingEndpoint(*end)) if oriented else (start, end))
    return k


def _strands(k: PlanarDiagram) -> list[list[Pair]]:
    """Return the strands of each component in the order of travel.

    A strand is (crossing, 1) for an over-arc and (crossing, 0) for an under-arc. The components start such that every
    crossing gets an odd and an even label.
    """
    components = []
    labels = {}
    while len(labels) < 2 * len(k):
        # start at a crossing with a labeled component, if there is one
        node, parity = min(
            ((node, parity) for node in k.crossings for parity in (0, 1) if (node, parity) not in labels),
            key=lambda strand: ((strand[0], 1 - strand[1]) not in labels, strand[0], -strand[1]),
        )
        ep = k.endpoint_from_pair((node, parity))
        if k.is_oriented() and isinstance(ep, OutgoingEndpoint):
            ep = k.endpoint_from_pair((node, parity + 2))
        if labels.get((node, 1 - parity), 0) % 2 == 1:
            ep = k.twin((node, (ep.position + 2) % 4))

        components.append([])
        while (strand := (ep.node, ep.position % 2)) not in labels:
            labels[strand] = len(labels) + 1
            components[-1].append(strand)
            ep = k.twin((ep.node, (ep.position + 2) % 4))
    return components


def _even_labels(components: list[list[Pair]]) -> list[list[int]]:
    """Return the DT notation from the strands, see :func:`_strands`. The first label is made positive."""
    labels = {}
    for component in components:
        for strand in component:
            labels[strand] = len(labels) + 1

    _, first_over = components[0][0]
    return [
        [labels[node, 1 - over] * (1 if over == first_over else -1) for node, over in component[::2]]
        for component in components
    ]


def to_dt_notation(k: PlanarDiagram | OrientedPlanarDiagram) -> list[int] | list[list[int]]:
    """Return the DT notation of a knot or link diagram.

    For knots, the smallest notation by absolute values is chosen among all starting points (and both directions, if the
    diagram is unoriented), as in KnotInfo. Since the notation does not determine the mirror image, the signs are chosen
    such that the first label is positive.

    Args:
        k: Diagram of a knot or link.

    Returns:
        list: Even labels, for links a list of even labels for each component.

    Raises:
        ValueError: If the diagram contains nodes that are not crossings.

    Example:
        >>> import knotpy as kp
        >>> to_dt_notation(kp.knot("3_1"))
        [4, 6, 2]
    """
    if any(not isinstance(k.nodes[node], Crossing) for node in k.nodes):
        raise ValueError("DT notation is only defined for diagrams with (classical) crossings.")

    components = _strands(k)
    if len(components) > 1:
        return _even_labels(components)
    if not components:
        return []

    strands = components[0]
    directions = [strands] if k.is_oriented() else [strands, strands[::-1]]
    notations = [_even_labels([s[i:] + s[:i]])[0] for s in directions for i in range(len(s))]
    return min(notations, key=lambda notation: ([abs(label) for label in notation], notation))
