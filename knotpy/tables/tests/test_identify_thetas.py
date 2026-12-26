"""Tests for looping over, identifying and looking up invariants of theta curves and handcuffs."""

import sympy as sp

import knotpy as kp
from knotpy.algorithms.symmetry import flip, mirror
from knotpy.algorithms.topology import is_handcuff, is_theta_curve
from knotpy.invariants.yamada import yamada_mirror
from knotpy.notation.native import from_knotpy_notation
from knotpy.reidemeister.simplify import reduce_equivalent_diagrams
from knotpy.tables.theta import (
    _identify_theta,
    theta_precomputed_yamada,
    thetas_and_handcuffs,
)


def _expected(name):
    """The generators name table diagrams "+T3_1" when mirrors are included; identify omits the "+"."""
    return name.lstrip("+")


def _unnamed(k):
    k = k.copy()
    k.attr.pop("name", None)
    return k


def test_loop_over_thetas_and_handcuffs():
    assert len(kp.thetas()) == 91
    assert len(kp.handcuffs()) == 49
    assert len(kp.thetas(mirror=True)) == 91 + 90
    assert len(kp.handcuffs(mirror=True)) == 49 + 45
    names = [k.name for k in thetas_and_handcuffs(mirror=True)]
    assert len(names) == len(set(names)) == 275
    assert [k.name for k in thetas_and_handcuffs(crossings=iter([2, 3]))] == ["T3_1", "H2_1"]


def test_graph_type():
    assert all(is_theta_curve(k) and not is_handcuff(k) for k in kp.thetas())
    assert all(is_handcuff(k) and not is_theta_curve(k) for k in kp.handcuffs())
    for name in ("3_1", "L2a_1"):
        assert not is_theta_curve(kp.knot(name)) and not is_handcuff(kp.knot(name))


def test_symmetry_column():
    """An entry is chiral exactly when its Yamada polynomial is not symmetric.

    A non-symmetric polynomial proves that an entry is chiral. A symmetric one proves nothing,
    so for those entries Reidemeister moves from the diagram to its mirror are found.
    """
    mirrors = {m.name for m in thetas_and_handcuffs(mirror=True)}  # computed once, it is the slow part
    for k in thetas_and_handcuffs():
        polynomial = theta_precomputed_yamada(k.name)
        symmetric = polynomial == 0 or sp.expand(yamada_mirror(polynomial) - polynomial) == 0
        assert symmetric == ("-" + k.name not in mirrors), k.name
        if symmetric and k.number_of_crossings <= 6:  # H7_17 alone would take about a second
            pair = {kp.canonical(_unnamed(k)), kp.canonical(mirror(_unnamed(k)))}
            assert len(reduce_equivalent_diagrams(pair, depth=1)) == 1, k.name


def test_precomputed_yamada():
    for k in thetas_and_handcuffs(crossings=range(6), mirror=True):
        by_name = theta_precomputed_yamada(k.name)
        # the polynomials themselves are recomputed in test_theta_table_consistency, so only small ones here
        expected = kp.yamada(k) if k.number_of_crossings <= 4 else by_name
        assert sp.expand(by_name - expected) == 0, k.name
        assert sp.expand(theta_precomputed_yamada(_unnamed(k)) - expected) == 0, k.name
    assert theta_precomputed_yamada("T3_1*") == theta_precomputed_yamada("-T3_1")
    assert theta_precomputed_yamada("T3_2") is None
    assert theta_precomputed_yamada(kp.knot("3_1")) is None


def test_identify_table_diagrams():
    for k in thetas_and_handcuffs(mirror=True):
        assert kp.identify(_unnamed(k)) == _expected(k.name), k.name
        assert kp.identify(flip(_unnamed(k))) == _expected(k.name), k.name


def test_identify_ignores_wrong_name():
    k = kp.theta("T5_1")
    k.name = "T3_1"
    assert kp.identify(k) == "T5_1"
    assert theta_precomputed_yamada(k) == theta_precomputed_yamada("T5_1")


def test_identify_by_yamada():
    """A 7-crossing diagram of T6_2, which is not in the table and needs an R3 move to simplify."""
    k = from_knotpy_notation(OLD_T6_2)
    assert k.number_of_crossings == 7
    assert kp.identify(k) in ("T6_2", "-T6_2")
    assert kp.yamada(k) == theta_precomputed_yamada(kp.identify(k))


def test_zero_yamada_is_not_the_trivial_handcuff():
    """A knotted handcuff with separable loops has zero polynomial, like H0_1."""
    k = from_knotpy_notation(
        "a=X(b3 c0 c3 b0) b=X(a3 c2 v0 a0) c=X(a1 v1 b1 a2) v=V(b2 c1 w0) w=V(v2 w2 w1)"
    )
    assert is_handcuff(k)
    assert kp.yamada(k) == 0
    assert _identify_theta(k) is None
    assert kp.identify(kp.handcuff("H0_1")) == "H0_1"


def test_identify_with_colors():
    k = kp.theta("-T3_1")
    for endpoint in k.endpoints:
        endpoint.attr["color"] = "red"
    assert kp.identify(k) == "-T3_1(red)"
    assert kp.identify(k, with_color=False) == "-T3_1"


OLD_T6_2 = (
    "a=V(b0 c3 d3) b=X(a0 e0 f0 c0) c=X(b3 g0 g3 a1) d=X(g2 h0 e1 a2)"
    " e=V(b1 d2 h3) f=X(b2 h2 i3 i2) g=X(c1 i1 d0 c2) h=X(d1 i0 f1 e2) i=X(h1 g1 f3 f2)"
)
