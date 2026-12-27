"""Tests for bugs that were fixed when the module ``algorithms`` was cleaned up."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import knotpy as kp
from knotpy.classes.planardiagram import OrientedPlanarDiagram


def _color(k, color="red"):
    k = k.copy()
    for ep in k.endpoints:
        ep.attr["color"] = color
    return k


def _colors(k):
    return [ep.attr.get("color") for ep in k.endpoints]


def _virtual_trefoil():
    """Trefoil where one crossing is virtual."""
    k = kp.knot("3_1")
    k.convert_node("a", kp.VirtualCrossing)
    return k


def _remove_underpass(k, crossing):
    """Remove the under-arc at a crossing, the ends of the removed arc become leaves."""
    k = k.copy()
    ep0, ep1, ep2, ep3 = k.nodes[crossing]
    k.add_vertices_from(["x", "y"], degree=1)
    k.set_arc((ep0, type(ep2)("x", 0)))
    k.set_arc((ep2, type(ep0)("y", 0)))
    k.set_arc((ep1, ep3))
    k.remove_node(crossing, remove_incident_endpoints=False)
    return k


# attributes


def test_clear_attributes():
    k = _color(kp.knot("3_1"))
    k.framing = 2
    k.nodes["a"].attr["color"] = "blue"
    kp.clear_attributes(k, exceptions=["name"])
    assert k.attr == {"name": "3_1"}
    assert set(_colors(k)) == {None}
    assert k.nodes["a"].attr == {}
    kp.clear_attributes([k])
    assert k.attr == {}


# canonical


def test_canonical_keeps_node_attributes_and_framing():
    k = kp.knot("3_1")
    k.nodes["a"].attr["color"] = "blue"
    assert sorted(node.attr.get("color", "") for node in kp.canonical(k).nodes.values()) == ["", "", "blue"]

    k.framing = 3
    union = kp.disjoint_union(kp.knot("4_1"), k)
    union.attr["comment"] = "abc"
    assert kp.canonical(union).framing == 3
    assert kp.canonical(union).attr["comment"] == "abc"


def test_canonical_of_isolated_vertex():
    k = kp.PlanarDiagram()
    k.add_vertex("x")
    assert list(kp.canonical(k).nodes) == ["a"]


# disjoint union, connected sum, joins


def test_disjoint_union_framing_name_and_relabeling():
    a, b = kp.knot("3_1"), kp.knot("4_1")
    a.framing, b.framing = 2, 5
    union = kp.disjoint_union(a, b)
    assert union.framing == 7
    assert not union.name
    _, relabel = kp.disjoint_union(a, return_relabel_dicts=True)
    assert relabel == [{"a": "a", "b": "b", "c": "c"}]


def test_disjoint_union_decomposition_with_mixed_names():
    k = kp.PlanarDiagram()
    for node in (1, "a"):
        k.add_vertex(node, degree=2)
        k.set_arc(((node, 0), (node, 1)))
    assert len(kp.disjoint_union_decomposition(k)) == 2


def test_connected_sum_decomposition_keeps_framing():
    k = kp.connected_sum(kp.connected_sum(kp.knot("3_1"), kp.knot("4_1")), kp.knot("5_1"))
    k.framing = 4
    summands = kp.connected_sum_decomposition(k)
    assert len(summands) == 3
    assert sum(summand.framing for summand in summands) == 4


@pytest.mark.parametrize("oriented", [False, True])
def test_joins(oriented):
    a, b = kp.knot("3_1"), kp.knot("4_1")
    if oriented:
        a, b = kp.orient(a), kp.orient(b)
    k = kp.bridge_join(a, b)
    assert kp.sanity_check(k)
    assert kp.degree_sequence(k) == (3, 3) + 7 * (4,)
    assert len(kp.bridges(k)) == 1
    assert kp.sanity_check(kp.crossing_join(a, b))
    assert kp.sanity_check(kp.connected_sum(a, b))
    assert kp.sanity_check(kp.connected_sum(a, kp.reverse(b) if oriented else b))


# closure


@pytest.mark.parametrize("name", ["3_1", "4_1", "6_2", "7_5"])
def test_closure_of_plain_oriented_and_colored_knotoids(name):
    k = kp.knot(name)
    for crossing in k.crossings:
        for diagram in (k, _color(k), kp.orient(k), kp.reverse(_color(kp.orient(k)))):
            knotoid = _remove_underpass(diagram, crossing)
            assert kp.open_end_distance(knotoid) == 1
            assert not kp.is_knot_like_knotoid(knotoid)
            for arguments in ({"under": True}, {"over": True}, {"under": True, "over": True}):
                closed = kp.closure(knotoid, **arguments)
                assert kp.sanity_check(closed)
                assert closed.number_of_crossings == len(k) - 1 + len(arguments)
            kp.clear_endpoint_attributes(diagram)
            closed = kp.closure(knotoid, under=True)
            kp.clear_endpoint_attributes(closed)
            # there can be more than one arc between the two regions, but the result is the same knot
            assert kp.identify(kp.unorient(closed)) == name


def test_open_end_distance_of_knot_type_knotoid():
    k = kp.knot("3_1")
    knotoid = kp.open_arc(k, k.arcs["a", 0])
    assert kp.open_end_distance(knotoid) == 0
    assert kp.is_knot_like_knotoid(knotoid)


def test_open_arc_keeps_attributes():
    k = _color(kp.orient(kp.knot("3_1")))
    knotoid = kp.open_arc(k, k.arcs["a", 0])
    assert set(_colors(knotoid)) == {"red"}
    assert kp.sanity_check(knotoid)


# orientation


def test_orientations_do_not_depend_on_the_run():
    code = (
        "import knotpy as kp\n"
        "print([repr(k) for n in ('3_1', 'L2a_1', 'L6a_4', 't3_1') for k in kp.orientations(kp.PlanarDiagram(n))])\n"
        "print(kp.orient(kp.knot('8_17')), kp.knot('+8_17'), list(kp.knot('8_17').faces))\n"
    )
    # the new processes must find the same knotpy, also if it is not installed (e.g. when the test is run from an IDE)
    root = str(Path(kp.__file__).resolve().parents[1])
    env = {**os.environ, "PYTHONPATH": root, "PYTHONIOENCODING": "utf-8"}
    outputs = {
        subprocess.run(
            [sys.executable, "-c", code], env={**env, "PYTHONHASHSEED": seed}, capture_output=True, check=True
        ).stdout
        for seed in ("1", "2", "3")
    }
    assert len(outputs) == 1


def test_first_orientation_is_orient():
    for k in (kp.knot("4_1"), kp.link("L4a_1"), kp.theta("t3_1")):
        assert kp.orientations(k)[0] == kp.orient(k)
        assert len(kp.orientations(k)) == 2 * len(kp.orientations(k, up_to_reversal=True)) == 2 ** len(kp.edges(k))


def test_reverse_keeps_attributes_and_reverses_name():
    k = _color(kp.orient(kp.knot("3_1")))
    k.nodes["a"].attr["weight"] = 1
    r = kp.reverse(k)
    assert set(_colors(r)) == {"red"}
    assert all("weight" not in ep.attr for ep in r.endpoints)
    assert r.name == "-3_1"
    assert kp.reverse(r) == k
    assert kp.reverse(r).name == "+3_1"
    k.name = "L2a_1+-"
    assert kp.reverse(k).name == "L2a_1-+"


def test_virtual_crossings():
    k = _virtual_trefoil()
    assert kp.number_of_link_components(k) == 1
    assert len(kp.edges(k)) == 1
    assert kp.sanity_check(kp.orient(k))
    assert len(kp.overstrands(k)) == 2

    k = kp.link("L2a_1")
    k.convert_node("a", kp.VirtualCrossing)
    assert kp.number_of_link_components(k) == 2


def test_path_from_equal_endpoint():
    k = kp.knot("3_1")
    ep = kp.Endpoint("a", 0)
    assert len(kp.path_from_endpoint(k, ep)) == 12


# insert, remove, rewire, subdivide


def test_insert_in_oriented_diagram():
    k = kp.orient(kp.theta("t3_1"))
    v = next(iter(k.vertices))
    kp.insert_loop(k, (v, 1))
    kp.insert_new_leaf(k, (v, 0))
    kp.insert_arc(k, ((v, 0), (v, 1)))
    assert kp.sanity_check(k)
    assert k.degree(v) == 8


def test_insert_arc_at_the_same_vertex():
    for positions in ((0, 1), (1, 0), (2, 3), (3, 2)):
        k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
        kp.insert_arc(k, tuple(("a", position) for position in positions))
        assert kp.sanity_check(k)
        assert tuple(k.twin(("a", positions[0]))) == ("a", positions[1])
    with pytest.raises(ValueError):
        kp.insert_arc(k, (("a", 1), ("a", 1)))
    with pytest.raises(ValueError):
        kp.insert_arc(k, (("a", 9), ("b", 0)))


def test_insert_endpoint_checks_vertex_first():
    k = kp.knot("3_1")
    with pytest.raises(ValueError):
        kp.insert_endpoint(k, ("a", 0), ("b", 0))
    assert k == kp.knot("3_1")


def test_subdivide_keeps_attributes_of_each_endpoint():
    k = kp.from_knotpy_notation("a=V(b0) b=V(a0)")
    k.endpoints["a", 0].attr["color"] = "red"
    v = kp.subdivide_endpoint(k, ("a", 0))
    assert k.endpoints["a", 0].attr == {"color": "red"}
    assert k.endpoints[v, 0].attr == {}
    assert k.endpoints["b", 0].attr == {}


def test_subdivide_oriented_arc_by_crossing():
    k = kp.orient(kp.knot("3_1"))
    ep = k.endpoints["a", 0]
    c = kp.subdivide_endpoint_by_crossing(k, ep, 0)
    assert type(k.endpoints["a", 0]) is type(ep)
    assert type(k.endpoints[c, 0]) is not type(ep)
    assert type(k.endpoints[c, 0]) is not type(k.endpoints[c, 2])


@pytest.mark.parametrize("function", ["pull_and_plug_endpoint", "swap_endpoints"])
def test_rewire_oriented(function):
    k = kp.orient(kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)"))
    getattr(kp, function)(k, ("a", 0), ("a", 1))
    # on both vertices the arcs are still twins with opposite orientations
    assert all(type(ep) is not type(k.twin(ep)) and k.twin(k.twin(ep)) == ep for ep in k.endpoints)


def test_swap_endpoints():
    k = kp.from_knotpy_notation("a=V(b0 b1 c0) b=V(a0 a1) c=V(a2)")
    kp.swap_endpoints(k, ("a", 1), ("a", 2))
    assert tuple(k.twin(("a", 1))) == ("c", 0) and tuple(k.twin(("a", 2))) == ("b", 1)
    before = k.copy()
    kp.swap_endpoints(k, ("a", 1), ("c", 0))
    assert k == before


def test_remove_bivalent_vertex_checks():
    k = kp.OrientedPlanarDiagram()
    k.add_vertices_from("abc")
    k.set_arc((kp.OutgoingEndpoint("a", 0), kp.IngoingEndpoint("b", 0)))
    k.set_arc((kp.OutgoingEndpoint("c", 0), kp.IngoingEndpoint("b", 1)))
    with pytest.raises(ValueError):
        kp.remove_bivalent_vertex(k, "b")
    assert kp.remove_bivalent_vertices(k) == 0
    unknot = kp.knot("0_1")
    kp.remove_bivalent_vertex(unknot, next(iter(unknot.nodes)), keep_if_unknot=False)
    assert len(unknot) == 0


# sanity


def test_sanity_check_of_invalid_diagrams():
    k = kp.knot("3_1")
    k.nodes["a"][0] = None
    assert not kp.sanity_check(k)

    k = kp.knot("3_1")
    k.set_endpoint(("a", 0), ("z", 0))
    assert not kp.sanity_check(k)

    not_planar = kp.from_knotpy_notation("a=X(b0 b1 b2 b3) b=X(a0 a1 a2 a3)")
    with pytest.raises(ValueError):
        kp.sanity_check_raise_exception([kp.knot("3_1"), not_planar])
    assert not kp.sanity_check([kp.knot("3_1"), not_planar])

    k = kp.PlanarDiagram()
    k.add_vertex("a")
    assert kp.sanity_check(k)


# symmetry


def test_mirror_framing_and_name():
    k = kp.knot("3_1")
    k.framing = 2
    assert kp.mirror(k).framing == -2
    switched = kp.mirror(k, ["a"])
    assert switched.framing == 2
    assert not switched.name
    assert kp.identify(switched) == "0_1"
    k.name = "L2a_1*+-"
    assert kp.mirror(k).name == "L2a_1+-"


# tangles


def test_rotate_and_integer_tangle():
    a, b = kp.tangle_decompositions(kp.knot("4_1"))[0]
    assert kp.is_integer_tangle(a) and kp.is_integer_tangle(b)
    rotated = kp.rotate(a, 90, inplace=False)
    labels = {node: inst.attr["tangle_endpoint"] for node, inst in a.nodes.items() if "tangle_endpoint" in inst.attr}
    assert all(rotated.nodes[node].attr["tangle_endpoint"] == (i + 1) % 4 for node, i in labels.items())
    assert kp.sanity_check(kp.compose_tangles(rotated, b))
    with pytest.raises(ValueError):
        kp.tangle_decompositions(a)


def test_compose_trivial_tangles():
    """The numerator closures of the tangle 0 with itself and with its rotation are the unlink and the unknot."""
    tangle = kp.from_knotpy_notation("a=V(b0) b=V(a0) c=V(d0) d=V(c0)")
    for i, node in enumerate("abcd"):
        tangle.nodes[node].attr["tangle_endpoint"] = i
    assert kp.is_integer_tangle(tangle)
    assert kp.number_of_unknots(kp.compose_tangles(tangle, tangle)) == 2
    assert kp.number_of_unknots(kp.compose_tangles(tangle, kp.rotate(tangle, 90, inplace=False))) == 1


# topology and other


def test_is_link_with_unknots():
    assert kp.is_link(kp.knot("0_1"))
    assert kp.is_link(kp.disjoint_union(kp.knot("3_1"), kp.knot("0_1")))
    assert not kp.is_link(kp.theta("t3_1"))


def test_is_bridge_accepts_endpoints_and_arcs():
    k = kp.from_knotpy_notation("a=V(a1 a0 b0) b=V(a2 b2 b1)")
    bridge = k.arcs["a", 2]
    assert kp.is_bridge(k, bridge) and kp.is_bridge(k, tuple(bridge)) and kp.is_bridge(k, k.endpoints["a", 2])
    assert not kp.is_bridge(k, k.endpoints["a", 0])
    assert bridge not in kp.arc_face_graph(k)[bridge]


def test_is_adjacent_and_is_incident():
    k = kp.knot("4_1")
    a0, a1, a2 = k.arcs["a", 0], k.arcs["a", 1], k.arcs["a", 2]
    assert kp.is_adjacent(k, a0, a1)
    other = next(arc for arc in k.arcs if all(ep.node not in {e.node for e in a0} for ep in arc))
    assert not kp.is_adjacent(k, a0, other)
    ep = k.endpoints["a", 0]
    assert kp.is_incident(k, "a", ep) and kp.is_incident(k, a0, "a") and kp.is_incident(k, ep, a0)
    assert not kp.is_incident(k, ep, a2) and not kp.is_incident(k, "b", ep)


def test_cycles_of_length_two_need_two_arcs():
    k = kp.from_knotpy_notation("a=V(b0) b=V(a0)")
    assert kp.cycles(k, 2) == set()
    k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
    assert kp.cycles(k, 2) == {("a", "b")}


@pytest.mark.parametrize("name, n", [("3_1", 2), ("4_1", 3), ("L2a_1", 2), ("0_1", 3)])
def test_cable(name, n):
    k = kp.PlanarDiagram(name)
    c = kp.cable(k, n)
    assert kp.sanity_check(c)
    assert c.number_of_crossings == n * n * k.number_of_crossings
    assert kp.number_of_link_components(c) == n * kp.number_of_link_components(k)

    o = kp.cable(kp.orient(k), n)
    assert isinstance(o, OrientedPlanarDiagram) and kp.sanity_check(o)
    if k.crossings:
        assert kp.writhe(o) == n * n * kp.writhe(kp.orient(k))
