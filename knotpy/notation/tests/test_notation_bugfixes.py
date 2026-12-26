"""Regression tests for the bugs fixed in the cleanup of knotpy.notation."""

import random
import re

import pytest
import sympy as sp

import knotpy as kp
from knotpy.algorithms.sanity import sanity_check
from knotpy.classes.node import Vertex, VirtualCrossing
from knotpy.classes.planardiagram import PlanarDiagram


def _virtual_trefoil():
    k = kp.knot("3_1").copy()
    k.convert_node("a", VirtualCrossing)
    return k


def _random_graph(rng):
    """Return a random planar graph with parallel edges."""
    k = kp.knot(rng.choice(["3_1", "4_1", "5_2", "6_2", "7_4", "8_19"])).copy()
    k.convert_nodes(k.crossings, Vertex)
    for _ in range(rng.randint(0, 3)):
        node = rng.choice(sorted(k.nodes))
        k.remove_arc((k.twin((node, 0)), (node, 0)))
        if any(k.degree(node) == 0 for node in k.nodes):
            break
    return k


def _to_topoly(k):
    """Return the Topoly notation of a graph with vertices, the endpoints are in CW order."""
    numbers = {node: i + 1 for i, node in enumerate(k.nodes)}
    return ";".join(
        f"{numbers[node]}V" + "".join(f"{numbers[ep.node]}V" for ep in reversed(list(k.nodes[node]))) for node in k.nodes
    )


# native


@pytest.mark.parametrize(
    "value", [None, True, 1.5, -3, "a'b", 'a"', "x;y", "(hi) z", "a]b", "a=b", "a: {", (1, 2), [1, [2, 3]], {"a": {"b": 1}}]
)
def test_native_attribute_values(value):
    k = kp.knot("3_1").copy()
    k.attr["my key"] = value
    k.nodes["a"].attr["x"] = value
    k.nodes["b"][1]["y"] = value
    l = kp.from_knotpy_notation(kp.to_knotpy_notation(k))
    assert l == k and l.attr == k.attr


def test_native_isolated_vertices_and_virtual_crossings():
    k = PlanarDiagram()
    k.add_vertices_from("ab")
    for l in (k, _virtual_trefoil()):
        assert kp.from_knotpy_notation(kp.to_knotpy_notation(l)) == l
        assert kp.from_knotpy_notation(str(l)) == l


def test_native_node_names():
    k = kp.knot("3_1").copy()
    k.relabel_nodes({"a": "aa"})
    assert kp.from_knotpy_notation(kp.to_knotpy_notation(k)) == k
    k.relabel_nodes({"aa": 1})
    with pytest.raises(ValueError):
        kp.to_knotpy_notation(k)


def test_native_attributes_that_are_not_literals():
    t, x = sp.symbols("t x")
    k = kp.knot("3_1")
    for value in (t + 1, x / 2 - t**-3, sp.sqrt(t), float("inf"), -float("inf"), "a → b", [t, {"a": (1, x)}]):
        k.attr["value"] = value
        assert kp.from_knotpy_notation(kp.to_knotpy_notation(k)).attr["value"] == value


def test_native_does_not_run_code():
    for value in ("__import__('os').getcwd()", "'os.getcwd()' + t", "(1).__class__"):
        with pytest.raises(ValueError):
            kp.from_knotpy_notation(f"a=V(b0) b=V(a0) ['x'={value}]")


def test_native_endpoint_that_is_not_set():
    k = PlanarDiagram()
    k.add_vertex("a", degree=1)
    with pytest.raises(ValueError):
        kp.to_knotpy_notation(k)


@pytest.mark.parametrize(
    "notation", ["hello", "a=V(b0) b=V(a0) c=Q(a1)", "a=V(b0) b=V(a)", "a=V(b0) b=V(a0) ['x'=f(y)]", "a=V() a=V()",
                 "a=V(b0) b=V(a0) [; c:{'x'=1}]"]
)
def test_native_invalid(notation):
    with pytest.raises(ValueError):
        kp.from_knotpy_notation(notation)


# EM


def test_em():
    k = kp.knot("3_1")
    em = kp.to_em_notation(k)
    assert em["a"] == [tuple(ep) for ep in k.nodes["a"]]
    assert kp.from_em_notation(em) == k
    assert kp.from_em_notation(str(em)) == k


def test_em_from_iterators():
    k = kp.from_em_notation({"a": iter([("b", 0)]), "b": iter([("a", 0)])})
    assert k.number_of_arcs == 1


def test_condensed_em_separator():
    k = kp.knot("4_1")
    for separator in (",", " ", "; ", "|"):
        assert kp.from_condensed_em_notation(kp.to_condensed_em_notation(k, separator), separator) == k


