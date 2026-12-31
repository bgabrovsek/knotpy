"""Tests for the tables of bonded knots and knotoids."""

import sys

import pytest
import sympy as sp

import knotpy as kp


@pytest.fixture
def knotoid_moves():
    """Do not allow R4, which moves the endpoints of a knotoid over the arcs."""
    old = kp.settings.allowed_moves
    kp.settings.allowed_moves = "r1,r2,r3"
    yield
    kp.settings.allowed_moves = old


def _invariants(k):
    return {
        "kauffman_bracket": kp.kauffman_bracket_skein_module(k, normalize=True)[0][0],
        "arrow": kp.arrow_polynomial(k),
        "affine_index": kp.affine_index_polynomial(k),
        "mock_alexander": kp.mock_alexander_polynomial(k),
        "yamada": kp.yamada(kp.closure(k, over=True, under=True)),
    }


def _equal(p, q):
    return sp.expand(p - q) == 0


# bonded knots

def test_bonded_knots_in_the_table():
    diagrams = kp.bonded_knots()
    assert len(diagrams) == len({k.name for k in diagrams}) == len({kp.canonical(k) for k in diagrams}) == 2014
    assert [len(kp.bonded_knots(family=family)) for family in "BHL"] == [900, 574, 540]
    for k in diagrams:
        family, crossings, bonds = k.name[0], int(k.name[2]), int(k.name[4])
        assert (len(k.crossings), len(k.vertices)) == (crossings, 2 * bonds) and len(k) <= 10
        assert kp.is_bonded_knot(k) and kp.sanity_check(k)
        assert not k.is_frozen()
        if bonds == 1:  # with more bonds, the graph is not a theta curve or a handcuff
            assert kp.is_theta_curve(k) == (family == "B") and kp.is_handcuff(k) == (family == "H")


def test_select_bonded_knots():
    assert [k.name for k in kp.bonded_knots(3, 1, mirror=True)] == ["B(3,1)_1", "B(3,1)_1*"]
    assert [k.name for k in kp.bonded_knots(2, mirror=True, bonds=1)] == ["H(2,1)_1"]  # amphicheiral
    assert len(kp.bonded_knots(mirror=True)) == 2014 + 1807
    assert {len(k.crossings) for k in kp.bonded_knots([0, 1])} == {0, 1}
    assert {len(k.vertices) for k in kp.bonded_knots(bonds=[4, 5])} == {8, 10}
    assert kp.bonded_knots(8, 2) == []
    for arguments in ({"crossings": 9}, {"crossings": -1}, {"bonds": 0}, {"bonds": 6}, {"family": "BX"}):
        with pytest.raises(ValueError):
            kp.bonded_knots(**arguments)


def test_names_of_bonded_knots():
    for name in ("B(0,3)#3_1", "B(3,1)_1*", "H(2,1)_1", "H(2,1)_1*"):
        assert kp.bonded_knot(name).name == name
    assert kp.bonded_knot(" b(3, 1)_1 ").name == "B(3,1)_1"
    for name in ("B(3,1)_99", "B(3,1)", "T3_1", "3_1", "B(0,3)_1", ""):
        with pytest.raises(ValueError):
            kp.bonded_knot(name)
        assert kp.bonded_knot_precomputed_yamada(name) is None


def test_bonded_knots_with_one_bond_are_in_the_theta_table():
    for k in kp.bonded_knots(range(6), 1, family="BH"):
        if "#3" not in k.name:
            assert kp.identify(k) is not None


def test_precomputed_yamada_of_bonded_knots():
    for k in kp.bonded_knots(range(5), [1, 2], mirror=True):
        if len(k) <= 7:
            polynomial = kp.yamada(k)
            assert _equal(kp.bonded_knot_precomputed_yamada(k.name), polynomial)
            assert _equal(kp.bonded_knot_precomputed_yamada(k), polynomial)
            assert _equal(kp.bonded_knot_precomputed_yamada(kp.flip(k)), polynomial)

    colored = kp.bond_colorings(kp.bonded_knot("B(3,1)_1*"), "red", None)[0]
    assert _equal(kp.bonded_knot_precomputed_yamada(colored), kp.yamada(colored))
    assert kp.bonded_knot_precomputed_yamada(kp.knot("3_1")) is None


# knotoids

def test_knotoids_in_the_table():
    diagrams = kp.knotoids()
    assert [len(kp.knotoids(n)) for n in range(8)] == [1, 0, 1, 2, 8, 24, 121, 575]
    assert len({k.name for k in diagrams}) == len({kp.canonical(k) for k in diagrams}) == 732
    for k in diagrams:
        assert kp.is_knotoid(k) and kp.sanity_check(k) and not k.is_frozen()
        assert k.name.startswith(f"K{len(k.crossings)}_")
    assert len(kp.knotoids(mirror=True)) == 732 + 726
    for crossings in (8, -1):
        with pytest.raises(ValueError):
            kp.knotoids(crossings)


def test_names_of_knotoids():
    assert kp.knotoid("K5_24") == kp.knotoid("5_24")
    assert kp.knotoid("5_24").name == "K5_24" and kp.knotoid("k5_24*").name == "K5_24*"
    for name in ("K5_25", "K1_1", "K5", "B(3,1)_1", "-K3_1", ""):
        with pytest.raises(ValueError):
            kp.knotoid(name)
        assert kp.knotoid_precomputed_invariants(name) is None


