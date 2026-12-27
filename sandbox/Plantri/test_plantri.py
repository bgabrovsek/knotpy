"""Known Plantri counts and native diagram invariants."""

import pytest

from sandbox.Plantri import generate_triangulations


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


def test_connectivity_and_degree_bounds():
    assert len(list(generate_triangulations(10, connectivity=4))) == 10
    assert len(list(generate_triangulations(6, max_degree=3))) == 0


def test_invalid_parameters():
    with pytest.raises(ValueError):
        list(generate_triangulations(5, dual=True))
    with pytest.raises(ValueError):
        list(generate_triangulations(8, connectivity=2))
