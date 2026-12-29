"""Tests of invariants of diagrams with virtual crossings."""

import pytest
import sympy as sp

import knotpy as kp


def _virtual(k, *nodes):
    k = k.copy()
    k.convert_nodes(nodes, kp.VirtualCrossing)
    return k


def test_bracket_of_virtual_trefoil():
    A = sp.Symbol("A")
    k = _virtual(kp.knot("3_1"), "a")
    # the states of a diagram with two classical crossings, computed by hand: A² + 1 - A⁻⁴, up to the mirror image
    expected = A ** 2 + 1 - A ** -4
    assert kp.bracket(k, normalize=False) in (expected, sp.expand(expected.subs(A, 1 / A)))


def test_bracket_of_unlink():
    A = sp.Symbol("A")
    k = kp.link("L2a_1")
    assert sp.expand(kp.bracket(_virtual(k, "a", "b")) + A ** 2 + A ** -2) == 0


@pytest.mark.parametrize("invariant", (
    kp.homflypt, kp.kauffman, kp.alexander, kp.conway, kp.yamada, kp.unplugging, kp.arrow_polynomial,
    kp.affine_index_polynomial, kp.mock_alexander_polynomial, kp.kauffman_bracket_skein_module,
))
def test_not_implemented(invariant):
    with pytest.raises(ValueError, match="virtual"):
        invariant(_virtual(kp.knot("4_1"), "a"))


def test_identify():
    k = kp.knot("3_1")
    k.convert_node("a", kp.VirtualCrossing)
    assert kp.identify(k) is None
    t = kp.theta("t3_1")
    t.convert_node(next(iter(t.crossings)), kp.VirtualCrossing)
    assert kp.identify(t) is None
    kink = kp.reidemeister_1_add_kink(kp.knot("3_1"), (("a", 0), kp.VirtualCrossing))
    assert kp.identify(kink) == "3_1"


def test_is_alternating():
    k = kp.knot("5_1")
    assert kp.is_alternating(k)
    assert kp.is_alternating(_virtual(k, *k.nodes))
    assert not kp.is_alternating(_virtual(k, next(iter(k.nodes))))
