"""Known Plantri counts and native diagram invariants."""

from collections import Counter
from io import BytesIO, StringIO
from math import comb, factorial, prod

import pytest

from knotpy.algorithms.duality import dual_planar_diagram

from knotpy.tables.graph_generation import (
    OutputStatistics, automorphism_group, count_planar_graphs, format_statistics,
    generate_planar_graphs, write_planar_graphs,
)
from knotpy.tables.graph_generation.dart_map import DartMap
from knotpy.tables.graph_generation.generate import PlantriOptions
from knotpy.tables.graph_generation.double_code import from_double_code_line
from knotpy.tables.graph_generation.formats import (
    EDGE_HEADER, PLANAR_HEADER, from_ascii_code, from_edge_code, from_planar_code, iter_edge_code, iter_planar_code,
    to_ascii_code, to_double_code, to_edge_code, to_graph6, to_planar_code, to_sparse6,
)
from knotpy.tables.graph_generation.multitriangulations import _multiplicities, generate_two_connected_maps
from knotpy.tables.graph_generation.disktriangulations import _marked_code, disk_to_diagram
from knotpy.tables.graph_generation.quadrangulations import _has_nonfacial_four_cycle
from knotpy.tables.graph_generation.symmetry import _marked_map
from knotpy.tables.graph_generation.triangulations import _K4, _canonical, generate_triangulation_maps


@pytest.mark.parametrize("vertices,count", [(4, 1), (5, 1), (6, 2), (7, 5), (8, 14), (9, 50), (10, 233)])
def test_plantri_triangulation_counts(vertices, count):
    graphs = list(generate_planar_graphs(vertices))
    assert len(graphs) == count
    assert all(len(graph) == vertices and len(graph.arcs) == 3 * vertices - 6 for graph in graphs)
    assert all(len(graph.faces) == 2 * vertices - 4 and all(len(face) == 3 for face in graph.faces)
               for graph in graphs)


@pytest.mark.parametrize("vertices,count", [(6, 1), (7, 1), (8, 2), (9, 5), (10, 12)])
def test_minimum_degree_four_counts(vertices, count):
    graphs = list(generate_planar_graphs(vertices, min_degree=4))
    assert len(graphs) == count
    assert all(min(graph.degree(v) for v in graph.vertices) >= 4 for graph in graphs)


def test_cubic_duals():
    graphs = list(generate_planar_graphs(8, dual=True))
    assert len(graphs) == 14
    assert all(len(graph) == 12 and len(graph.arcs) == 18 for graph in graphs)
    assert all(all(graph.degree(v) == 3 for v in graph.vertices) for graph in graphs)


@pytest.mark.parametrize("vertices,count", [(7, 6), (8, 17), (9, 73), (10, 389)])
def test_orientation_preserving_counts(vertices, count):
    assert sum(1 for _ in generate_planar_graphs(vertices, orientation_preserving=True)) == count


@pytest.mark.parametrize(
    "graph,face_lengths",
    [
        (DartMap(((0, 1),), (0, 0)), (1, 1)),  # one loop
        (DartMap(((0, 2), (1, 3)), (0, 1, 0, 1)), (2, 2)),  # two parallel edges
        (_K4, (3, 3, 3, 3)),
    ],
)
def test_dart_map_knotpy_roundtrip(graph, face_lengths):
    graph.validate()
    assert tuple(sorted(map(len, graph.faces()))) == face_lengths
    rebuilt = DartMap.from_diagram(graph.to_diagram())
    rebuilt.validate()
    assert rebuilt == graph


def test_generated_maps_are_spherical():
    for graph in generate_triangulation_maps(9):
        graph.validate()


def test_general_api_uses_primal_order_and_counts_without_conversion():
    assert count_planar_graphs(8) == 14
    assert count_planar_graphs(8, orientation_preserving=True) == 17
    duals = list(generate_planar_graphs(8, dual=True))
    assert len(duals) == 14
    assert all(len(graph) == 12 for graph in duals)


