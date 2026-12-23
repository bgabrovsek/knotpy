"""R5 twists of the two ends of a loop at a vertex, e.g. in handcuffs such as H0_1."""

import pytest

import knotpy as kp
from knotpy.algorithms.sanity import sanity_check
from knotpy.notation.native import from_knotpy_notation
from knotpy.reidemeister.reidemeister_1 import (
    find_reidemeister_1_add_kink,
    find_reidemeister_1_remove_kink,
    reidemeister_1_add_kink,
    reidemeister_1_remove_kink,
)
from knotpy.reidemeister.reidemeister_5 import (
    find_reidemeister_5_twists,
    find_reidemeister_5_untwists,
    reidemeister_5_twist,
    reidemeister_5_untwist,
)

DIAGRAMS = {
    "trivial handcuff": "a=V(a1 a0 b0) b=V(a2 b2 b1)",
    "trefoil tied in one loop": "a=X(b3 c0 c3 b0) b=X(a3 c2 v0 a0) c=X(a1 v1 b1 a2) v=V(b2 c1 w0) w=V(v2 w2 w1)",
    "loop on a larger graph": "a=V(b0 b2 c0) b=V(a0 c1 a1) c=V(a2 b1 d0) d=V(c2 d2 d1)",
    "bouquet of two loops": "a=V(a1 a0 a3 a2)",
    "unknot": "a=V(a1 a0)",
}


def _twists(k):
    """Return (twisted ends of a loop?, location) for all twists."""
    return [(tuple(k.twin(under)) == tuple(over), (under, over)) for under, over in find_reidemeister_5_twists(k)]


def _keys(diagrams):
    return {_key(k) for k in diagrams}


def _key(k):
    """Canonical notation without the name and framing."""
    k = k.copy()
    k.attr.clear()
    return str(kp.canonical(k))


@pytest.mark.parametrize("code", DIAGRAMS.values(), ids=DIAGRAMS.keys())
def test_twist_of_a_loop(code):
    k = from_knotpy_notation(code)
    assert any(is_loop for is_loop, _ in _twists(k))
    kinked = _keys(reidemeister_1_add_kink(k, location) for location in find_reidemeister_1_add_kink(k))

    for is_loop, location in _twists(k):
        twisted = reidemeister_5_twist(k, location)
        assert sanity_check(twisted), location
        assert twisted.number_of_crossings == k.number_of_crossings + 1
        assert _key(k) == _key(from_knotpy_notation(code))  # the input is not modified

        # untwisting gives the original diagram
        assert _key(k) in _keys(reidemeister_5_untwist(twisted, face)
                                for face in find_reidemeister_5_untwists(twisted)), location

        # twisting the ends of a loop is the same as putting a kink on it
        if is_loop:
            assert _key(twisted) in kinked, location
            assert _key(k) in _keys(reidemeister_1_remove_kink(twisted, endpoint)
                                    for endpoint in find_reidemeister_1_remove_kink(twisted)), location


def test_under_and_over():
    """Exchanging the two endpoints gives the opposite crossing."""
    k = from_knotpy_notation(DIAGRAMS["trivial handcuff"])
    for is_loop, (under, over) in _twists(k):
        if is_loop:
            first, second = reidemeister_5_twist(k, (under, over)), reidemeister_5_twist(k, (over, under))
            assert _key(first) != _key(second)
            assert _key(kp.mirror(first)) == _key(second)


def test_inplace_and_colors():
    k = from_knotpy_notation(DIAGRAMS["trivial handcuff"])
    for color, pairs in (("red", [("a", 0), ("a", 1)]), ("blue", [("b", 1), ("b", 2)]), ("green", [("a", 2), ("b", 0)])):
        for pair in pairs:
            k.endpoint_from_pair(pair).attr["color"] = color

    for _, (under, over) in _twists(k):
        twisted = k.copy()
        assert reidemeister_5_twist(twisted, (under, over), inplace=True) is twisted
        assert sanity_check(twisted)
        assert all(ep.attr["color"] == twisted.twin(ep).attr["color"] for ep in twisted.endpoints)
        for crossing in twisted.crossings:
            colors = [twisted.endpoint_from_pair((crossing, i)).attr["color"] for i in range(4)]
            assert colors[0] == colors[2] and colors[1] == colors[3]
        for v in k.vertices:
            before = sorted(k.endpoint_from_pair((v, i)).attr["color"] for i in range(3))
            assert before == sorted(twisted.endpoint_from_pair((v, i)).attr["color"] for i in range(3))


def test_simplify_undoes_twists():
    for code in (DIAGRAMS["trivial handcuff"], DIAGRAMS["trefoil tied in one loop"]):
        k = from_knotpy_notation(code)
        n = k.number_of_crossings
        for _, location in _twists(k):
            twisted = reidemeister_5_twist(k, location)
            assert kp.simplify(twisted, depth=1).number_of_crossings <= n
