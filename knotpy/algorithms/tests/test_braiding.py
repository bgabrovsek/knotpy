import pytest

import knotpy as kp
from knotpy.algorithms.braiding import _seifert_circles


def test_known_braids():
    assert kp.to_braid(kp.knot("3_1")) == kp.Braid([1, 1, 1])
    assert kp.to_braid(kp.knot("3_1*")) == kp.Braid([-1, -1, -1])
    assert kp.to_braid(kp.knot("0_1")) == kp.Braid()


def test_unlink_and_split_link():
    assert kp.to_braid(kp.unlink(3)) == kp.Braid([], 3)
    k = kp.disjoint_union(kp.knot("3_1"), kp.knot("0_1"), kp.knot("4_1"))
    b = kp.to_braid(k)
    assert b.strands == 2 + 1 + 3
    assert kp.number_of_disjoint_components(b.closure()) == 3
    assert kp.identify(b.closure()) == kp.identify(k)


def test_bivalent_vertices():
    """Bivalent vertices on the strands are ignored, e.g. the ones that remain after Reidemeister moves of an unknot."""
    k = kp.knot("5_2")
    kp.subdivide_endpoint(k, ("a", 0))
    kp.subdivide_endpoint(k, ("b", 1))
    copy = k.copy()
    assert kp.to_braid(k) == kp.to_braid(kp.knot("5_2"))
    assert k == copy
    assert kp.to_braid(kp.from_knotpy_notation("a=V(b0 b1) b=V(a1 a0)")) == kp.Braid()


def test_kinks():
    k = kp.from_pd_notation("X[1,1,2,2]")
    assert kp.to_braid(k).strands == 2
    assert kp.is_unknot(kp.simplify(kp.to_braid(k).closure()))


def test_orientation_of_links():
    """The two orientations of the link L4a_1 have different braids, with the same number of components."""
    k = kp.link("L4a_1")
    for o in kp.orientations(k):
        closure = kp.to_braid(o).closure(oriented=True)
        assert kp.writhe(closure) == kp.writhe(o)
        assert kp.homflypt(closure) == kp.homflypt(o)


@pytest.mark.parametrize("allowed_moves", ["R1", "R1,R2,R3"])
def test_diagram_and_settings_do_not_change(allowed_moves, recwarn):
    k = kp.orient(kp.knot("5_2"))
    copy = k.copy()
    old = kp.settings.dump()
    try:
        kp.settings.allowed_moves = allowed_moves
        kp.settings.trace_moves = True
        settings = kp.settings.dump()
        kp.to_braid(k)
        assert kp.settings.dump() == settings
    finally:
        kp.settings.load(old)
    assert k == copy and k.attr == copy.attr
    assert not recwarn.list


def test_number_of_strands_and_crossings():
    """The strands are the Seifert circles, and each of the at most (s - 1)(s - 2) / 2 moves adds two crossings."""
    for k in kp.knots([3, 4, 5, 6, 7, 8]):
        o = kp.orient(k)
        s = len(_seifert_circles(o))
        b = kp.to_braid(o)
        assert b.strands == s
        assert len(b.word) - len(o) in range(0, (s - 1) * (s - 2) + 1, 2)
        assert sum(1 if i > 0 else -1 for i in b.word) == kp.writhe(o)


@pytest.mark.parametrize("k", [
    kp.PlanarDiagram(),
    kp.theta("T3_1"),
    kp.knotoid("K2_1"),
])
def test_not_a_link(k):
    with pytest.raises(ValueError):
        kp.to_braid(k)


def test_virtual_crossing():
    k = kp.knot("3_1")
    k.convert_node("a", kp.VirtualCrossing)
    with pytest.raises(ValueError):
        kp.to_braid(k)