def test_family_defaults_match_plantri():
    assert (PlantriOptions(6, family="polytope", connectivity=1).min_degree,
            PlantriOptions(6, family="polytope", connectivity=2).min_degree) == (1, 2)
    assert (PlantriOptions(6, family="general_quadrangulation").connectivity,
            PlantriOptions(6, family="general_quadrangulation").min_degree) == (1, 1)
    assert (PlantriOptions(6, family="disk_quadrangulation").connectivity,
            PlantriOptions(6, family="disk_quadrangulation").min_degree) == (2, 2)


def test_three_vertex_empty_triangulation_modes():
    assert count_planar_graphs(3) == 0
    assert count_planar_graphs(3, connectivity=2) == 0
    assert count_planar_graphs(3, connectivity=1) == 0
    assert count_planar_graphs(3, family="apollonian") == 0


def test_small_order_feasibility_matches_plantri_modes():
    for vertices, options in (
        (3, {"family": "polytope"}),
        (7, {"family": "bipartite_polytope"}),
        (4, {"family": "quadrangulation"}),
        (3, {"family": "general_quadrangulation", "min_degree": 2}),
        (3, {"family": "disk_quadrangulation"}),
        (5, {"family": "eulerian_triangulation"}),
    ):
        with pytest.raises(ValueError):
            count_planar_graphs(vertices, **options)
    assert count_planar_graphs(2, family="polytope", connectivity=1, min_degree=1) == 1
    assert count_planar_graphs(3, family="polytope", connectivity=2, min_degree=2) == 1
    assert count_planar_graphs(4, family="quadrangulation", connectivity=2, min_degree=2) == 1


@pytest.mark.parametrize("vertices,count,oriented", [(7, 3, 4), (8, 7, 10), (9, 24, 40), (10, 93, 171)])
def test_apollonian_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, family="apollonian") == count
    assert count_planar_graphs(vertices, family="apollonian", orientation_preserving=True) == oriented


@pytest.mark.parametrize("vertices,count", [(6, 1), (7, 0), (8, 1), (9, 1), (10, 2)])
def test_eulerian_counts(vertices, count):
    assert count_planar_graphs(vertices, family="eulerian_triangulation") == count


def test_eulerian_cubic_dual_is_bipartite():
    dual = next(generate_planar_graphs(6, family="eulerian_triangulation", dual=True))
    colors = {"a": 0}
    pending = ["a"]
    for vertex in pending:
        for endpoint in dual.nodes[vertex]:
            neighbor = endpoint.node
            if neighbor not in colors:
                colors[neighbor] = 1 - colors[vertex]
                pending.append(neighbor)
            assert colors[neighbor] != colors[vertex]


@pytest.mark.parametrize("vertices,count,oriented", [(6, 3, 3), (7, 8, 9), (8, 32, 37), (9, 131, 183), (10, 723, 1156)])
def test_two_connected_triangulation_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, connectivity=2) == count
    assert count_planar_graphs(vertices, connectivity=2, orientation_preserving=True) == oriented


def test_two_connected_maps_and_cubic_duals():
    maps = list(generate_two_connected_maps(8))
    assert len(maps) == 32
    for graph in maps:
        graph.validate()
        assert all(len(face) == 3 for face in graph.faces())
    assert count_planar_graphs(8, connectivity=2, exact_connectivity=True) == 18
    duals = list(generate_planar_graphs(8, connectivity=2, dual=True))
    assert len(duals) == 32
    assert all(len(graph) == 12 and all(graph.degree(vertex) == 3 for vertex in graph.vertices) for graph in duals)
    for diagram in duals:
        assert all(u != v and multiplicity == 1 for (u, v), multiplicity in
                   _multiplicities(DartMap.from_diagram(diagram)).items())


@pytest.mark.parametrize("vertices,count,oriented", [(3, 1, 1), (4, 2, 2), (5, 4, 4),
                                                     (6, 14, 14), (7, 54, 66), (8, 291, 409)])
