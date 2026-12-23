"""Regression tests for bugs fixed in knotpy.classes."""

import knotpy as kp
from knotpy.algorithms.sanity import sanity_check
from knotpy.classes.endpoint import Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node import Crossing, Vertex, VirtualCrossing
from knotpy.classes.planardiagram import PlanarDiagram, OrientedPlanarDiagram


def test_set_endpoint_pads_with_none():
    d = PlanarDiagram()
    d.add_vertices_from(["a", "b"])
    d.set_endpoint(("a", 2), ("b", 0))
    assert d.nodes["a"][0] is None
    assert d.nodes["a"][1] is None
    assert d.nodes["a"][2].node == "b"


def test_convert_node_keeps_endpoints_and_attributes():
    d = PlanarDiagram()
    d.add_vertex("v", degree=4, color="red")
    d.add_vertex("w", degree=4)
    d.set_arcs_from([(("v", i), ("w", 3 - i)) for i in range(4)])
    d.convert_node("v", Crossing)
    assert isinstance(d.nodes["v"], Crossing)
    assert d.nodes["v"].attr == {"color": "red"}
    assert [(ep.node, ep.position) for ep in d.nodes["v"]] == [("w", 3), ("w", 2), ("w", 1), ("w", 0)]
    assert "v" in d.crossings and "v" not in d.vertices


def test_endpoint_from_pair_descriptions():
    k = kp.orientations(kp.knot("3_1"))[0]
    expected = {
        "ui": ((0, 2), IngoingEndpoint),
        "uo": ((0, 2), OutgoingEndpoint),
        "oi": ((1, 3), IngoingEndpoint),
        "oo": ((1, 3), OutgoingEndpoint),
    }
    for c in k.crossings:
        for desc, (positions, ep_type) in expected.items():
            ep = k.endpoint_from_pair((c, desc))
            assert ep.node == c
            assert ep.position in positions, (c, desc, ep)
            assert type(ep) is ep_type, (c, desc, ep)


def _oriented_two_vertices():
    d = OrientedPlanarDiagram()
    d.add_vertices_from(["a", "b"])
    for i in range(2):
        d.set_endpoint(("a", i), ("b", i), create_using=IngoingEndpoint)
        d.set_endpoint(("b", i), ("a", i), create_using=OutgoingEndpoint)
    return d


def test_remove_arc_keeps_orientation():
    d = _oriented_two_vertices()
    d.remove_arc((("a", 0), ("b", 0)))
    assert d.number_of_arcs == 1
    assert type(d.twin(("a", 0))) is IngoingEndpoint
    assert type(d.twin(("b", 0))) is OutgoingEndpoint
    assert (d.twin(("a", 0)).node, d.twin(("a", 0)).position) == ("b", 0)
    assert (d.twin(("b", 0)).node, d.twin(("b", 0)).position) == ("a", 0)


def test_remove_loop_arc():
    d = PlanarDiagram()
    d.add_vertices_from(["a", "b"])
    d.set_arcs_from([(("a", 0), ("a", 2)), (("a", 1), ("b", 0)), (("a", 3), ("b", 1))])
    d.remove_arc((("a", 0), ("a", 2)))
    assert d.degree("a") == 2
    assert (d.twin(("a", 0)).node, d.twin(("a", 0)).position) == ("b", 0)
    assert (d.twin(("a", 1)).node, d.twin(("a", 1)).position) == ("b", 1)
    assert (d.twin(("b", 0)).node, d.twin(("b", 0)).position) == ("a", 0)
    assert (d.twin(("b", 1)).node, d.twin(("b", 1)).position) == ("a", 1)
    assert sanity_check(d)


def test_str_says_oriented():
    assert str(PlanarDiagram()).startswith("Diagram")
    assert str(OrientedPlanarDiagram()).startswith("Oriented diagram")
    k = kp.orientations(kp.knot("3_1"))[0]
    assert str(k).startswith("Oriented diagram")


def test_faces_nested_iteration():
    k = kp.knot("3_1")
    n = len(k.faces)
    assert len(list(k.faces)) == n
    pairs = [(f, g) for f in k.faces for g in k.faces]
    assert len(pairs) == n * n
    assert sorted(len(f) for f in k.faces) == sorted(len(f) for f in list(k.faces))


def test_virtual_crossing_str_differs_from_vertex():
    assert str(VirtualCrossing()).startswith("VX(")
    assert str(Vertex()).startswith("V(")
