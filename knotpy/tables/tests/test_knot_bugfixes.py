"""Regression tests for bugs fixed in knotpy.tables.knot."""

import knotpy as kp
from knotpy.algorithms.connected_sum import connected_sum
from knotpy.reidemeister.reidemeister_1 import choose_reidemeister_1_add_kink, reidemeister_1_add_kink
from knotpy.tables.knot import (
    knot_precomputed_homflypt,
    symmetry_type,
    _knot_variations,
    _normalize_knot_name,
    _remove_symmetry_duplicates,
    _lookup_knot_diagram,
)


def _add_kink(k):
    k = reidemeister_1_add_kink(k, choose_reidemeister_1_add_kink(k))
    k.name = ""
    return k


def test_identify_uncolored_has_no_color_suffix():
    k = kp.knot("6_2")
    assert kp.identify(k) == "6_2"
    assert kp.identify(k, with_color=True) == "6_2"
    assert kp.identify(kp.knot("+3_1")) == "+3_1"


def test_reversed_knot_name_has_single_sign():
    assert kp.knot("-3_1").name == "-3_1"
    assert kp.knot("-3_1*").name == "-3_1*"
    assert kp.knot("+3_1*").name == "+3_1*"
    assert kp.knot("-4_1").name == "-4_1"


def test_precomputed_homflypt_for_reversed_knots():
    for name in ["-3_1", "-3_1*", "-5_2", "-9_32*"]:
        k = kp.knot(name)
        h = knot_precomputed_homflypt(k)
        assert h is not None, name
        assert h == knot_precomputed_homflypt(kp.knot(name.replace("-", "+")))


def test_identify_more_than_12_crossings_does_not_crash():
    k = connected_sum(kp.knot("6_2"), kp.knot("7_1"))
    k.name = ""
    assert k.number_of_crossings == 13
    kp.identify(k, with_color=False)  # must not raise IndexError

    k = _add_kink(kp.knot("12a_1"))
    assert k.number_of_crossings == 13
    assert kp.identify(k, with_color=False) == "12a_1"


def test_identify_simplified_diagram_exactly():
    # 10_132 and 5_1* share the HOMFLYPT polynomial, so this needs the exact table match
    k = _add_kink(kp.knot("10_132"))
    assert kp.identify(k, with_color=False) == "10_132"
    k = _add_kink(kp.knot("3_1"))
    assert kp.identify(k, with_color=False) == "3_1"


def test_identify_returns_normalized_names():
    for k in kp.knots(range(0, 9)):
        name = k.name
        sym = symmetry_type(name)
        expected_mirror = name + "*" if sym in ("chiral", "reversible") else name
        assert kp.identify(kp.mirror(k), with_color=False) == expected_mirror
        for s in "+-":
            for m in ["", "*"]:
                oriented_name = s + name + m
                result = kp.identify(kp.knot(oriented_name), with_color=False)
                assert isinstance(result, str), (oriented_name, result)
                assert result in _knot_variations(oriented_name), (oriented_name, result)
                assert result == _normalize_knot_name(oriented_name)


def test_normalize_knot_name():
    # reversible
    assert _normalize_knot_name("-3_1") == "+3_1"
    assert _normalize_knot_name("-3_1*") == "+3_1*"
    assert _normalize_knot_name("3_1*") == "3_1*"
    # fully amphicheiral
    assert _normalize_knot_name("4_1*") == "4_1"
    assert _normalize_knot_name("-4_1*") == "+4_1"
    # negative amphicheiral: +K = -K*, -K = +K*
    assert _normalize_knot_name("-8_17*") == "+8_17"
    assert _normalize_knot_name("+8_17*") == "-8_17"
    assert _normalize_knot_name("-8_17") == "-8_17"
    # positive amphicheiral: +K = +K*, -K = -K*
    assert _normalize_knot_name("+12a_427*") == "+12a_427"
    assert _normalize_knot_name("-12a_427*") == "-12a_427"
    # chiral
    assert _normalize_knot_name("-9_32*") == "-9_32*"
    # unknown
    assert _normalize_knot_name("L2a_1") is None


def test_no_candidates_returns_none():
    assert _remove_symmetry_duplicates([]) is None


def test_symmetry_type_of_ambiguous_diagram_returns_none(monkeypatch):
    import sys
    knot_module = sys.modules["knotpy.tables.knot"]  # the attribute knotpy.tables.knot is the knot() function
    monkeypatch.setattr(knot_module, "identify", lambda k, with_color=True: ["5_1*", "10_132"])
    assert knot_module.symmetry_type(kp.knot("5_1")) is None


def test_lookup_knot_diagram():
    from knotpy.algorithms.canonical import canonical
    assert _lookup_knot_diagram(canonical(kp.knot("7_4"))) == "7_4"
    assert _lookup_knot_diagram(canonical(_add_kink(kp.knot("12a_1")))) is None