def test_two_connected_minimum_degree_two_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, connectivity=2, min_degree=2) == count
    assert count_planar_graphs(vertices, connectivity=2, min_degree=2, orientation_preserving=True) == oriented


def test_smallest_cubic_dual_can_have_parallel_edges():
    dual = next(generate_planar_graphs(3, connectivity=2, min_degree=2, dual=True))
    assert len(dual) == 2 and len(dual.arcs) == 3
    DartMap.from_diagram(dual).validate()


@pytest.mark.parametrize("minimum,without_special,with_special,oriented_with_special", [
    (1, 997, 1272, 1904), (2, 94, 100, 118), (3, 9, 9, 10),
])
def test_one_connected_triangulation_counts(minimum, without_special, with_special, oriented_with_special):
    options = dict(connectivity=1, min_degree=minimum)
    assert count_planar_graphs(7, **options) == without_special
    assert count_planar_graphs(7, **options, allow_special=True) == with_special
    assert count_planar_graphs(7, **options, allow_special=True,
                               orientation_preserving=True) == oriented_with_special


def test_one_connected_exact_connectivity_and_cubic_duals():
    assert count_planar_graphs(8, connectivity=1, min_degree=3, exact_connectivity=True) == 5
    assert count_planar_graphs(8, connectivity=1, min_degree=3,
                               exact_connectivity=True, allow_special=True) == 6
    duals = list(generate_planar_graphs(6, connectivity=1, min_degree=1,
                                        allow_special=True, dual=True))
    assert len(duals) == 156
    assert all(len(graph) == 8 and all(graph.degree(vertex) == 3 for vertex in graph.vertices) for graph in duals)


def test_plantri_double_code_parser():
    code = "8 AHB BLC CJD DIE EFA FIG GKH JLK 6 ABCDE AFGH EIF DJKGI KLBH LJC"
    graph = from_double_code_line(code)
    assert graph.order == 8 and graph.size == 12 and len(graph.faces()) == 6


def test_plantri_output_codecs_roundtrip():
    samples = list(generate_triangulation_maps(6))
    samples.extend(list(generate_two_connected_maps(5))[:2])
    for graph in samples:
        code = to_planar_code(graph)
        assert _canonical(from_planar_code(code)) == _canonical(graph)
        edge_code = to_edge_code(graph)
        assert _canonical(from_edge_code(edge_code)) == _canonical(graph)
        assert _canonical(from_double_code_line(to_double_code(graph))) == _canonical(graph)
        assert _canonical(from_ascii_code(to_ascii_code(graph))) == _canonical(graph)
        assert to_edge_code(graph.to_diagram()) == edge_code
    assert len(list(iter_planar_code(PLANAR_HEADER + b"".join(to_planar_code(g) for g in samples)))) == len(samples)
    assert len(list(iter_edge_code(EDGE_HEADER + b"".join(to_edge_code(g) for g in samples)))) == len(samples)


def test_plantri_output_codecs_for_loops_and_multiedges():
    graphs = list(generate_planar_graphs(6, connectivity=1, min_degree=1, allow_special=True))
    assert graphs
    for diagram in graphs:
        graph = DartMap.from_diagram(diagram)
        assert _canonical(from_edge_code(to_edge_code(graph))) == _canonical(graph)
    graph = DartMap(((0, 1, 2, 3),), (0, 0, 0, 0))
    graph.validate()
    with pytest.raises(ValueError, match="multiple loops"):
        from_planar_code(to_planar_code(graph))


def test_plantri_text_codes():
    assert to_ascii_code(_K4) == "4 bcd,adc,abd,acb"
    assert to_graph6(_K4) == "C~"
    assert to_sparse6(_K4) == ":CcKP"
    assert to_graph6(_K4, header=True) == ">>graph6<<C~"
    assert to_sparse6(_K4, header=True) == ">>sparse6<<:CcKP"
    with pytest.raises(ValueError, match="Face lists"):
        from_double_code_line("4 ABC ADE BEF CFD 4 ADC BEA CFB AAA")


