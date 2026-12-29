"""Unplugging invariant T(G) of spatial graphs.

At every vertex v of a spatial graph G choose two incident edges that stay joined at v, and unplug the other
deg(v) - 2 edges. We obtain a link together with some arcs that have free ends. An arc with a free end can be pulled
back, so it is not knotted. The invariant T(G) is the multiset of links obtained by all ∏ C(deg(v), 2) choices.

T(G) is invariant under Reidemeister moves: R1-R3 act on every link, R4 becomes R2 and R3, or a slide past a free end,
and R5 becomes R1, or a twist of free ends.

If the endpoints are colored (attribute ``"color"``), the colors move together with the edges, and each component is
labelled by its colors:

- "set": the set of colors as a sorted tuple. If ``mixed_color`` is given, a single color is kept as it is, and several
  colors are replaced by ``mixed_color``.
- "sequence": the sequence of colors along the component, where consecutive equal colors are merged. The sequence of a
  closed component is cyclic. The canonical form is the lexicographically smallest rotation, over both directions if the
  diagram is unoriented. The canonical form for an open arc is the smaller of the sequence and its reverse.

For colored graphs the free arcs are kept as small unlinked arcs with their labels. For uncolored graphs they are
removed.

Reference:
    L. H. Kauffman, Invariants of graphs in three-space, Transactions of the American Mathematical Society 311 (1989),
    no. 2, 697-710.
"""

from __future__ import annotations