def test_em_invalid():
    with pytest.raises(ValueError):
        kp.from_em_notation({"a": [("a", 0), ("a", 1), ("a", 2), ("a", 3)]})
    with pytest.raises(ValueError):
        kp.from_em_notation({"a": [("b", 0)], "b": [("c", 0)]})
    for notation in ("z0,a0", "0b,a0", "b0!,a0", ",".join(["a"] * 53)):
        with pytest.raises(ValueError):
            kp.from_condensed_em_notation(notation)


# PD


@pytest.mark.parametrize(
    "notation",
    [
        "PD[X[1,5,2,4],X[3,1,4,6],X[5,3,6,2]]",
        "PD [ X[1, 5, 2, 4], X[3, 1, 4, 6], X[5, 3, 6, 2] ]",
        "Xp[1,5,2,4],Xn[3,1,4,6],X[5,3,6,2]",
        "X[1,5,2,4];X[3,1,4,6];X[5,3,6,2];",
        "[[1, 5, 2, 4],\n [3, 1, 4, 6],\n [5, 3, 6, 2]]",
        "X[1,5,2,4] X[3,1,4,6] X[5,3,6,2]",
        [(1, 5, 2, 4), (3, 1, 4, 6), (5, 3, 6, 2)],
    ],
)
def test_pd_formats(notation):
    assert kp.from_pd_notation(notation) == kp.from_condensed_pd_notation("aebd cadf ecfb")


def _writhe(k):
    return sum(k.nodes[crossing].sign() for crossing in k.crossings)


def _knottheory_writhe(notation):
    """Return the writhe as in KnotTheory, i.e. from the numbers of arcs."""
    crossings = [map(int, arcs.split(",")) for arcs in re.findall(r"X\[([^]]*)]", notation)]
    return sum(1 if j - l == 1 or l - j > 1 else -1 for _, j, _, l in crossings)


@pytest.mark.parametrize("name", ("3_1", "4_1", "7_5", "8_19", "L2a1", "L4a1", "L6a4", "L7n1", "L8n3"))
def test_pd_standard_numbers(name):
    k = PlanarDiagram(name)
    for k in [k, *kp.orientations(k)]:
        notation = kp.to_pd_notation(k)
        k_oriented = kp.from_pd_notation(notation, oriented=True)
        assert sanity_check(k_oriented)
        assert _writhe(k_oriented) == _knottheory_writhe(notation)
        assert kp.canonical(k_oriented if k.is_oriented() else kp.unorient(k_oriented)) == kp.canonical(k)


def test_pd_of_trefoil():
    pd = "X[1,5,2,4],X[3,1,4,6],X[5,3,6,2]"
    assert kp.to_pd_notation(kp.from_pd_notation(pd)) == pd
    assert kp.to_pd_notation(kp.from_pd_notation(pd, oriented=True)) == pd


def test_pd_notation_of_previous_versions():
    """The arcs were enumerated by 0, 1, 2, ... in any order."""
    pd = "X[0,1,2,3],X[3,4,5,0],X[1,5,4,2]"
    assert kp.canonical(kp.from_pd_notation(pd)) == kp.canonical(kp.knot("3_1"))
    with pytest.raises(ValueError):
        kp.from_pd_notation(pd, oriented=True)


def test_pd_symbols():
    k = kp.from_pd_notation("PD[Xm[2,3,1,4],Xm[4,1,3,2]]", oriented=True)
    assert _writhe(k) == -2
    k = kp.from_pd_notation("PD[Xp[2,4,1,3],Xp[4,2,3,1]]", oriented=True)
    assert _writhe(k) == 2
    for notation in ("Loop[1]", "P[1,1]", "V[1,1]"):
        for oriented in (False, True):
            k = kp.from_pd_notation(f"PD[{notation}]", oriented=oriented)
            assert kp.canonical(kp.unorient(k) if oriented else k) == kp.canonical(kp.knot("0_1"))
    assert len(kp.from_pd_notation("PD[P[1,2],P[2,1],Loop[3]]", oriented=True)) == 3


def test_pd_orientation_is_not_determined():
    for notation in ("V[1],V[1]", "V[1,2,3],V[3,2,1]", "Xp[1,5,2,4],Xm[3,1,4,6],X[5,3,6,2]"):
        with pytest.raises(ValueError):
            kp.from_pd_notation(notation, oriented=True)


def test_pd_many_nodes():
    k = kp.from_pd_notation([[2 * i, 2 * i, 2 * i + 1, 2 * i + 1] for i in range(60)])
    assert len(k) == 60