def test_streaming_output_and_disk_marker():
    output = BytesIO()
    assert write_planar_graphs(output, 6, family="polytope", format="edge_code") == 7
    assert len(list(iter_edge_code(output.getvalue()))) == 7
    output = StringIO()
    assert write_planar_graphs(output, 6, family="polytope", format="graph6", header=True) == 7
    assert output.getvalue().startswith(">>graph6<<")
    assert len(output.getvalue().removeprefix(">>graph6<<").splitlines()) == 7
    output = StringIO()
    assert write_planar_graphs(output, 8, format="graph6", orientation_preserving=True,
                               nontrivial_group=True) == 9
    assert write_planar_graphs(None, 6, family="polytope", format="none") == 7
    assert write_planar_graphs(None, 6, family="polytope", format="none",
                               filter_fn=lambda graph: len(graph.arcs) == 12) == 2

    output = BytesIO()
    assert write_planar_graphs(output, 7, family="disk_triangulation", outer_size_min=4) == 11
    for graph in iter_planar_code(output.getvalue()):
        root = graph.rotations[0][0]
        outer = next(face for face in graph.faces() if root in face)
        assert len(outer) >= 4


def test_statistics_match_plantri_verbose_counts():
    triangulations = OutputStatistics()
    assert write_planar_graphs(None, 9, format="none", orientation_preserving=True,
                               statistics=triangulations) == 73
    assert triangulations.isomorphism_classes == 50

    disks = OutputStatistics()
    assert write_planar_graphs(None, 8, family="disk_triangulation", format="none",
                               orientation_preserving=True, statistics=disks) == 213
    assert disks.by_outer_size == {3: 133, 4: 60, 5: 16, 6: 3, 7: 1}
    assert disks.classes_by_outer_size == {3: 78, 4: 38, 5: 12, 6: 3, 7: 1}
    assert format_statistics(disks, family="disk_triangulation", orientation_preserving=True).endswith(
        "132 isomorphism classes")

    polytopes = OutputStatistics()
    assert write_planar_graphs(None, 7, family="polytope", format="none",
                               orientation_preserving=True, statistics=polytopes) == 45
    assert polytopes.by_edges == {11: 2, 12: 11, 13: 16, 14: 10, 15: 6}
    assert polytopes.classes_by_edges == {11: 2, 12: 8, 13: 11, 14: 8, 15: 5}
    assert "With 11 edges and  6 faces: 2 (2 classes)" in format_statistics(
        polytopes, family="polytope", orientation_preserving=True)

    dual_disks = OutputStatistics()
    assert write_planar_graphs(None, 8, family="disk_triangulation", format="none",
                               dual=True, orientation_preserving=True, statistics=dual_disks) == 213
    assert dual_disks.by_outer_size == disks.by_outer_size
    assert dual_disks.isomorphism_classes == disks.isomorphism_classes


def test_automorphism_groups_and_nontrivial_filter():
    group = automorphism_group(_K4)
    assert (group.orientation_preserving, group.orientation_reversing, group.order) == (12, 12, 24)
    assert group.mirror_symmetric
    assert count_planar_graphs(8, nontrivial_group=True) == 12
    assert count_planar_graphs(8, nontrivial_group=True, orientation_preserving=True) == 9
    assert count_planar_graphs(7, family="polytope", nontrivial_group=True) == 27
    assert count_planar_graphs(7, family="disk_quadrangulation", nontrivial_group=True) == 6
    assert count_planar_graphs(7, family="disk_quadrangulation", nontrivial_group=True,
                               orientation_preserving=True) == 4
    primal = next(generate_planar_graphs(7, family="disk_quadrangulation"))
    dual = next(generate_planar_graphs(7, family="disk_quadrangulation", dual=True))
    assert automorphism_group(primal) == automorphism_group(dual)