__all__ = ["unplugging"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import Counter
from collections.abc import Collection, Hashable
from itertools import combinations
from typing import Any

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.disjoint_union import (
    add_unknot,
    disjoint_union,
    disjoint_union_decomposition,
    is_disjoint_union,
)
from knotpy.algorithms.naming import unique_new_node_name
from knotpy.algorithms.remove import remove_bivalent_vertices
from knotpy.algorithms.rewire import replug_endpoint
from knotpy.algorithms.symmetry import flip
from knotpy.algorithms.topology import edges
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram
from knotpy.invariants._utils import _check_no_virtual_crossings
from knotpy.reidemeister.simplify import simplify as _simplify

_COLOR_MODES = ("set", "sequence")


def _unplug(k: Diagram, node: Hashable, positions: Collection[int]) -> None:
    """Move the endpoints at the given positions of the vertex to new vertices of degree 1, in place."""
    # start with the last position, so that the other positions do not change
    for position in sorted(positions, reverse=True):
        leaf = unique_new_node_name(k)
        k.add_vertex(leaf, degree=1)
        replug_endpoint(k, source_endpoint=(node, position), destination_endpoint=(leaf, 0))


def _all_unpluggings(k: Diagram) -> list[Diagram]:
    """Return all diagrams with two endpoints kept at every vertex of degree > 2 and the others unplugged."""
    stack = [k.copy()]
    result = []

    while stack:
        k = stack.pop()
        v = next((v for v in k.vertices if k.degree(v) > 2), None)
        if v is None:
            result.append(k)
            continue

        positions = set(range(k.degree(v)))
        for plugged in combinations(sorted(positions), 2):
            unplugged = k.copy()
            _unplug(unplugged, v, positions.difference(plugged))
            stack.append(unplugged)

    return result


def _components(k: Diagram) -> list[tuple[list[Endpoint], bool]]:
    """Return pairs (path of endpoints, is closed) for the components of a diagram with vertices of degree ≤ 2."""
    return [(path, k.degree(path[0].node) != 1) for path in edges(k, join_bivalent_vertices=True)]


def _canonical_sequence(colors: list, closed: bool, oriented: bool = False) -> tuple:
    """Return the canonical sequence of colors along a component, see the description of the module."""
    runs = [c for i, c in enumerate(colors) if i == 0 or c != colors[i - 1]]
    if closed and len(runs) > 1 and runs[0] == runs[-1]:
        runs.pop()

    candidates = [runs] if oriented else [runs, runs[::-1]]
    if closed:
        candidates = [c[i:] + c[:i] for c in candidates for i in range(len(c))]
    return min(map(tuple, candidates), key=lambda sequence: tuple(map(str, sequence)))


def _color_set(colors: list, mixed_color: Any) -> Any:
    """Return the sorted tuple of different colors, or a single color if ``mixed_color`` is given."""
    colors = tuple(sorted(set(colors), key=str))
    if mixed_color is None:
        return colors
    return colors[0] if len(colors) == 1 else mixed_color


def _label_components(k: Diagram, colors: str, mixed_color: Any) -> None:
    """Replace the colors of endpoints by the labels of their components, in place."""
    for path, closed in _components(k):
        path_colors = [ep["color"] for ep in path]
        if colors == "set":
            label = _color_set(path_colors, mixed_color)
        else:
            label = _canonical_sequence(path_colors, closed, k.is_oriented())
        for ep in path:
            ep.attr["color"] = label


def _replace_open_arcs(k: Diagram, keep: bool) -> None:
    """Remove the arcs with free ends in place. If ``keep`` is True, replace them by small unlinked arcs."""
    open_paths = [path for path, closed in _components(k) if not closed]
    if not open_paths:
        return

    open_endpoints = {(ep.node, ep.position) for path in open_paths for ep in path}
    open_nodes = {node for node, _ in open_endpoints}
    open_arcs = [(type(path[0]), type(path[-1]), dict(path[0].attr)) for path in open_paths]

    for c in [node for node in open_nodes if isinstance(k.nodes[node], Crossing)]:
        for position in (0, 1):
            if (c, position) in open_endpoints or (c, position + 2) in open_endpoints:
                continue
            # join the neighbours of the closed strand
            ep1, ep2 = k.nodes[c][position], k.nodes[c][position + 2]
            if ep1.node == c:
                add_unknot(k, attr=dict(ep1.attr))
            else:
                k.set_endpoint(ep1, ep2)
                k.set_endpoint(ep2, ep1)
        k.remove_node(c, remove_incident_endpoints=False)

    for node in open_nodes:
        if node in k.nodes:
            k.remove_node(node, remove_incident_endpoints=False)

    if keep:
        for start_type, end_type, attr in open_arcs:
            k.add_vertex(u := unique_new_node_name(k), degree=1)
            k.add_vertex(v := unique_new_node_name(k), degree=1)
            k.set_arc((start_type(u, 0, **attr), end_type(v, 0, **attr)))


def _simplify_link(k: Diagram) -> Diagram:
    """Return the simplified link in canonical form.

    A link can have several minimal diagrams, e.g. the Whitehead link with the self-crossing on either of the colored
    components. To always choose the same one, the search includes flypes and the diagram seen from the other side. The
    disjoint components are simplified separately, since flypes are not found if there are other components.
    """
    components = disjoint_union_decomposition(k)
    if not components:
        return canonical(k)
    if len(components) == 1:
        s = min(canonical(_simplify(c, flype=True, keep_attributes=True)) for c in (k, flip(k, inplace=False)))
        if not is_disjoint_union(s):
            return s
        components = disjoint_union_decomposition(s)  # the link is split
    s = canonical(disjoint_union(*map(_simplify_link, components)))
    s.name = k.name
    return s


def unplugging(
    k: Diagram, simplify: bool = True, mixed_color: Any = None, colors: str = "set", default_color: Any = None
) -> list[Diagram]:
    """Return the unplugging invariant T(G) of a spatial graph, see the description of the module.

    Args:
        k: Diagram, the colors are given by the attribute ``"color"`` of the endpoints.
        simplify: If True, return the sorted list of simplified links in canonical form. If False, return the links as
            they are obtained, which is not an invariant.
        mixed_color: Label of components with several colors, used only for ``colors="set"``.
        colors: Label of the components, "set" or "sequence".
        default_color: Color of the uncolored endpoints, if only some of the endpoints are colored.

    Returns:
        list: Diagrams of links. The lists are equal for equivalent graphs, provided that the simplification finds the
        same minimal diagrams.

    Raises:
        ValueError: If the diagram has virtual crossings, if ``colors`` is unknown, or if only some endpoints are colored
            and ``default_color`` is None.

    Example:
        >>> import knotpy as kp
        >>> [len(link) for link in kp.unplugging(kp.theta("t3_1"))]  # numbers of nodes
        [0, 0, 0, 0, 0, 0, 1, 1, 3]
    """
    if colors not in _COLOR_MODES:
        raise ValueError(f"colors should be one of {_COLOR_MODES}, not {colors!r}.")
    _check_no_virtual_crossings(k, "unplugging invariant")

    k = k.copy()
    k.attr.pop("framing", None)  # the links are not framed
    colored = [("color" in ep.attr) for ep in k.endpoints]
    is_colored = any(colored)

    if is_colored and not all(colored):
        if default_color is None:
            raise ValueError("The diagram is only partly colored; set default_color for the uncolored endpoints.")
        for ep in k.endpoints:
            ep.attr.setdefault("color", default_color)

    constituents = []
    for c in _all_unpluggings(k):
        if is_colored:
            _label_components(c, colors=colors, mixed_color=mixed_color)
        _replace_open_arcs(c, keep=is_colored)
        remove_bivalent_vertices(c)
        constituents.append(c)

    if not simplify:
        return constituents

    # simplify each distinct constituent only once
    multiplicity = Counter(canonical(c) for c in constituents)
    result = []
    for c, count in multiplicity.items():
        s = _simplify_link(c)
        result.extend([s] * count)

    return sorted(result)
