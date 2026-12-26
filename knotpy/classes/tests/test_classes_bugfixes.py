"""Regression tests for the bugs fixed in the cleanup of knotpy.classes."""

import copy
import pickle
import random

import pytest

import knotpy as kp
from knotpy.algorithms.disjoint_union import disjoint_union
from knotpy.classes.endpoint import Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.freezing import freeze, lock, unfreeze
from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import OrientedPlanarDiagram, PlanarDiagram


def _random_diagram(rng):
    """Return a diagram with four vertices, random arcs (also loops), and different colors of arcs."""
    k = PlanarDiagram()
    degrees = {node: rng.randint(1, 4) for node in "abcd"}
    degrees["a"] += sum(degrees.values()) % 2
    k.add_vertices_from(degrees)
    endpoints = [(node, i) for node, degree in degrees.items() for i in range(degree)]
    rng.shuffle(endpoints)
    for color, arc in enumerate(zip(endpoints[::2], endpoints[1::2])):
        k.set_arc(arc, color=color)
    return k


def _arcs(k):
    """Return the arcs as {color: {(node, position), ...}}, and check that the twins agree."""
    arcs = {}
    for node in k.nodes:
        for i, ep in enumerate(k.nodes[node]):
            twin = k.nodes[ep.node][ep.position]
            assert tuple(twin) == (node, i)
            assert twin.attr == ep.attr
            arcs.setdefault(ep["color"], set()).add((node, i))
    return arcs


# comparison


def test_equality_with_other_types():
    k = kp.knot("3_1")
    assert k != 5 and k != None and 5 not in [k]
    assert k != kp.orientations(k)[0]
    assert Endpoint("a", 0) != IngoingEndpoint("a", 0)
    assert Endpoint("a", 0) != ("a", 0)
    assert Vertex() != 0


def test_equality_of_attributes_with_different_types():
    k, l = kp.knot("3_1"), kp.knot("3_1")
    k.nodes["a"].attr["color"], l.nodes["a"].attr["color"] = "red", 1
    assert k != l
    k.nodes["a"].attr["color"] = 1.0
    assert k == l


def test_equal_objects_have_equal_hash():
    k, l = kp.knot("3_1"), kp.knot("3_1")
    k.framing, l.framing = None, 0
    assert k == l and hash(k) == hash(l)
    assert Endpoint("a", 0, color=1) == Endpoint("a", 0) and hash(Endpoint("a", 0, color=1)) == hash(Endpoint("a", 0))
    assert Vertex(color=1) == Vertex() and hash(Vertex(color=1)) == hash(Vertex())


def test_compare_nodes_with_missing_endpoints():
    assert Vertex(degree=2) == Vertex(degree=2)
    assert Vertex(degree=1) < Vertex([Endpoint("a", 0)])


def test_node_names_of_different_types():
    k = PlanarDiagram()
    k.add_vertices_from([1, "a"])
    k.set_arc(((1, 0), ("a", 0)))
    assert k == k.copy() and hash(k) == hash(k.copy())
    assert "a → V" in str(k)


# views


def test_number_of_faces():
    assert len(PlanarDiagram().faces) == 0
    k = disjoint_union(kp.knot("3_1"), kp.knot("4_1"))
    assert len(k.faces) == len(list(k.faces)) == 11


def test_views_after_pickle_and_deepcopy():
    k = PlanarDiagram("3_1")
    k.add_vertex("v")
    assert len(k.crossings) == 3
    for l in (pickle.loads(pickle.dumps(k)), copy.deepcopy(k)):
        assert set(l.crossings) == set(k.crossings) and list(l.vertices) == ["v"]


def test_filtered_view_contains_only_its_type():
    k = PlanarDiagram("3_1")
    k.add_vertex("v")
    with pytest.raises(KeyError):
        k.crossings["v"]
    assert k.crossings.get("v") is None


def test_missing_keys():
    k = kp.knot("3_1")
    for view in (k.nodes, k.crossings, k.endpoints, k.arcs):
        with pytest.raises(KeyError):
            view["z"]
        assert view.get(0) is None


def test_endpoint_as_key():
    k = kp.knot("3_1")
    for ep in k.endpoints:
        assert k.endpoints[ep] == ep
        assert k.arcs[ep] == frozenset((ep, k.twin(ep)))
    assert len(k.endpoints.items()) == 12