def test_knotpy_dual_preserves_oriented_map_and_disk_marking():
    for graph in PlantriOptions(8, orientation_preserving=True).maps():
        dual = DartMap.from_diagram(dual_planar_diagram(graph.to_diagram()))
        assert _canonical(dual, True) == _canonical(graph.dual(), True)
        assert _canonical(graph.dual().dual(), True) == _canonical(graph, True)
    for graph, outer in PlantriOptions(7, family="disk_triangulation",
                                       orientation_preserving=True).disk_maps():
        recovered, marked = _marked_map(disk_to_diagram(graph, outer, dual=True))
        assert _marked_code(recovered, marked, True) == _marked_code(graph, outer, True)


def test_output_splitting_partitions_graphs():
    whole = {_canonical(DartMap.from_diagram(diagram)) for diagram in generate_planar_graphs(8)}
    parts = [{_canonical(DartMap.from_diagram(diagram))
              for diagram in generate_planar_graphs(8, residue=residue, modulus=3)}
             for residue in range(3)]
    assert [len(part) for part in parts] == [5, 5, 4]
    assert set.union(*parts) == whole
    assert all(not parts[i] & parts[j] for i in range(3) for j in range(i + 1, 3))
    assert sum(count_planar_graphs(8, residue=residue, modulus=3) for residue in range(3)) == 14
    with pytest.raises(ValueError, match="together"):
        count_planar_graphs(8, residue=1)


def test_splitting_preserves_marked_and_oriented_output_sets():
    cases = (
        (6, {"family": "general_disk_quadrangulation", "dual": True,
             "orientation_preserving": True}),
        (7, {"family": "polytope", "orientation_preserving": True,
             "nontrivial_group": True}),
    )
    for vertices, options in cases:
        def code(diagram):
            graph, outer = _marked_map(diagram)
            oriented = options["orientation_preserving"]
            return _marked_code(graph, outer, oriented) if outer is not None else _canonical(graph, oriented)

        whole = [code(diagram) for diagram in generate_planar_graphs(vertices, **options)]
        parts = [{code(diagram) for diagram in generate_planar_graphs(
            vertices, **options, residue=residue, modulus=3)} for residue in range(3)]
        assert len(set(whole)) == len(whole)
        assert set.union(*parts) == set(whole)
        assert all(not parts[i] & parts[j] for i in range(3) for j in range(i + 1, 3))
        assert sum(count_planar_graphs(vertices, **options, residue=residue, modulus=3)
                   for residue in range(3)) == len(whole)


@pytest.mark.parametrize("vertices,count,oriented", [(4, 1, 1), (5, 2, 2), (6, 7, 8), (7, 27, 37), (8, 132, 213)])
def test_disk_triangulation_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, family="disk_triangulation") == count
    assert count_planar_graphs(vertices, family="disk_triangulation", orientation_preserving=True) == oriented


def test_disk_triangulation_conditions_and_marking():
    options = dict(family="disk_triangulation", connectivity=2, min_degree=2)
    assert count_planar_graphs(7, **options) == 63
    assert count_planar_graphs(7, **options, exact_connectivity=True) == 36
    assert count_planar_graphs(7, **options, boundary_min_degree=3) == 31
    assert count_planar_graphs(7, family="disk_triangulation", outer_size_min=4) == 11
    assert count_planar_graphs(7, family="disk_triangulation", outer_size_min=4, outer_size_max=4) == 8
    for diagram in generate_planar_graphs(7, **options):
        outer = set(diagram.attr["outer_face"])
        assert sum({tuple(endpoint) for endpoint in face} == outer for face in diagram.faces) == 1
    for diagram in generate_planar_graphs(7, **options, dual=True):
        assert diagram.attr["outer_vertex"] == "a"
        assert all(diagram.degree(vertex) == 3 for vertex in diagram.vertices if vertex != "a")


@pytest.mark.parametrize("vertices,count,oriented", [(4, 1, 1), (5, 2, 2),
                                                     (6, 7, 8), (7, 34, 45), (8, 257, 419)])
