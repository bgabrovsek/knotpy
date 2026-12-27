"""Families of graphs, unlinks, and generation of all small graphs and knot diagrams."""

from __future__ import annotations

__all__ = ["bouquet", "cycle_graph", "generate_knot_diagrams", "generate_simple_graphs", "path_graph", "star_graph",
           "unknot", "unlink", "vertices_to_crossings", "project", "wheel_graph"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Collection, Hashable, Iterator, Sequence

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.components_link import number_of_link_components
from knotpy.algorithms.degree_sequence import degree_sequence
from knotpy.algorithms.disjoint_union import add_unknot
from knotpy.algorithms.insert import insert_arc, insert_loop, parallelize_arc
from knotpy.algorithms.naming import generate_node_names, unique_new_node_name
from knotpy.algorithms.symmetry import mirror
from knotpy.algorithms.topology import loops as get_loops
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.freezing import lock
from knotpy.classes.node.crossing import Crossing
from knotpy.classes.node.vertex import Vertex
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram, PlanarDiagram
from knotpy.utils.set_utils import LeveledSet, powerset


def _empty_graph(name: str, number_of_vertices: int) -> tuple[PlanarDiagram, list[str]]:
    """Return a graph without arcs and the list of its vertices."""
    k = PlanarDiagram(name=name)
    vertices = generate_node_names(number_of_vertices)
    k.add_vertices_from(vertices)
    return k, vertices


def path_graph(number_of_vertices: int) -> PlanarDiagram:
    """Return the path graph Pₙ.

    Example:
        >>> path_graph(3)
        Diagram named P_3 a → V(b1), b → V(c0 a0), c → V(b0)
    """
    n = number_of_vertices
    k, v = _empty_graph(f"P_{n}", n)
    for i in range(n - 1):
        k.set_arc(((v[i], 0), (v[i + 1], 0 if i == n - 2 else 1)))
    return k


def cycle_graph(number_of_vertices: int) -> PlanarDiagram:
    """Return the cycle graph Cₙ. If n = 1, it is a vertex with a loop."""
    n = number_of_vertices
    k, v = _empty_graph(f"C_{n}", n)
    for i in range(n):
        k.set_arc(((v[i], 0), (v[(i + 1) % n], 1)))
    return k


def wheel_graph(number_of_vertices: int) -> PlanarDiagram:
    """Return the wheel graph Wₙ: a cycle with n - 1 vertices and a central vertex, adjacent to all of them."""
    n = number_of_vertices - 1
    k, (center, *rim) = _empty_graph(f"W_{n + 1}", n + 1)
    for i in range(n):
        k.set_arc(((center, i), (rim[i], 0)))
        k.set_arc(((rim[i], 2), (rim[(i + 1) % n], 1)))
    return k


def star_graph(number_of_vertices: int) -> PlanarDiagram:
    """Return the star graph Sₙ: a central vertex, adjacent to n - 1 leaves."""
    k, (center, *leaves) = _empty_graph(f"S_{number_of_vertices}", number_of_vertices)
    for i, leaf in enumerate(leaves):
        k.set_arc(((center, i), (leaf, 0)))
    return k


def bouquet(number_of_arcs: int) -> PlanarDiagram:
    """Return the bouquet Bₙ: a vertex with n loops, which are not nested."""
    k, (v,) = _empty_graph(f"B_{number_of_arcs}", 1)
    for i in range(number_of_arcs):
        k.set_arc(((v, 2 * i), (v, 2 * i + 1)))
    return k


def parallel_edges(number_of_arcs: int) -> PlanarDiagram:
    """Return the graph Eₙ: two vertices with n parallel arcs."""
    k, (a, b) = _empty_graph(f"E_{number_of_arcs}", 2)
    for i in range(number_of_arcs):
        k.set_arc(((a, i), (b, number_of_arcs - i - 1)))
    return k


def vertices_to_crossings(
    g: PlanarDiagram,
    vertices: Collection[Hashable] | Hashable | None = None,
    all_crossing_signs: bool = False,
) -> PlanarDiagram | list[PlanarDiagram]:
    """Replace 4-valent vertices by crossings.

    Args:
        g: Diagram.
        vertices: Vertex or vertices to replace. If None, all 4-valent vertices are replaced.
        all_crossing_signs: If True, return the list of all 2ⁿ diagrams, where n is the number of replaced vertices.

    Raises:
        ValueError: If a vertex does not exist or is not 4-valent.
    """
    if vertices is None:
        vertices = [v for v in g.vertices if g.degree(v) == 4]
    elif not isinstance(vertices, (list, tuple, dict, set, frozenset)):
        vertices = [vertices]

    g_vertices = set(g.vertices)
    for v in vertices:
        if v not in g_vertices:
            raise ValueError(f"Cannot convert {v!r} to a crossing, since it is not a vertex")
        if g.degree(v) != 4:
            raise ValueError("Cannot convert a vertex to a crossing if it is not of degree 4")

    k = g.copy()
    k.convert_nodes(vertices, Crossing)
    if not all_crossing_signs:
        return k
    return [mirror(k, crossings=crossings, inplace=False) for crossings in powerset(vertices)]


def project(k: Diagram) -> Diagram:
    """Return the projection of the diagram, i.e. the graph where the crossings are replaced by vertices."""
    k = k.copy()
    k.convert_nodes(k.crossings, Vertex)
    return k


def unknot(oriented: bool = False) -> Diagram:
    """Return the unknot diagram without crossings, i.e. a bivalent vertex with a loop."""
    return unlink(1, oriented)


def unlink(number_of_components: int, oriented: bool = False) -> Diagram:
    """Return the unlink diagram without crossings, see :func:`unknot`."""
    return add_unknot(OrientedPlanarDiagram() if oriented else PlanarDiagram(), number_of_components)


def _non_adjacent_pairs(face: Sequence[Endpoint]) -> Iterator[tuple[Endpoint, Endpoint]]:
    """Iterate over pairs of endpoints that are not neighbours in the face and lie at different vertices."""
    n = len(face)
    for i in range(n):
        for j in range(i + 2, n if i else n - 1):
            if face[i].node != face[j].node:
                yield face[i], face[j]


def _one_arc_extensions(
    g: PlanarDiagram, max_vertices: int, max_degree: int, parallel_edges: bool, loops: bool
) -> Iterator[PlanarDiagram]:
    """Iterate over the connected plane graphs with one more arc, which have ``g`` as a subgraph."""
    free = {v for v in g.vertices if g.degree(v) < max_degree}

    if len(g) < max_vertices:
        for ep in g.endpoints:
            if ep.node in free:
                extension = g.copy()
                leaf = unique_new_node_name(extension)
                extension.add_vertex(leaf)
                insert_arc(extension, (ep, (leaf, 0)))
                yield extension

    neighbours = {frozenset(ep.node for ep in arc) for arc in g.arcs}
    for face in g.faces:
        for ep1, ep2 in _non_adjacent_pairs(face):
            if ep1.node in free and ep2.node in free:
                if parallel_edges or frozenset((ep1.node, ep2.node)) not in neighbours:
                    extension = g.copy()
                    insert_arc(extension, (ep1, ep2))
                    yield extension

    if parallel_edges:
        for arc in g.arcs:
            ep1, ep2 = arc
            if ep1.node != ep2.node and ep1.node in free and ep2.node in free:
                extension = g.copy()
                parallelize_arc(extension, arc)
                yield extension

    if loops:
        for ep in g.endpoints:
            if g.degree(ep.node) + 2 <= max_degree:
                extension = g.copy()
                insert_loop(extension, ep)
                yield extension


def generate_simple_graphs(
    n: int, degrees: int | Collection[int], parallel_edges: bool = True, loops: bool = True
) -> list[PlanarDiagram]:
    """Return all connected plane graphs with at least one arc, at most ``n`` vertices, and the given degrees.

    Each graph appears once up to an orientation-preserving homeomorphism of the sphere, so a graph and its mirror image
    can both appear. The graphs are in the canonical form. They are generated by adding arcs one by one, so the function
    is slow for large ``n``.

    Args:
        n: Maximal number of vertices.
        degrees: Allowed degree or degrees of the vertices.
        parallel_edges: If True, allow more arcs between two vertices.
        loops: If True, allow loops.

    Returns:
        list: Graphs, sorted by the number of vertices, number of arcs, and number of loops (from the largest).

    Example:
        >>> [len(generate_simple_graphs(n, 3)) for n in (2, 4)]
        [2, 8]
    """
    degrees = {degrees} if isinstance(degrees, int) else set(degrees)
    max_degree = max(degrees)

    seeds = []
    if n >= 2:
        seeds.append(path_graph(2))
    if n >= 1 and loops and max_degree >= 2:
        seeds.append(cycle_graph(1))
    for g in seeds:
        g.attr.clear()

    graphs = LeveledSet(lock(canonical(g)) for g in seeds)  # level i has the graphs with i + 1 arcs
    while not graphs.is_level_empty(-1):
        graphs.new_level()
        for g in graphs.iter_level(-2):
            for extension in _one_arc_extensions(g, n, max_degree, parallel_edges, loops):
                graphs.add(lock(canonical(extension)))

    result = [g for g in graphs if degrees.issuperset(degree_sequence(g))]
    return sorted(sorted(result), key=lambda g: (len(g.vertices), len(g.endpoints), -len(get_loops(g))))


def generate_knot_diagrams(n: int, kinks: bool = False) -> list[PlanarDiagram]:
    """Return all knot diagrams with 1 to ``n`` crossings, up to an orientation-preserving homeomorphism of the sphere.

    Args:
        n: Maximal number of crossings.
        kinks: If True, include diagrams with kinks.

    Example:
        >>> [k.number_of_crossings for k in generate_knot_diagrams(3)]
        [3, 3, 3, 3]
    """
    knots = []
    for g in generate_simple_graphs(n, degrees=4, loops=kinks):
        if number_of_link_components(vertices_to_crossings(g)) == 1:
            knots.extend(sorted({canonical(k) for k in vertices_to_crossings(g, all_crossing_signs=True)}))
    return knots