def test_precomputed_invariants_of_knotoids(knotoid_moves):
    # K7_42 and K7_68 have the same invariants
    assert kp.knotoid_precomputed_invariants("K7_42") == kp.knotoid_precomputed_invariants("K7_68")

    for k in kp.knotoids(range(5), mirror=True):
        invariants = _invariants(k)
        rotated = kp.flip(k)
        for precomputed in map(kp.knotoid_precomputed_invariants, (k.name, k, rotated, kp.orient(k))):
            assert precomputed.keys() == invariants.keys()
            assert all(_equal(precomputed[name], value) for name, value in invariants.items())
    assert kp.knotoid_precomputed_invariants(kp.knot("3_1")) is None


def test_knotoid_invariants_cannot_be_changed():
    kp.knotoid_precomputed_invariants("K2_1").clear()
    assert len(kp.knotoid_precomputed_invariants("K2_1")) == 5


# identify

def _unnamed(k):
    k = k.copy()
    k.attr.clear()
    return k


def test_identify_bonded_knots():
    for k in kp.bonded_knots(range(5), mirror=True):
        name = kp.identify(_unnamed(k))
        assert name == kp.identify(kp.flip(_unnamed(k)))
        if len(k.vertices) > 2 or k.name[0] == "L" or "#3" in k.name:
            assert name == k.name
        else:  # the names of theta curves and handcuffs are preferred
            assert _equal(kp.theta_precomputed_yamada(name), kp.bonded_knot_precomputed_yamada(k.name))


def test_one_bond_is_identified_as_theta_curve_or_handcuff():
    diagrams = [k for k in kp.bonded_knots(range(8), 1, mirror=True, family="BH") if "#3" not in k.name]
    names = {kp.identify(k) for k in diagrams}
    assert names == {k.name.lstrip("+") for k in kp.thetas_and_handcuffs(mirror=True)}
    assert len(names) == len(diagrams) == 275


def test_identify_changed_diagrams(knotoid_moves):
    knotoid = kp.reidemeister_1_add_kink(kp.knotoid("K5_24*"), kp.choose_reidemeister_1_add_kink(kp.knotoid("K5_24*")))
    bonded = kp.bonded_knot("B(4,2)_3*")
    kp.settings.allowed_moves = None  # R4 would unknot the knotoid
    bonded = kp.reidemeister_1_add_kink(bonded, kp.choose_reidemeister_1_add_kink(bonded))
    for k, name in ((knotoid, "K5_24*"), (bonded, "B(4,2)_3*")):
        assert kp.identify(_unnamed(k)) == name
        assert "R4" in kp.settings.allowed_moves


def test_identify_by_invariants(monkeypatch):
    """If the diagram is not found in the table, all names with the same invariants are returned."""
    monkeypatch.setattr(sys.modules["knotpy.tables.knotoid"], "_lookup_knotoid_diagram", lambda k: None)
    assert kp.identify(kp.knotoid("K7_42")) == ["K7_42", "K7_68"]
    assert kp.identify(kp.knotoid("K7_68*")) == ["K7_42*", "K7_68*"]
    assert kp.identify(kp.knotoid("K3_2")) == "K3_2"

    monkeypatch.setattr(sys.modules["knotpy.tables.bonded"], "_lookup_bonded_diagram", lambda k: None)
    assert kp.identify(kp.bonded_knot("L(4,1)_2*")) == "L(4,1)_2*"
    assert "B(4,2)_3" in kp.identify(kp.bonded_knot("B(4,2)_3"))


def test_identify_colored_bonds():
    colorings = kp.bond_colorings(kp.bonded_knot("B(4,2)_3"), "red", None)
    assert len(colorings) > 1
    for k in colorings:
        assert kp.identify(k) == "B(4,2)_3(red)" and kp.identify(k, with_color=False) == "B(4,2)_3"


def test_identify_split_and_unknown_diagrams():
    bonded, knotoid, knot = kp.bonded_knot("B(4,2)_3"), kp.knotoid("K2_1"), kp.knot("3_1")
    assert set(kp.identify(kp.disjoint_union(bonded, knot)).split(" ⊔ ")) == {"B(4,2)_3", "3_1"}
    assert set(kp.identify(kp.disjoint_union(knotoid, knot)).split(" ⊔ ")) == {"K2_1", "3_1"}
    assert set(kp.identify(kp.disjoint_union(knotoid, bonded)).split(" ⊔ ")) == {"K2_1", "B(4,2)_3"}
    assert kp.identify(kp.disjoint_union(knotoid, knotoid)) == "K2_1 ⊔ K2_1"
    assert kp.identify(kp.connected_sum(bonded, knot)) is None
    # three loops, each joined by an edge to the same vertex, are not a bonded knot
    k = kp.from_knotpy_notation("a=V(b0 c0 d0) b=V(a0 b2 b1) c=V(a1 c2 c1) d=V(a2 d2 d1)")
    assert not kp.is_bonded_knot(k) and kp.identify(k) is None


def test_names_and_symmetry_type():
    assert kp.knot("B(4,2)_3*") == kp.bonded_knot("B(4,2)_3*")
    assert kp.PlanarDiagram("H(2,2)#3_1").name == "H(2,2)#3_1"
    with pytest.raises(ValueError):
        kp.knot("B(9,9)_1")
    # K3_1 is not the knot 3_1
    assert kp.symmetry_type(kp.knotoid("K3_1")) is None and kp.symmetry_type(kp.knot("3_1")) == "reversible"
    assert kp.symmetry_type(kp.bonded_knot("B(4,2)_3")) is None