def test_arc_contains_endpoints_of_the_diagram():
    k = kp.knot("3_1")
    k.set_arc((("a", 0), tuple(k.twin(("a", 0)))), color="red")
    assert all(ep["color"] == "red" for ep in k.arcs[Endpoint("a", 0)])


def test_repr_of_views():
    k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
    assert repr(k.endpoints) == "a → (a0 a1), b → (b0 b1)"
    assert repr(k.arcs) == "a0 ↔ b0, a1 ↔ b1"
    assert "None" not in repr(k.faces) and "a0" in repr(k.faces)


# modifying diagrams


@pytest.mark.parametrize("number_of_nodes", [1, 2])
def test_remove_nodes_with_loops(number_of_nodes):
    for seed in range(300):
        rng = random.Random(seed)
        k = _random_diagram(rng)
        nodes = rng.sample("abcd", number_of_nodes)
        colors = {color for color, arc in _arcs(k).items() if not any(node in nodes for node, _ in arc)}
        k.remove_nodes_from(nodes)
        assert set(_arcs(k)) == colors


def test_remove_and_convert_all_nodes_of_a_view():
    k = PlanarDiagram("3_1")
    k.convert_nodes(k.crossings, Vertex)
    assert k.number_of_vertices == 3
    k.remove_nodes_from(k.vertices)
    assert len(k) == 0


def test_remove_the_same_arc_twice():
    k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
    arc = k.arcs["a", 1]
    k.remove_arcs_from([arc, arc])
    assert k.number_of_arcs == 1


def test_permute_node_with_loops():
    for seed in range(300):
        rng = random.Random(seed)
        k = _random_diagram(rng)
        node = rng.choice("abcd")
        permutation = list(range(k.degree(node)))
        rng.shuffle(permutation)
        expected = {
            color: {(v, permutation[i] if v == node else i) for v, i in arc} for color, arc in _arcs(k).items()
        }
        k.permute_node(node, permutation)
        assert _arcs(k) == expected


def test_relabel_nodes_with_the_same_name():
    k = kp.knot("3_1")
    k = k.copy()
    with pytest.raises(ValueError):
        k.relabel_nodes({"a": "b"})
    assert k == kp.knot("3_1")


def test_add_node_errors():
    k = PlanarDiagram()
    with pytest.raises(ValueError):
        k.add_node(None, Vertex)
    with pytest.raises(TypeError):
        k.add_nodes_from("ab")


def test_sign_with_missing_endpoints():
    with pytest.raises(TypeError):
        Crossing().sign()


# creating diagrams


def test_unknown_name():
    with pytest.raises(ValueError, match="not a knot"):
        PlanarDiagram("not a knot")


def test_copy_with_missing_endpoints():
    k = PlanarDiagram()
    k.add_vertex("a", degree=2)
    assert k.copy() == k


def test_copy_oriented_to_unoriented_subclass():
    class MyDiagram(PlanarDiagram):
        pass

    k = kp.orientations(kp.knot("3_1"))[0].copy(copy_using=MyDiagram)
    assert type(k) is MyDiagram
    assert all(type(ep) is Endpoint for ep in k.endpoints)


def test_copy_unoriented_to_oriented():
    with pytest.raises(ValueError):
        kp.knot("3_1").copy(copy_using=OrientedPlanarDiagram)


# freezing


def test_frozen_diagram_cannot_be_modified():
    k = freeze(PlanarDiagram("3_1"))
    with pytest.raises(RuntimeError):
        k.clear()
    with pytest.raises(RuntimeError):
        k.convert_nodes(["a"], Vertex)
    assert k == kp.knot("3_1")


def test_copies_of_an_unfrozen_diagram_are_independent():
    k = unfreeze(freeze(PlanarDiagram("3_1")))
    for l in (copy.deepcopy(k), pickle.loads(pickle.dumps(k))):
        l.add_vertex("z")
        assert len(l) == 4 and len(k) == 3


def test_locked_diagram():
    k = lock(PlanarDiagram("3_1"))
    assert k.is_locked() and k.is_frozen()
    with pytest.raises(ValueError):
        unfreeze(k)
    assert not unfreeze(k, inplace=False).is_frozen()
    assert pickle.loads(pickle.dumps(k)).is_locked()
