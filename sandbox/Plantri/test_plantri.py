"""Known Plantri counts and native diagram invariants."""

import pytest

from sandbox.Plantri import count_planar_graphs, generate_planar_graphs, generate_triangulations
from sandbox.Plantri.map import DartMap
from sandbox.Plantri.multitriangulations import _multiplicities, generate_two_connected_maps
from sandbox.Plantri.triangulations import _K4, generate_triangulation_maps


@pytest.mark.parametrize("vertices,count", [(4, 1), (5, 1), (6, 2), (7, 5), (8, 14), (9, 50), (10, 233)])
def test_plantri_triangulation_counts(vertices, count):
    graphs = list(generate_triangulations(vertices))
    assert len(graphs) == count
    assert all(len(graph) == vertices and len(graph.arcs) == 3 * vertices - 6 for graph in graphs)
    assert all(len(graph.faces) == 2 * vertices - 4 and all(len(face) == 3 for face in graph.faces)
               for graph in graphs)


@pytest.mark.parametrize("vertices,count", [(6, 1), (7, 1), (8, 2), (9, 5), (10, 12)])
def test_minimum_degree_four_counts(vertices, count):
    graphs = list(generate_triangulations(vertices, min_degree=4))
    assert len(graphs) == count
    assert all(min(graph.degree(v) for v in graph.vertices) >= 4 for graph in graphs)


def test_cubic_duals():
    graphs = list(generate_triangulations(12, dual=True))
    assert len(graphs) == 14
    assert all(len(graph) == 12 and len(graph.arcs) == 18 for graph in graphs)
    assert all(all(graph.degree(v) == 3 for v in graph.vertices) for graph in graphs)


@pytest.mark.parametrize("vertices,count", [(7, 6), (8, 17), (9, 73), (10, 389)])
def test_orientation_preserving_counts(vertices, count):
    assert sum(1 for _ in generate_triangulations(vertices, orientation_preserving=True)) == count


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


@pytest.mark.parametrize("vertices,count,oriented", [(7, 3, 4), (8, 7, 10), (9, 24, 40), (10, 93, 171)])
def test_apollonian_counts(vertices, count, oriented):
    assert count_planar_graphs(vertices, family="apollonian") == count
    assert count_planar_graphs(vertices, family="apollonian", orientation_preserving=True) == oriented


@pytest.mark.parametrize("vertices,count", [(6, 1), (7, 0), (8, 1), (9, 1), (10, 2)])
def test_eulerian_counts(vertices, count):
    assert count_planar_graphs(vertices, family="eulerian_triangulation") == count


def test_eulerian_cubic_dual_is_bipartite():
    dual = next(generate_planar_graphs(6, family="eulerian_triangulation", dual=True))
    colors = {0: 0}
    pending = [0]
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


def test_unimplemented_family_is_explicit():
    with pytest.raises(NotImplementedError):
        list(generate_planar_graphs(8, family="quadrangulation"))


def test_connectivity_and_degree_bounds():
    assert len(list(generate_triangulations(10, connectivity=4))) == 10
    assert len(list(generate_triangulations(6, max_degree=3))) == 0
    assert count_planar_graphs(10, min_degree=4, connectivity=3, exact_connectivity=True) == 2
    assert count_planar_graphs(9, family="eulerian_triangulation", exact_connectivity=True) == 1


def test_invalid_parameters():
    with pytest.raises(ValueError):
        list(generate_triangulations(5, dual=True))
    with pytest.raises(ValueError):
        list(generate_triangulations(8, connectivity=1))
    with pytest.raises(ValueError):
        count_planar_graphs(10, connectivity=4, exact_connectivity=True)
