"""The unplugging invariant T(G) of spatial graphs (Kauffman, 1989).

Let G be a spatial graph. At every vertex v of degree d choose two of the d incident
edges that stay joined at v, and cut the other d - 2 edges just next to v. After doing
this at every vertex, we obtain a link L together with some arcs that have free ends.
In 3-space an arc with a free end can be pulled back, so it carries no knotting. The
invariant T(G) is the multiset of the (isotopy classes of the) links obtained over all
prod_v C(deg v, 2) choices.

T(G) is invariant under the spatial graph moves: R1-R3 act on every constituent
unchanged, an R4 slide past a vertex becomes R2/R3 (if the strand passes through v) or
a slide past a free end, and an R5 twist at a vertex becomes a kink or a twist of free
ends.

Colored graphs: colors are stored in the ``"color"`` attribute of endpoints and move
together with the edges, so each component of a constituent can be labeled by the colors
it is made of. Two labelings are supported (parameter ``colors``):

- ``"set"``: the set of colors on the component, as a sorted tuple. If ``mixed_color``
  is given, a single color is kept as is and several colors become ``mixed_color``.
- ``"sequence"``: the sequence of color runs along the component. Consecutive equal
  colors are merged. On a closed component the sequence is cyclic (the last run is
  merged with the first) and is canonicalized to the lexicographically smallest
  rotation, taken over both reading directions for unoriented diagrams. On an open arc
  the canonical form is the smaller of the sequence and its reverse.

For colored graphs the free arcs are kept in the result as small unlinked arcs carrying
their label (which edges an arc is made of does not depend on the diagram). For
uncolored graphs they are dropped, as in Kauffman's definition.

Reference:
    Kauffman, L. H. (1989). Invariants of graphs in three-space. Transactions of the
    American Mathematical Society, 311(2), 697-710.
"""

__all__ = ["unplugging"]
__version__ = '0.2'
__author__ = 'Boštjan Gabrovšek'

from collections import Counter
from itertools import combinations

from knotpy.classes.planardiagram import PlanarDiagram
from knotpy.classes.node import Vertex, Crossing
from knotpy.algorithms.naming import unique_new_node_name
from knotpy.algorithms.rewire import replug_endpoint
from knotpy.algorithms.remove import remove_bivalent_vertices
from knotpy.algorithms.disjoint_union import add_unknot
from knotpy.algorithms.topology import edges as _edges
from knotpy.reidemeister.simplify import simplify as _simplify
from knotpy.algorithms.canonical import canonical

_COLOR_MODES = ("set", "sequence")


def _unplug(k: PlanarDiagram, node, unplug_endpoint_positions):
    """Unplug endpoints from the node: each unplugged endpoint is moved to a new leaf (degree-1 vertex).

    Args:
        k: Planar diagram (modified in place).
        node: The vertex to unplug endpoints from.
        unplug_endpoint_positions: Positions (indices) of the endpoints to unplug.
    """
    # remove from the last position on, so the remaining positions do not shift
    for position in sorted(unplug_endpoint_positions, reverse=True):
        new_node = unique_new_node_name(k)
        k.add_node(node_for_adding=new_node, create_using=Vertex, degree=1)
        replug_endpoint(k, source_endpoint=(node, position), destination_endpoint=(new_node, 0))


def _all_unpluggings(k: PlanarDiagram) -> list:
    """Return all diagrams obtained by keeping two endpoints at every vertex of degree > 2
    and unplugging the rest. The result has prod_v C(deg v, 2) diagrams."""
    stack = [k.copy()]
    result = []

    while stack:
        k = stack.pop()
        # the first vertex of degree > 2 (a fixed choice keeps the computation reproducible)
        v = next((v for v in k.vertices if k.degree(v) > 2), None)

        if v is None:
            result.append(k)
            continue

        deg = k.degree(v)
        for plugged in combinations(range(deg), 2):
            # keep v[i] and v[j] plugged, unplug all other endpoints
            unplug_k = k.copy()
            _unplug(unplug_k, node=v, unplug_endpoint_positions=set(range(deg)) - set(plugged))
            stack.append(unplug_k)

    return result


def _components(k: PlanarDiagram) -> list:
    """Return (endpoint path, is_closed) for every component of a diagram whose vertices have degree <= 2."""
    return [(path, k.degree(path[0].node) != 1) for path in _edges(k, join_bivalent_vertices=True)]


def _reduce_runs(colors: list, closed: bool) -> list:
    """Merge consecutive equal colors (cyclically if closed)."""
    runs = []
    for c in colors:
        if not runs or runs[-1] != c:
            runs.append(c)
    if closed and len(runs) > 1 and runs[0] == runs[-1]:
        runs.pop()
    return runs


def _sort_key(sequence):
    return tuple(str(c) for c in sequence)