def test_pd_empty_and_virtual():
    assert kp.from_pd_notation(kp.to_pd_notation(PlanarDiagram())) == PlanarDiagram()
    for to_notation in (kp.to_pd_notation, kp.to_condensed_pd_notation):
        with pytest.raises(ValueError):
            to_notation(_virtual_trefoil())


def test_pd_invalid():
    for notation in ("V[1],V[1],junk", "V[1]", "Loop[1,2]", "P[1]", "X[1,1]", "VX[1,1,2,2]", "V[a],V[a]"):
        with pytest.raises(ValueError):
            kp.from_pd_notation(notation)


def test_condensed_pd_isolated_vertex():
    k = PlanarDiagram()
    k.add_vertex("a")
    with pytest.raises(ValueError):
        kp.to_condensed_pd_notation(k)


# plantri and Topoly


def test_plantri_uses_cw_order_and_sorted_nodes():
    assert kp.to_plantri_notation(kp.from_plantri_notation("4 bcd,adc,abd,acb")) == "4 bcd,adc,abd,acb"
    k = PlanarDiagram()
    k.add_vertices_from("bac")
    k.set_arcs_from("a0b0,b1c0")
    assert kp.canonical(kp.from_plantri_notation(kp.to_plantri_notation(k))) == kp.canonical(k)


def test_plantri_and_topoly_parallel_edges():
    for seed in range(200):
        k = _random_graph(random.Random(seed))
        k_plantri = kp.from_plantri_notation(kp.to_plantri_notation(k))
        k_topoly = kp.from_topoly_em_notation(_to_topoly(k))
        assert sanity_check(k_plantri) and sanity_check(k_topoly)
        assert kp.to_plantri_notation(k_plantri) == kp.to_plantri_notation(k)


@pytest.mark.parametrize(
    "notation, edges",
    [  # output of plantri 5.5 with the option -Q, the edges are from its edge code
        ("5 b,acc,bbded,cc,c", "a=V(b2) b=V(c3 c4 a0) c=V(d1 e0 d0 b0 b1) d=V(c2 c0) e=V(c1)"),
        ("5 b,accc,bbdbe,c,c", "a=V(b3) b=V(c0 c3 c1 a0) c=V(b0 b2 e0 b1 d0) d=V(c4) e=V(c2)"),
        ("5 b,acc,bbdd,cce,d", "a=V(b0) b=V(a0 c2 c3) c=V(d1 d2 b1 b2) d=V(e0 c0 c1) e=V(d0)"),
    ],
)
def test_plantri_convention_of_parallel_edges(notation, edges):
    k = kp.from_plantri_notation(notation)
    assert kp.canonical(k) == kp.canonical(kp.from_knotpy_notation(edges))
    assert kp.to_plantri_notation(k) == notation


def test_plantri_52_vertices():
    notation = "1: " + " ".join(f"{i + 1}[{(i + 1) % 52 + 1} {(i - 1) % 52 + 1}]" for i in range(52))
    assert len(kp.from_plantri_notation(notation)) == 52


def test_plantri_isolated_and_invalid():
    assert len(kp.from_plantri_notation("3 b,a,")) == 3
    for notation in ("2 b,c", "2 b,", "", "1 a"):
        with pytest.raises(ValueError):
            kp.from_plantri_notation(notation)


def test_topoly():
    k = kp.from_topoly_em_notation("1V7c4d2V;2V1V5a7d;3-6c4c4b6d;4-7b3c3b1V;5-2V6b6a7a;6+5c5b3a3d;7+5d4a1V2V")
    assert sanity_check(k)
    assert str(k.nodes["a"]) == "V(b2 d0 g3)" and str(k.nodes["f"]) == "X(e2 e1 c0 c3)"
    for notation in ("1V3c2V;2V1V3d;3+1V1V2V2V", "1V2V", "1V2V;2+1V", "1V1V;1V1V", "1X"):
        with pytest.raises(ValueError):
            kp.from_topoly_em_notation(notation)


# DT


def test_dt_of_links():
    assert kp.to_dt_notation(PlanarDiagram("L2a1")) == [[4], [2]]
    for name in ("L4a1", "L5a1", "L6a4", "L7n1", "L8n3"):
        k = PlanarDiagram(name)
        labels = [abs(label) for component in kp.to_dt_notation(k) for label in component]
        assert sorted(labels) == list(range(2, 2 * len(k) + 1, 2))


def test_dt_of_split_link():
    k = kp.disjoint_union(kp.knot("3_1"), kp.knot("3_1"))
    assert kp.to_dt_notation(k) == [[4, 6, 2], [10, 12, 8]]


# dispatcher


def test_dispatcher_condensed_pd():
    assert kp.to_notation_dispatcher("condensed PD") is kp.to_condensed_pd_notation
    assert kp.from_notation_dispatcher("cpd") is kp.from_condensed_pd_notation