def test_polytope_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, family="polytope") == count
    assert count_planar_graphs(vertices, family="polytope", orientation_preserving=True) == oriented


def test_polytope_options_and_knotpy_conversion():
    assert count_planar_graphs(6, family="polytope", connectivity=2, min_degree=2) == 61
    assert count_planar_graphs(6, family="polytope", connectivity=2) == 61
    assert count_planar_graphs(6, family="polytope", connectivity=1) == 179
    assert count_planar_graphs(6, family="polytope", connectivity=2, min_degree=2,
                               exact_connectivity=True) == 54
    assert count_planar_graphs(6, family="polytope", min_edges=9, max_edges=10) == 3
    assert count_planar_graphs(6, family="polytope", max_face_size=4) == 6
    assert count_planar_graphs(8, family="polytope", connectivity=4, min_degree=4) == 4
    graphs = list(generate_planar_graphs(6, family="polytope", min_edges=9, max_edges=10))
    assert len(graphs) == 3
    for diagram in graphs:
        graph = DartMap.from_diagram(diagram)
        graph.validate()
        assert 9 <= graph.size <= 10
        assert all(len(set(graph.neighbors(v))) == graph.degree(v) for v in range(graph.order))
    duals = list(generate_planar_graphs(6, family="polytope", dual=True))
    assert len(duals) == 7
    assert all(len(dual.faces) == 6 for dual in duals)


def test_bipartite_polytopes():
    assert count_planar_graphs(8, family="bipartite_polytope") == 1
    assert count_planar_graphs(6, family="bipartite_polytope", connectivity=1, min_degree=1) == 19
    assert count_planar_graphs(6, family="bipartite_polytope", connectivity=1) == 19
    graph = next(generate_planar_graphs(8, family="bipartite_polytope"))
    colors = {"a": 0}
    pending = ["a"]
    for vertex in pending:
        for endpoint in graph.nodes[vertex]:
            neighbor = endpoint.node
            if neighbor not in colors:
                colors[neighbor] = 1 - colors[vertex]
                pending.append(neighbor)
            assert colors[neighbor] != colors[vertex]


@pytest.mark.parametrize("vertices,count", [(4, 1), (5, 1), (6, 2), (7, 3), (8, 9)])
def test_simple_quadrangulations_with_minimum_degree_two(vertices, count):
    assert count_planar_graphs(vertices, family="quadrangulation", connectivity=2, min_degree=2) == count


def test_simple_quadrangulation_filters_and_duals():
    assert count_planar_graphs(8, family="quadrangulation") == 1
    assert count_planar_graphs(8, family="quadrangulation", connectivity=4) == 1
    assert count_planar_graphs(7, family="quadrangulation", connectivity=2, min_degree=2,
                               orientation_preserving=True) == 3
    for diagram in generate_planar_graphs(7, family="quadrangulation", connectivity=2, min_degree=2):
        graph = DartMap.from_diagram(diagram)
        graph.validate()
        assert graph.size == 2 * graph.order - 4
        assert all(len(face) == 4 for face in graph.faces())
    graph = next(generate_planar_graphs(8, family="quadrangulation", connectivity=4))
    assert not _has_nonfacial_four_cycle(DartMap.from_diagram(graph))
    dual = next(generate_planar_graphs(8, family="quadrangulation", dual=True))
    assert all(dual.degree(vertex) == 4 for vertex in dual.vertices)


@pytest.mark.parametrize("vertices,count,oriented", [(3, 1, 1), (4, 3, 3), (5, 7, 7),
                                                     (6, 30, 33), (7, 124, 156), (8, 733, 1070)])
def test_general_quadrangulation_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, family="general_quadrangulation") == count
    assert count_planar_graphs(vertices, family="general_quadrangulation",
                               orientation_preserving=True) == oriented


