"""Tests for bugs that were fixed in the invariants."""

import warnings
from collections import Counter

import pytest
import sympy as sp

import knotpy as kp
from knotpy.invariants.bracket import bracket_from_homflypt
from knotpy.invariants.jones import jones_from_homflypt
from knotpy.invariants.skein import smoothen_crossing
from knotpy.invariants.yamada import _naive_yamada_polynomial

KNOTOID = "a=V(b3) b=X(c0 c2 c1 a0) c=X(b0 b2 b1 d0) d=V(c3)"


@pytest.fixture(autouse=True)
def _default_settings():
    """Use the default settings without tables, and restore the settings after the test."""
    old_settings = kp.settings.dump()
    kp.settings.load({"framed": True, "use_precomputed_invariants": False})
    yield
    kp.settings.load(old_settings)


def _framed(k, framing=0):
    k = k.copy()
    k.framing = framing
    return k


@pytest.mark.parametrize("invariant", [kp.bracket, kp.jones, kp.kauffman])
def test_unframed_invariants_ignore_framing(invariant):
    for k in (kp.knot("3_1"), kp.link("L4a_1")):
        assert invariant(k) == invariant(_framed(k, 1)) == invariant(_framed(k, -2))


def test_skein_module_ignores_framing():
    for k in (kp.knot("3_1"), kp.theta("t3_1")):
        assert kp.kauffman_bracket_skein_module(k) == kp.kauffman_bracket_skein_module(_framed(k, 1))


@pytest.mark.parametrize("name", ["3_1", "L2a_1"])
def test_framed_bracket_is_invariant(name):
    k = _framed(kp.link(name) if name.startswith("L") else kp.knot(name))
    polynomial = kp.bracket(k, normalize=False)
    module = kp.kauffman_bracket_skein_module(k, normalize=False)
    for move in kp.all_reidemeister_moves(k):
        assert kp.bracket(move, normalize=False) == polynomial
        assert kp.kauffman_bracket_skein_module(move, normalize=False) == module


def test_precomputed_framed_bracket():
    for framing in (None, 0, 1):
        k = _framed(kp.knot("3_1*"), framing)
        computed = kp.bracket(k, normalize=False)
        kp.settings.use_precomputed_invariants = True
        assert kp.bracket(k, normalize=False) == computed
        kp.settings.use_precomputed_invariants = False


def test_framed_yamada_is_invariant():
    k = _framed(kp.theta("t3_1"))
    polynomial = kp.yamada(k, normalize=False)
    assert polynomial == _naive_yamada_polynomial(k, normalize=False)
    for move in kp.all_reidemeister_moves(k):
        assert kp.yamada(move, normalize=False) == polynomial


def test_twist_and_untwist_do_not_change_framing():
    k = _framed(kp.theta("t3_1"))
    for location in list(kp.find_reidemeister_5_twists(k)):
        twisted = kp.reidemeister_5_twist(k, location)
        faces = kp.find_reidemeister_5_untwists(twisted)
        assert 0 in [kp.reidemeister_5_untwist(twisted, face).framing for face in faces]


def test_arrow_polynomial_of_unframed_diagram():
    k = kp.from_knotpy_notation(KNOTOID)
    assert kp.arrow_polynomial(k, normalize=False) == kp.arrow_polynomial(_framed(k), normalize=False)


def _current_settings():
    return {key: set(value) if key == "allowed_moves" else value for key, value in kp.settings.dump().items()}


def test_settings_are_restored_after_an_error():
    kp.settings.load({"framed": False, "use_precomputed_invariants": False})
    kp.settings.allowed_moves = "R1,R2,R3"
    old_settings = _current_settings()
    k = kp.from_knotpy_notation(KNOTOID)
    for invariant in (kp.bracket, kp.homflypt, kp.kauffman):
        with pytest.raises(ValueError):
            invariant(k)
        assert _current_settings() == old_settings
    with pytest.raises(NotImplementedError):
        kp.kauffman_bracket_skein_module(kp.orient(kp.knot("3_1")))
    assert _current_settings() == old_settings


def test_kauffman_does_not_depend_on_settings():
    polynomial = kp.kauffman(kp.knot("4_1"))
    kp.settings.allowed_moves = "R3"
    assert kp.kauffman(kp.knot("4_1")) == polynomial


