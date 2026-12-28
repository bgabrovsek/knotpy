"""Families of graphs, unlinks, and generation of all small knotted diagrams."""

from __future__ import annotations

__all__ = ["bouquet", "cycle_graph", "generate_knotted_diagrams", "path_graph", "star_graph", "unknot", "unlink",
           "vertices_to_crossings", "project", "wheel_graph"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Collection, Hashable, Iterator

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.disjoint_union import add_unknot
from knotpy.algorithms.naming import generate_node_names
from knotpy.algorithms.symmetry import mirror
from knotpy.algorithms.topology import loops as get_loops
from knotpy.classes.node.crossing import Crossing
from knotpy.classes.node.vertex import Vertex
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram, PlanarDiagram
from knotpy.tables.graph_generation import generate_planar_graphs
from knotpy.utils.set_utils import powerset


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


def _connected_graphs(n: int, degrees: set[int]) -> Iterator[PlanarDiagram]:
    """Generate all connected plane graphs without loops with n vertices of the given degrees.

    A graph and its mirror image are both given if they are different.
    """
    if n < 2:
        return
    if degrees == {4}:  # faster: the duals of quadrangulations, where a vertex of degree 1 is dual to a loop
        for g in generate_planar_graphs(n + 2, "general_quadrangulation", dual=True, orientation_preserving=True):
            if not get_loops(g):
                yield g
    else:
        yield from generate_planar_graphs(n, "polytope", degrees=degrees, parallel_edges=True,
                                          orientation_preserving=True)


def generate_knotted_diagrams(
    n: int | Collection[int], vertex_degrees: int | Collection[int] | None = None
) -> Iterator[PlanarDiagram]:
    """Generate all connected diagrams with ``n`` singularities (crossings and vertices), one by one.

    The diagrams are obtained from all connected plane graphs with n vertices, where parallel edges are allowed and
    loops are not. The vertices of degree 4 are replaced by crossings in all possible ways: by both crossings, and if 4
    is one of the ``vertex_degrees``, they can also stay vertices.

    Each diagram appears once up to an orientation-preserving homeomorphism of the sphere, so a diagram and its mirror
    image both appear if they are different. The diagrams are not simplified, so many of them represent the same knot.
    Diagrams with loops (kinks) and disconnected diagrams are not included.

    Args:
        n: Number of crossings and vertices together, or several such numbers.
        vertex_degrees: Allowed degree or degrees of the vertices. If it is None or empty, the diagrams have no
            vertices, i.e. they are knots and links. Otherwise, each diagram has at least one vertex.

    Yields:
        PlanarDiagram: Diagrams in the canonical form, for each n in increasing order.

    Raises:
        ValueError: If a number of singularities is not positive, or if a degree is not positive.

    Example:
        Knots and links, knotoids and similar diagrams (vertices of degree 1), theta curves, handcuffs and similar
        diagrams (degree 3):

        >>> len(list(generate_knotted_diagrams(3)))
        4
        >>> len(list(generate_knotted_diagrams(4, vertex_degrees=1)))
        9
        >>> len(list(generate_knotted_diagrams([2, 3, 4], vertex_degrees=3)))
        23
    """
    numbers = [n] if isinstance(n, int) else sorted(set(n))
    degrees = {vertex_degrees} if isinstance(vertex_degrees, int) else set(vertex_degrees or ())
    if any(number < 1 for number in numbers):
        raise ValueError("The number of singularities must be positive.")
    if any(degree < 1 for degree in degrees):
        raise ValueError("The degrees of the vertices must be positive.")
    return _knotted_diagrams(numbers, degrees)


def _knotted_diagrams(numbers: list[int], degrees: set[int]) -> Iterator[PlanarDiagram]:
    """Generate the diagrams of :func:`generate_knotted_diagrams`, after the arguments are checked."""
    for number in numbers:
        for g in _connected_graphs(number, degrees | {4}):
            four_valent = [v for v in g.vertices if g.degree(v) == 4]
            # diagrams from different graphs are different, so duplicates can only come from the symmetries of one graph
            diagrams = set()
            for crossings in powerset(four_valent) if 4 in degrees else [four_valent]:
                if len(crossings) < number or not degrees:
                    diagrams.update(map(canonical, vertices_to_crossings(g, crossings, all_crossing_signs=True)))
            yield from sorted(diagrams)