def test_general_quadrangulation_filters_and_duals():
    assert count_planar_graphs(7, family="general_quadrangulation", min_degree=2) == 5
    assert count_planar_graphs(7, family="general_quadrangulation", connectivity=2) == 4
    assert count_planar_graphs(8, family="general_quadrangulation", connectivity=3) == 1
    for diagram in generate_planar_graphs(6, family="general_quadrangulation"):
        graph = DartMap.from_diagram(diagram)
        graph.validate()
        assert graph.size == 2 * graph.order - 4
        assert all(len(face) == 4 for face in graph.faces())
    duals = list(generate_planar_graphs(6, family="general_quadrangulation", dual=True))
    assert len(duals) == 30
    assert all(all(dual.degree(vertex) == 4 for vertex in dual.vertices) for dual in duals)


@pytest.mark.parametrize("vertices,count,oriented", [(4, 1, 1), (5, 1, 1), (6, 3, 3), (7, 8, 10)])
def test_simple_disk_quadrangulation_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, family="disk_quadrangulation") == count
    assert count_planar_graphs(vertices, family="disk_quadrangulation",
                               orientation_preserving=True) == oriented


@pytest.mark.parametrize("vertices,count,oriented", [(3, 1, 1), (4, 6, 7), (5, 22, 30),
                                                     (6, 145, 223), (7, 976, 1675)])
def test_general_disk_quadrangulation_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, family="general_disk_quadrangulation") == count
    assert count_planar_graphs(vertices, family="general_disk_quadrangulation",
                               orientation_preserving=True) == oriented


def test_disk_quadrangulation_filters_and_marking():
    family = "general_disk_quadrangulation"
    assert count_planar_graphs(6, family=family, min_degree=2) == 14
    assert count_planar_graphs(6, family=family, connectivity=2) == 10
    assert count_planar_graphs(6, family=family, no_chords=True) == 73
    assert count_planar_graphs(6, family=family, no_straight_circuits=True) == 98
    assert count_planar_graphs(6, family=family, boundary_min_degree=3) == 90
    assert count_planar_graphs(4, family=family, outer_size_min=4, outer_size_max=4) == 1
    for diagram in generate_planar_graphs(6, family=family):
        outer = set(diagram.attr["outer_face"])
        assert sum({tuple(endpoint) for endpoint in face} == outer for face in diagram.faces) == 1
        assert all(len(face) == 4 for face in diagram.faces if {tuple(endpoint) for endpoint in face} != outer)
    for diagram in generate_planar_graphs(6, family=family, dual=True):
        assert diagram.attr["outer_vertex"] == "a"
        assert all(diagram.degree(vertex) == 4 for vertex in diagram.vertices if vertex != "a")


def test_unknown_family_is_explicit():
    with pytest.raises(ValueError, match="unknown graph family"):
        generate_planar_graphs(8, family="unknown")


def test_connectivity_and_degree_bounds():
    assert len(list(generate_planar_graphs(10, connectivity=4))) == 10
    assert len(list(generate_planar_graphs(6, max_degree=3))) == 0
    assert count_planar_graphs(10, min_degree=4, connectivity=3, exact_connectivity=True) == 2
    assert count_planar_graphs(9, family="eulerian_triangulation", exact_connectivity=True) == 1


def test_invalid_parameters():
    with pytest.raises(ValueError):
        list(generate_planar_graphs(8, connectivity=0))
    with pytest.raises(ValueError):
        count_planar_graphs(10, connectivity=4, exact_connectivity=True)
    with pytest.raises(ValueError):
        count_planar_graphs(7, connectivity=2, allow_special=True)