def test_bracket_and_jones_of_links_from_homflypt():
    for name in ("L2a_1", "L4a_1", "L5a_1", "L6a_4"):
        for k in kp.orientations(kp.link(name)):
            polynomial = kp.homflypt(k, variables="xyz")
            assert bracket_from_homflypt(polynomial) == kp.bracket(k)
            assert jones_from_homflypt(polynomial) == kp.jones(k)


def test_multivariable_alexander_of_unknot():
    assert kp.multivariable_alexander(kp.knot("0_1")) == 1


@pytest.mark.parametrize("name", ["0_1", "3_1", "L2a_1"])
def test_multivariable_alexander_of_diagrams_with_kinks(name):
    k = kp.link(name) if name.startswith("L") else kp.knot(name)
    polynomial = kp.multivariable_alexander(k)
    for ep in list(k.endpoints)[:4]:
        for sign in (1, -1):
            assert kp.multivariable_alexander(kp.reidemeister_1_add_kink(k, (ep, sign))) == polynomial


def test_multivariable_alexander_of_component_without_undercrossings():
    # the smaller component lies above the trefoil or the unknot
    for name in ("0_1", "3_1"):
        k = kp.disjoint_union(kp.knot(name), kp.knot("0_1"))
        kp.settings.allowed_moves = "R1,R2"
        pokes = [q for q in kp.all_reidemeister_moves(k) if len(q) > len(k)]
        assert pokes
        for q in pokes:
            assert kp.multivariable_alexander(q) == 0


def test_alexander_polynomials_are_equal():
    t, t1 = sp.symbols("t t1")
    for k in kp.knots(range(3, 8)):
        polynomial = kp.multivariable_alexander(k).subs(t1, t)
        assert sp.expand(polynomial - kp.alexander(k)) == 0 or sp.expand(polynomial + kp.alexander(k)) == 0


def test_fundamental_group_with_isolated_vertex():
    k = kp.orient(kp.knot("3_1"))
    k.add_vertex("v", degree=0)
    assert len(kp.fundamental_group(k).relators) == 3


def test_fox_derivative_of_powers():
    F, x, y = sp.combinatorics.free_groups.free_group("x y")
    X, Y = x.array_form[0][0], y.array_form[0][0]
    assert sp.expand(kp.fox_derivative(x ** 3 * y, x) - (1 + X + X ** 2)) == 0
    assert sp.expand(kp.fox_derivative(y * x ** -2, x) + Y / X + Y / X ** 2) == 0


def test_tutte_does_not_change_the_diagram():
    k = kp.from_knotpy_notation("a=V(b1 c0) b=V(c1 a0) c=V(a1 b0)")
    attr = dict(k.attr)
    kp.tutte(k)
    assert k.attr == attr


def test_unplugging_ignores_framing():
    k = kp.theta("t3_1")
    assert kp.unplugging(_framed(k, 3)) == kp.unplugging(k)


@pytest.mark.parametrize("method", ["A", "B"])
def test_smoothing_of_oriented_diagram(method):
    with pytest.raises(ValueError, match="'O'"):
        smoothen_crossing(kp.orient(kp.knot("3_1")), "a", method=method)


def test_smoothing_number_of_unknots():
    # a curve with one crossing
    k = kp.from_knotpy_notation("a=X(a1 a0 a3 a2)")
    unknots = Counter(kp.remove_unknots(smoothen_crossing(k, "a", method=method)) for method in "AB")
    assert unknots == {1: 1, 2: 1}


def _fails_for_4_1(k):
    if "4_1" in k.name:
        raise RuntimeError("test")
    return kp.writhe(k)


def test_skipped_diagrams_give_a_warning():
    with pytest.warns(UserWarning, match="1 of 2 diagrams were skipped.*RuntimeError: test"):
        groups = kp.group_by_invariants(kp.knots([3, 4]), _fails_for_4_1, parallel=False)
    assert [k.name for group in groups.values() for k in group] == ["3_1"]


def test_save_invariants_does_not_lose_diagrams(tmp_path):
    # names that are missing, repeated, or not allowed as file names in Windows
    knots = kp.knots([3], mirror=True) + kp.knots([3, 4])
    unnamed = [k.copy(name=None) for k in kp.knots([5])]
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        kp.save_invariants(knots + unnamed, kp.writhe, path=tmp_path, parallel=True, max_workers=2)
    names = [path.name for path in tmp_path.iterdir()]
    assert len(names) == len(knots) + len(unnamed)
    assert not any("*" in name for name in names)