def _canonical_sequence(colors: list, closed: bool, oriented: bool = False) -> tuple:
    """Canonical run sequence of the colors along a component.

    Closed components: lexicographically smallest rotation (also of the reversed sequence if not oriented).
    Open components: the sequence, or its reverse if smaller (if not oriented).
    """
    runs = _reduce_runs(colors, closed)
    directions = [runs] if oriented else [runs, runs[::-1]]
    if closed:
        candidates = [tuple(d[i:] + d[:i]) for d in directions for i in range(len(d))]
    else:
        candidates = [tuple(d) for d in directions]
    return min(candidates, key=_sort_key)


def _color_set(colors: list, mixed_color):
    """Label of a component in the "set" mode."""
    colors = tuple(sorted(set(colors), key=str))
    if mixed_color is None:
        return colors
    return colors[0] if len(colors) == 1 else mixed_color


def _label_components(k: PlanarDiagram, colors: str, mixed_color) -> None:
    """Replace the colors of endpoints by the label of the component they lie on (in place)."""
    oriented = k.is_oriented()
    for path, closed in _components(k):
        path_colors = [ep.attr["color"] for ep in path]
        if colors == "set":
            label = _color_set(path_colors, mixed_color)
        else:
            label = _canonical_sequence(path_colors, closed, oriented)
        for ep in path:
            ep.attr["color"] = label


def _replace_open_arcs(k: PlanarDiagram, keep: bool) -> None:
    """Remove the arcs with free ends from the diagram (in place).

    An arc with a free end can be pulled back in 3-space, so its crossings carry no information. If ``keep``
    is True, each arc is replaced by a small unlinked arc (two leaves) with the attributes of the original arc.
    """
    open_paths = [path for path, closed in _components(k) if not closed]
    if not open_paths:
        return

    open_endpoints = {(ep.node, ep.position) for path in open_paths for ep in path}
    open_nodes = {ep.node for path in open_paths for ep in path}
    arc_attributes = [dict(path[0].attr) for path in open_paths]

    # remove crossings that involve open arcs, and reconnect the closed strands passing through them
    for c in [node for node in open_nodes if isinstance(k.nodes[node], Crossing)]:
        for j in (0, 1):
            if (c, j) in open_endpoints or (c, j + 2) in open_endpoints:
                continue
            # the strand through positions j and j + 2 is closed: reconnect its neighbours
            a, b = k.nodes[c][j], k.nodes[c][j + 2]
            if a.node == c:  # the strand is a loop through this crossing only
                add_unknot(k, attr=dict(a.attr))
                continue
            k.set_endpoint(endpoint_for_setting=a, adjacent_endpoint=(b.node, b.position),
                           create_using=type(b), **b.attr)
            k.set_endpoint(endpoint_for_setting=b, adjacent_endpoint=(a.node, a.position),
                           create_using=type(a), **a.attr)
        k.remove_node(c, remove_incident_endpoints=False)

    # remove the leaves and bivalent vertices of open arcs
    for node in open_nodes:
        if node in k.nodes:
            k.remove_node(node, remove_incident_endpoints=False)

    if keep:
        for attr in arc_attributes:
            u = unique_new_node_name(k)
            k.add_node(node_for_adding=u, create_using=Vertex, degree=1)
            w = unique_new_node_name(k)
            k.add_node(node_for_adding=w, create_using=Vertex, degree=1)
            k.set_endpoint(endpoint_for_setting=(u, 0), adjacent_endpoint=(w, 0), **attr)
            k.set_endpoint(endpoint_for_setting=(w, 0), adjacent_endpoint=(u, 0), **attr)


def unplugging(k: PlanarDiagram, simplify: bool = True, mixed_color=None, colors: str = "set", default_color=None):
    """Compute the unplugging invariant T(G) of a (possibly colored) spatial graph.

    See the module docstring for the definition.

    Args:
        k: Spatial graph diagram.
        simplify: If True (default), simplify each constituent, put it into canonical form and return the sorted
            list of constituents (the invariant). If False, return the constituents unsimplified (after free arcs
            are removed and components are labeled), which is not an invariant.
        mixed_color: Only for ``colors="set"``. If None (default), a component is labeled by the sorted tuple of
            its colors. Otherwise a single color is kept as is, and several colors are replaced by ``mixed_color``.
        colors: Component labeling for colored diagrams, ``"set"`` (set of colors) or ``"sequence"`` (canonical
            cyclic sequence of color runs). Ignored for uncolored diagrams.
        default_color: Color given to uncolored endpoints if the diagram is only partly colored.

    Returns:
        list: Constituent knots/links. Isotopic spatial graphs give equal lists when ``simplify`` is True,
        provided the (heuristic) simplification reaches the same minimal diagrams.

    Raises:
        ValueError: If ``colors`` is invalid, or if the diagram is partly colored and ``default_color`` is None.
    """
    if colors not in _COLOR_MODES:
        raise ValueError(f"colors should be one of {_COLOR_MODES}, not {colors!r}.")

    k = k.copy()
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
        s = canonical(_simplify(c.copy(), keep_attributes=True))
        result.extend([s] * count)

    return sorted(result)