@pytest.mark.parametrize("vertices", [2, 4, 6])
def test_all_cubic_graphs(vertices):
    """The number of rooted cubic plane graphs with 2k vertices is 2^(2k+1) (3k)!! / ((k+2)! k!!)."""
    k = vertices // 2
    graphs = generate_planar_graphs(k + 2, connectivity=1, min_degree=1, allow_special=True, dual=True,
                                    orientation_preserving=True)
    rooted = sum(2 * len(g.arcs) // automorphism_group(g).orientation_preserving for g in graphs)
    assert rooted * factorial(k + 2) * prod(range(k, 0, -2)) == 2 ** (2 * k + 1) * prod(range(3 * k, 0, -2))


@pytest.mark.parametrize("vertices", [1, 2, 3, 4, 5])
def test_all_four_valent_graphs(vertices):
    """The number of rooted 4-valent plane graphs with n vertices is 2 * 3^n * C(2n, n) / ((n + 1)(n + 2))."""
    n = vertices
    graphs = generate_planar_graphs(n + 2, "general_quadrangulation", dual=True, orientation_preserving=True)
    rooted = sum(4 * n // automorphism_group(g).orientation_preserving for g in graphs)
    assert rooted == 2 * 3 ** n * comb(2 * n, n) // ((n + 1) * (n + 2))


@pytest.mark.parametrize("vertices,degrees,count", [
    (4, [3, 4], 10), (5, [3, 4], 27), (6, [3, 4], 161),  # up to reflection
    (4, {1: 2, 4: 2}, 2), (5, {1: 2, 4: 3}, 6), (6, {1: 2, 4: 4}, 28),
])
def test_parallel_edges(vertices, degrees, count):
    graphs = list(generate_planar_graphs(vertices, "polytope", degrees=degrees, parallel_edges=True))
    assert len(graphs) == count == len({_canonical(DartMap.from_diagram(g)) for g in graphs})
    for g in graphs:
        DartMap.from_diagram(g).validate()
        found = Counter(g.degree(v) for v in g.vertices)
        assert found == degrees if isinstance(degrees, dict) else set(found) <= set(degrees)
        assert all(ep1.node != ep2.node for ep1, ep2 in g.arcs)
    assert count_planar_graphs(vertices, "polytope", degrees=degrees, parallel_edges=True) == count


@pytest.mark.parametrize("degree,vertices,number_of_vertices,family,options", [
    (3, 6, 5, "triangulation", {"connectivity": 1, "min_degree": 1, "allow_special": True}),
    (4, 5, 7, "general_quadrangulation", {}),
])
def test_parallel_edges_agree_with_duals(degree, vertices, number_of_vertices, family, options):
    """Compare the regular graphs without loops with the duals, which are generated in a different way."""
    graphs = generate_planar_graphs(vertices, "polytope", degrees=degree, parallel_edges=True,
                                    orientation_preserving=True)
    duals = generate_planar_graphs(number_of_vertices, family, dual=True, orientation_preserving=True, **options)
    duals = [g for g in duals if all(ep1.node != ep2.node for ep1, ep2 in g.arcs)]
    assert {_canonical(DartMap.from_diagram(g), True) for g in graphs} \
        == {_canonical(DartMap.from_diagram(g), True) for g in duals}


def test_parallel_edges_with_something_between():
    """The graph of the knotoid 2_1 has an end between two parallel edges."""
    graphs = generate_planar_graphs(4, "polytope", degrees={1: 2, 4: 2}, parallel_edges=True)
    assert sorted(tuple(sorted(map(len, g.faces))) for g in graphs) == [(2, 2, 6), (2, 4, 4)]


def test_degrees_and_invalid_parallel_edges():
    assert count_planar_graphs(6, degrees=4) == 1  # the octahedron
    assert count_planar_graphs(6, degrees={3: 2, 4: 2, 5: 2}) == 1
    options = {"degrees": [3, 4], "parallel_edges": True}
    assert count_planar_graphs(6, "polytope", **options, max_edges=9) \
        + count_planar_graphs(6, "polytope", **options, min_edges=10) == 161
    for arguments in ({"degrees": 4}, {"family": "polytope"}, {"family": "polytope", "degrees": {4: 5}},
                      {"family": "polytope", "degrees": [0, 4]}):
        with pytest.raises(ValueError):
            generate_planar_graphs(6, parallel_edges=True, **arguments)
