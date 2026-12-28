"""Generation of all plane graphs in a family, the interface of the subpackage."""

from __future__ import annotations

__all__ = ["generate_planar_graphs", "count_planar_graphs"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass, replace

from knotpy.algorithms.duality import dual_planar_diagram
from knotpy.algorithms.naming import generate_node_names
from knotpy.classes.planardiagram import PlanarDiagram

from .disktriangulations import disk_to_diagram, generate_disk_maps
from .diskquadrangulations import generate_disk_quadrangulation_maps
from .dart_map import DartMap, Face
from .looptriangulations import _has_special_configuration, generate_one_connected_maps
from .multitriangulations import generate_two_connected_maps
from .parallel_edges import generate_maps_with_parallel_edges, has_degrees, parse_degrees
from .polytopes import generate_polytope_maps
from .quadrangulations import generate_simple_quadrangulation_maps
from .generalquadrangulations import generate_general_quadrangulation_maps
from .symmetry import automorphism_group
from .triangulations import generate_triangulation_maps


_DISK_FAMILIES = ("disk_triangulation", "disk_quadrangulation", "general_disk_quadrangulation")
_FAMILIES = ("triangulation", "apollonian", "eulerian_triangulation", "quadrangulation", "general_quadrangulation",
             "polytope", "bipartite_polytope", *_DISK_FAMILIES)


def _has_nontrivial_group(graph: DartMap, orientation_preserving: bool, outer=None) -> bool:
    group = automorphism_group(graph, outer=outer)
    return (group.orientation_preserving if orientation_preserving else group.order) > 1


def _check_split(residue: int | None, modulus: int | None) -> None:
    if (residue is None) != (modulus is None):
        raise ValueError("residue and modulus must be supplied together")
    if modulus is not None and (modulus < 1 or residue < 0 or residue >= modulus):
        raise ValueError("split requires 0 <= residue < modulus")


@dataclass(frozen=True, slots=True)
class PlantriOptions:
    """Arguments of :func:`generate_planar_graphs` that select the graphs, with the default values of the family."""

    vertices: int
    family: str = "triangulation"
    connectivity: int | None = None
    min_degree: int | None = None
    max_degree: int | None = None
    orientation_preserving: bool = False
    exact_connectivity: bool = False
    allow_special: bool = False
    outer_size_min: int | None = None
    outer_size_max: int | None = None
    boundary_min_degree: int | None = None
    no_chords: bool = False
    no_straight_circuits: bool = False
    min_edges: int | None = None
    max_edges: int | None = None
    max_face_size: int | None = None

    def __post_init__(self) -> None:
        if self.family not in _FAMILIES:
            raise ValueError(f"unknown graph family: {self.family!r}, the families are {', '.join(_FAMILIES)}")
        general_quad = self.family in ("general_quadrangulation", "general_disk_quadrangulation")
        simple_disk_quad = self.family == "disk_quadrangulation"
        polytope = self.family in ("polytope", "bipartite_polytope")
        requested_connectivity = self.connectivity
        if self.connectivity is None:
            object.__setattr__(self, "connectivity", 1 if general_quad else 2 if simple_disk_quad else 3)
        if self.min_degree is None:
            if general_quad:
                degree = 1
            elif simple_disk_quad:
                degree = 2
            elif polytope and requested_connectivity in (1, 2):
                degree = requested_connectivity
            else:
                degree = 3
            object.__setattr__(self, "min_degree", degree)
        if self.boundary_min_degree is None:
            object.__setattr__(self, "boundary_min_degree", 1 if self.family == "general_disk_quadrangulation" else 2)

    def disk_maps(self):
        if self.family not in _DISK_FAMILIES:
            raise ValueError("disk_maps is only for disk graph families")
        if self.allow_special:
            raise ValueError("special loop configurations are not defined for disk triangulations")
        if self.min_edges is not None or self.max_edges is not None or self.max_face_size is not None:
            raise ValueError("edge and face bounds require a polytope family")
        if self.family != "disk_triangulation":
            yield from generate_disk_quadrangulation_maps(
                self.vertices,
                simple=self.family == "disk_quadrangulation",
                connectivity=self.connectivity,
                min_degree=self.min_degree,
                max_degree=self.max_degree,
                outer_size_min=self.outer_size_min,
                outer_size_max=self.outer_size_max,
                boundary_min_degree=self.boundary_min_degree,
                no_chords=self.no_chords,
                no_straight_circuits=self.no_straight_circuits,
                orientation_preserving=self.orientation_preserving,
                exact_connectivity=self.exact_connectivity,
            )
            return
        if self.no_chords or self.no_straight_circuits:
            raise ValueError("chord and straight-circuit filters require a disk quadrangulation family")
        yield from generate_disk_maps(
            self.vertices,
            connectivity=self.connectivity,
            min_degree=self.min_degree,
            outer_size_min=self.outer_size_min,
            outer_size_max=self.outer_size_max,
            boundary_min_degree=self.boundary_min_degree,
            max_degree=self.max_degree,
            orientation_preserving=self.orientation_preserving,
            exact_connectivity=self.exact_connectivity,
        )

    def maps(self) -> Iterator[DartMap]:
        if self.outer_size_min is not None or self.outer_size_max is not None or self.boundary_min_degree != 2:
            raise ValueError("outer-face options require a disk family")
        if self.no_chords or self.no_straight_circuits:
            raise ValueError("chord and straight-circuit filters require a disk quadrangulation family")
        if self.family == "general_quadrangulation":
            if self.allow_special:
                raise ValueError("special loop configurations are not defined for general quadrangulations")
            if self.min_edges is not None or self.max_edges is not None or self.max_face_size is not None:
                raise ValueError("edge and face bounds require a polytope family")
            yield from generate_general_quadrangulation_maps(
                self.vertices,
                connectivity=self.connectivity,
                min_degree=self.min_degree,
                max_degree=self.max_degree,
                orientation_preserving=self.orientation_preserving,
                exact_connectivity=self.exact_connectivity,
            )
            return
        if self.family == "quadrangulation":
            if self.allow_special:
                raise ValueError("special loop configurations are not defined for simple quadrangulations")
            if self.min_edges is not None or self.max_edges is not None or self.max_face_size is not None:
                raise ValueError("edge and face bounds require a polytope family")
            yield from generate_simple_quadrangulation_maps(
                self.vertices,
                connectivity=self.connectivity,
                min_degree=self.min_degree,
                max_degree=self.max_degree,
                orientation_preserving=self.orientation_preserving,
                exact_connectivity=self.exact_connectivity,
            )
            return
        if self.family in ("polytope", "bipartite_polytope"):
            if self.allow_special:
                raise ValueError("special loop configurations are not defined for polytopes")
            yield from generate_polytope_maps(
                self.vertices,
                connectivity=self.connectivity,
                min_degree=self.min_degree,
                max_degree=self.max_degree,
                min_edges=self.min_edges,
                max_edges=self.max_edges,
                max_face_size=self.max_face_size,
                orientation_preserving=self.orientation_preserving,
                exact_connectivity=self.exact_connectivity,
                bipartite=self.family == "bipartite_polytope",
            )
            return
        if self.min_edges is not None or self.max_edges is not None or self.max_face_size is not None:
            raise ValueError("edge and face bounds require a polytope family")
        if self.family in ("triangulation", "apollonian", "eulerian_triangulation"):
            if self.allow_special and (self.family != "triangulation" or self.connectivity != 1):
                raise ValueError("special configurations are only defined for connectivity 1 triangulations")
            if self.family == "triangulation" and self.connectivity == 1:
                for graph in generate_one_connected_maps(
                    self.vertices,
                    min_degree=self.min_degree,
                    max_degree=self.max_degree,
                    orientation_preserving=self.orientation_preserving,
                    exact_connectivity=self.exact_connectivity,
                ):
                    if self.allow_special or not _has_special_configuration(graph):
                        yield graph
                return
            if self.family == "triangulation" and self.connectivity == 2:
                yield from generate_two_connected_maps(
                    self.vertices,
                    max_degree=self.max_degree,
                    orientation_preserving=self.orientation_preserving,
                    exact_connectivity=self.exact_connectivity,
                    min_degree=self.min_degree,
                )
                return
            yield from generate_triangulation_maps(
                self.vertices,
                connectivity=self.connectivity,
                min_degree=self.min_degree,
                max_degree=self.max_degree,
                orientation_preserving=self.orientation_preserving,
                apollonian=self.family == "apollonian",
                eulerian=self.family == "eulerian_triangulation",
                exact_connectivity=self.exact_connectivity,
            )
        else:
            raise ValueError("maps is not for disk graph families")


def _maps_with_parallel_edges(
    options: PlantriOptions, allowed: set[int], sequence: list[int] | None
) -> Iterator[DartMap]:
    """Yield the graphs of a polytope family with additional parallel edges, where all bounds are for the final graph."""
    # the connectivity and bipartiteness do not depend on parallel edges, the other bounds do
    simple = replace(options, min_degree=1, max_degree=None, min_edges=None, max_edges=None, max_face_size=None)
    for graph in generate_maps_with_parallel_edges(simple.maps(), allowed, sequence, options.orientation_preserving):
        degrees = list(map(len, graph.rotations))
        if min(degrees) >= options.min_degree \
                and (options.max_degree is None or max(degrees) <= options.max_degree) \
                and (options.min_edges is None or graph.size >= options.min_edges) \
                and (options.max_edges is None or graph.size <= options.max_edges) \
                and (options.max_face_size is None or max(map(len, graph.faces())) <= options.max_face_size):
            yield graph


def _generate_maps(
    n: int, family: str, degrees: int | Collection[int] | Mapping[int, int] | None, parallel_edges: bool,
    nontrivial_group: bool, residue: int | None, modulus: int | None, **arguments,
) -> Iterator[tuple[DartMap, Face | None]]:
    """Check the arguments and return the selected maps with their outer faces (None except for the disk families)."""
    _check_split(residue, modulus)
    allowed, sequence = (None, None) if degrees is None else parse_degrees(degrees, n)
    if parallel_edges:
        if family not in ("polytope", "bipartite_polytope"):
            raise ValueError("parallel_edges requires the family 'polytope' or 'bipartite_polytope'")
        if allowed is None:
            raise ValueError("parallel_edges requires degrees, since the number of graphs is infinite without them")
        for name in ("connectivity", "min_degree"):
            if arguments.get(name) is None:
                arguments[name] = 1
    options = PlantriOptions(vertices=n, family=family, **arguments)

    if family in _DISK_FAMILIES:
        maps = options.disk_maps()
    elif parallel_edges:
        maps = ((graph, None) for graph in _maps_with_parallel_edges(options, allowed, sequence))
    else:
        maps = ((graph, None) for graph in options.maps())
    if allowed is not None and not parallel_edges:
        maps = ((graph, outer) for graph, outer in maps if has_degrees(graph, allowed, sequence))
    return _select_maps(maps, options, nontrivial_group, residue, modulus)


def _select_maps(
    maps: Iterator[tuple[DartMap, Face | None]], options: PlantriOptions, nontrivial_group: bool,
    residue: int | None, modulus: int | None,
) -> Iterator[tuple[DartMap, Face | None]]:
    """Yield the maps selected by the symmetry and by the split of the output."""
    for index, (graph, outer) in enumerate(maps):
        if modulus is not None and index % modulus != residue:
            continue
        if nontrivial_group and not _has_nontrivial_group(graph, options.orientation_preserving, outer):
            continue
        yield graph, outer


def _to_diagram(graph: DartMap, outer: Face | None, dual: bool) -> PlanarDiagram:
    if outer is not None:
        return disk_to_diagram(graph, outer, dual=dual)
    diagram = graph.to_diagram()
    if dual:
        diagram = dual_planar_diagram(diagram)
        diagram.relabel_nodes(dict(zip(list(diagram.nodes), generate_node_names(len(diagram)))))
    return diagram


def generate_planar_graphs(
    n: int,
    family: str = "triangulation",
    *,
    dual: bool = False,
    connectivity: int | None = None,
    exact_connectivity: bool = False,
    min_degree: int | None = None,
    max_degree: int | None = None,
    degrees: int | Collection[int] | Mapping[int, int] | None = None,
    parallel_edges: bool = False,
    min_edges: int | None = None,
    max_edges: int | None = None,
    max_face_size: int | None = None,
    outer_size_min: int | None = None,
    outer_size_max: int | None = None,
    boundary_min_degree: int | None = None,
    no_chords: bool = False,
    no_straight_circuits: bool = False,
    allow_special: bool = False,
    orientation_preserving: bool = False,
    nontrivial_group: bool = False,
    residue: int | None = None,
    modulus: int | None = None,
) -> Iterator[PlanarDiagram]:
    """Generate all connected plane graphs with ``n`` vertices in a family, one by one.

    Each graph appears once up to a homeomorphism of the sphere, so only one of a graph and its mirror image appears,
    except if ``orientation_preserving`` is True. This is a Python version of the program plantri by G. Brinkmann and
    B. McKay, and its switches are given in parentheses.

    The families are:

    - ``"triangulation"``: all faces are triangles. The duals are cubic graphs.
    - ``"apollonian"`` (-A): triangulations obtained from K₄ by repeatedly inserting a vertex of degree 3 in a face.
    - ``"eulerian_triangulation"`` (-b): triangulations with all degrees even. The duals are bipartite cubic graphs.
    - ``"quadrangulation"`` (-q): simple graphs where all faces have 4 sides.
    - ``"general_quadrangulation"`` (-Q): the same, but parallel edges are allowed. The duals are 4-valent graphs.
    - ``"polytope"`` (-p): simple graphs with faces of any size.
    - ``"bipartite_polytope"`` (-bp): bipartite simple graphs.
    - ``"disk_triangulation"`` (-P), ``"disk_quadrangulation"`` (-qP), ``"general_disk_quadrangulation"`` (-QP): the
      same as above, but one face, the outer face, can have any size. It is stored in ``attr["outer_face"]`` as a tuple
      of endpoints (vertex, position), or in ``attr["outer_vertex"]`` if ``dual`` is True. The attribute is not changed
      if the vertices are renamed later, e.g. by ``canonical``.

    All arguments except ``dual`` describe the graph itself, also if ``dual`` is True. For example, ``n`` is the number
    of faces of the dual. All connected graphs with vertices of degree 3 or 4, where mirror images are different, are given
    by ``dual=True``, ``orientation_preserving=True`` and

    - n = k + 2, ``"triangulation"``, ``connectivity=1``, ``min_degree=1``, ``allow_special=True`` for 2k vertices of
      degree 3,
    - n = k + 2, ``"general_quadrangulation"`` for k vertices of degree 4.

    Args:
        n: Number of vertices.
        family: Family of graphs, see above.
        dual: If True, return the dual graphs (-d).
        connectivity: Minimal vertex connectivity (-c). The default is 3, except for the disk quadrangulations (2) and
            the general quadrangulations (1). Triangulations have parallel edges if it is 2, and also loops if it is 1.
            For quadrangulations, 4 means 3-connected graphs where each 4-cycle is a face.
        exact_connectivity: If True, the connectivity is exactly ``connectivity`` (-x). Only for some triangulations and
            polytopes.
        min_degree: Minimal degree (-m). The default is 3, except for the disk quadrangulations (2), the general
            quadrangulations (1), and the polytopes with ``connectivity`` 1 or 2 (the same number).
        max_degree: Maximal degree.
        degrees: Allowed degree or degrees, e.g. ``[3, 4]``, or a dictionary with the number of vertices of each degree,
            e.g. ``{1: 2, 4: 5}``.
        parallel_edges: If True, parallel edges are added to the simple graphs in all possible ways, so that the graphs
            have the given ``degrees``. This is not a part of plantri. Only for polytopes, and ``degrees`` must be given.
            The defaults of ``connectivity`` and ``min_degree`` are then 1, which gives all connected plane graphs
            with these degrees and without loops. The other arguments describe the final graphs. All simple graphs with
            ``n`` vertices are generated first, so this is slow for n > 8.
        min_edges: Minimal number of edges (-e). Only for polytopes.
        max_edges: Maximal number of edges (-e). Only for polytopes.
        max_face_size: Maximal size of a face (-f). Only for polytopes.
        outer_size_min: Minimal size of the outer face. Only for disks.
        outer_size_max: Maximal size of the outer face. Only for disks.
        boundary_min_degree: Minimal degree of the vertices of the outer face (-w for 3). Only for disks.
        no_chords: If True, no edge inside the disk connects two vertices of the outer face (-K). Only for disk
            quadrangulations.
        no_straight_circuits: If True, the dual has no closed curve that goes straight through all its vertices and
            avoids the outer face (-C). Only for disk quadrangulations.
        allow_special: If True, include the triangulations where the dual has two parallel edges that do not bound a
            face (-t). Only for triangulations with ``connectivity`` 1.
        orientation_preserving: If True, a graph and its mirror image both appear if they are different (-o).
        nontrivial_group: If True, only graphs with a nontrivial symmetry (-V).
        residue: Together with ``modulus``, return only the graphs with index ``residue`` modulo ``modulus``, e.g. to
            process the graphs in several parts. All graphs are still generated, so this does not save time.
        modulus: See ``residue``.

    Yields:
        PlanarDiagram: Graphs with vertices a, b, c, ...

    Raises:
        ValueError: If the family does not exist, if the arguments are not supported by the family, or if they are not
            possible for ``n`` vertices. Most errors are raised when the first graph is requested.

    Example:
        >>> [count_planar_graphs(n) for n in range(4, 9)]
        [1, 1, 2, 5, 14]
        >>> cube = next(generate_planar_graphs(6, dual=True, min_degree=4))
        >>> len(cube.vertices), len(cube.arcs), len(cube.faces)
        (8, 12, 6)
        >>> len(list(generate_planar_graphs(6, "polytope", max_edges=10)))
        3

        Graphs of bonded knots (degrees 3 and 4) and of knotoids (two vertices of degree 1, the others of degree 4), with
        parallel edges:

        >>> len(list(generate_planar_graphs(4, "polytope", degrees=[3, 4], parallel_edges=True)))
        10
        >>> len(list(generate_planar_graphs(5, "polytope", degrees={1: 2, 4: 3}, parallel_edges=True)))
        6
    """
    maps = _generate_maps(
        n, family, degrees, parallel_edges, nontrivial_group, residue, modulus,
        connectivity=connectivity, exact_connectivity=exact_connectivity, min_degree=min_degree, max_degree=max_degree,
        min_edges=min_edges, max_edges=max_edges, max_face_size=max_face_size, outer_size_min=outer_size_min,
        outer_size_max=outer_size_max, boundary_min_degree=boundary_min_degree, no_chords=no_chords,
        no_straight_circuits=no_straight_circuits, allow_special=allow_special,
        orientation_preserving=orientation_preserving,
    )
    return (_to_diagram(graph, outer, dual) for graph, outer in maps)


def count_planar_graphs(
    n: int,
    family: str = "triangulation",
    *,
    dual: bool = False,
    degrees: int | Collection[int] | Mapping[int, int] | None = None,
    parallel_edges: bool = False,
    nontrivial_group: bool = False,
    residue: int | None = None,
    modulus: int | None = None,
    **options,
) -> int:
    """Return the number of graphs given by :func:`generate_planar_graphs` with the same arguments.

    It is faster than generating the graphs, since the diagrams are not constructed. The number does not depend on
    ``dual``.

    Example:
        >>> count_planar_graphs(8, "polytope")
        257
    """
    maps = _generate_maps(n, family, degrees, parallel_edges, nontrivial_group, residue, modulus, **options)
    return sum(1 for _ in maps)
