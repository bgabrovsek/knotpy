import sys

import pytest

import knotpy as kp
from knotpy.reidemeister.reidemeister import reidemeister_moves_generator

# the module itself (knotpy.invariants.unplugging is shadowed by the function of the same name)
import knotpy.invariants.unplugging  # noqa: F401
_unplugging_module = sys.modules["knotpy.invariants.unplugging"]
_canonical_sequence = _unplugging_module._canonical_sequence
_color_set = _unplugging_module._color_set


def get_diagrams():
    notation1 = "a=V(b0 c0 d3) b=V(a0 d2 c1) c=X(a1 b2 e3 f0) d=X(f3 g0 b1 a2) e=X(g3 g2 f1 c2) f=X(c3 e2 g1 d0) g=X(d1 f2 e1 e0)"
    notation2 = "a=V(b0 c0 d0) b=V(a0 d2 e0) c=V(a1 e3 f0) d=V(a2 g3 b1) e=X(b2 g2 f1 c1) f=X(c2 e2 g1 g0) g=X(f3 f2 e1 d1)"
    #notation3 = "a=X(b3 b2 c3 c2) b=X(d0 e0 a1 a0) c=X(e3 f3 a3 a2) d=X(b0 f2 f1 g3) e=X(b1 g2 g1 c0) f=X(g0 d2 d1 c1) g=X(f0 e2 e1 d3)"
    #notation4 = "a=V(b0 c0 d0) b=V(a0 d3 e0) c=V(a1 e2 f0) d=X(a2 f2 g0 b1) e=V(b2 g2 c1) f=V(c2 g1 d1) g=V(d2 f1 e1)"
    #notation5 = "a=V(b0 c0 d3) b=V(a0 d2 e3) c=X(a1 e2 f3 f2) d=X(f1 g0 b1 a2) e=X(g3 g2 c1 b2) f=X(g1 d0 c3 c2) g=X(d1 f0 e1 e0)"

    return [kp.from_knotpy_notation(n) for n in (notation1, notation2)] #, notation3, notation4, notation5)]


def get_small_diagrams():
    """Small examples for the (slow) invariance tests: the trefoil theta curve t3_1 (3 crossings)."""
    return [kp.from_knotpy_notation("a=V(b0 c0 d3) b=V(a0 d2 e3) c=X(a1 e2 e1 d0) d=X(c3 e0 b1 a2) e=X(d1 c2 c1 b2)")]


def _reidemeister_neighbours(k, limit=10):
    """The first `limit` (in canonical order) diagrams that are one Reidemeister move away from k.
    The limit keeps the test time reasonable, since each constituent needs to be simplified."""
    neighbours = sorted({kp.canonical(_) for _ in reidemeister_moves_generator([kp.canonical(k)])})
    return neighbours if limit is None else neighbours[:limit]


def show_uncolored_unplugging():
    for k in get_diagrams():
        print(k)
        for _ in kp.unplugging(k, simplify=True):
            print("  ", _, "   --->   ", kp.identify(_))


# labels

def test_color_set():
    assert _color_set(["red", "red"], mixed_color=None) == ("red",)
    assert _color_set(["red", "blue", "red"], mixed_color=None) == ("blue", "red")
    assert _color_set(["red", "red"], mixed_color="magenta") == "red"
    assert _color_set(["red", "blue"], mixed_color="magenta") == "magenta"


def test_canonical_sequence_closed():
    r, b, g = "red", "blue", "green"
    # rotations are the same cyclic sequence
    assert _canonical_sequence([r, b, r, b], closed=True) == _canonical_sequence([b, r, b, r], closed=True) == (b, r, b, r)
    # consecutive equal colors merge, also over the end of the cycle
    assert _canonical_sequence([r, r, b, b, r], closed=True) == (b, r)
    assert _canonical_sequence([r, r, r], closed=True) == (r,)
    # reversing the direction gives the same sequence, unless oriented
    assert _canonical_sequence([b, r, g], closed=True) == _canonical_sequence([b, g, r], closed=True) == (b, g, r)
    assert _canonical_sequence([b, r, g], closed=True, oriented=True) == (b, r, g)


def test_canonical_sequence_open():
    r, b, g = "red", "blue", "green"
    # open arcs are not cyclic: the ends do not merge
    assert _canonical_sequence([r, b, b, r], closed=False) == (r, b, r)
    assert _canonical_sequence([r, b, g], closed=False) == _canonical_sequence([g, b, r], closed=False) == (g, b, r)
    assert _canonical_sequence([r, b, g], closed=False, oriented=True) == (r, b, g)


# unplugging

def test_theta_curve_constituents():
    # standard theta curve: 3 x 3 choices, the 3 consistent ones give the (unknotted) constituent cycles,
    # in the other 6 all edges are cut and nothing remains
    theta = kp.from_knotpy_notation("a=V(b0 b1 b2) b=V(a0 a1 a2)")
    u = kp.unplugging(theta)
    assert len(u) == 9
    assert sum(len(c) == 0 for c in u) == 6
    assert sum(c.number_of_crossings == 0 and len(c) == 1 for c in u) == 3


def test_input_not_modified():
    k = get_diagrams()[1]
    b = kp.bond_colorings(k, bond_color="red", non_bonded_color="blue")[0]
    before = str(b)
    kp.unplugging(b, colors="sequence")
    assert str(b) == before


def test_partly_colored():
    theta = kp.from_knotpy_notation("a=V(b0 b1 b2) b=V(a0 a1 a2)")
    ep = next(iter(theta.endpoints))
    ep.attr["color"] = "red"
    with pytest.raises(ValueError):
        kp.unplugging(theta)
    u = kp.unplugging(theta, default_color="blue")
    assert len(u) == 9


@pytest.mark.slow
def test_uncolored_unplugging_invariance():
    for k in get_small_diagrams():
        u = kp.unplugging(k)
        for rk in _reidemeister_neighbours(k, limit=5):
            assert kp.unplugging(rk) == u, f"Diff:\n{k}\n{rk}"


@pytest.mark.slow
@pytest.mark.parametrize("colors", ["set", "sequence"])
def test_colored_unplugging_invariance(colors):
    for k in get_small_diagrams():
        try:
            bonded_knots = kp.bond_colorings(k, bond_color="red", non_bonded_color="blue")
        except ValueError:
            continue  # not a bonded knot candidate (e.g. no vertices, or a closed component without vertices)
        for b in bonded_knots:
            u = kp.unplugging(b, colors=colors)
            for rb in _reidemeister_neighbours(b, limit=2):
                assert kp.unplugging(rb, colors=colors) == u, f"Diff:\n{b}\n{rb}"


def _with_colors(k, colors):
    k = k.copy()
    for color, edge in zip(colors, kp.edges(k), strict=True):
        for ep in edge:
            k.endpoints[ep.node, ep.position].attr["color"] = color
    return k


@pytest.mark.parametrize("colors", ["set", "sequence"])
def test_whitehead_colors_can_be_switched(colors):
    # the components of the Whitehead link can be interchanged, but the self-crossing changes the color
    k = kp.link("L5a_1")
    assert (kp.unplugging(_with_colors(k, ("red", "blue")), colors=colors)
            == kp.unplugging(_with_colors(k, ("blue", "red")), colors=colors))


def test_colored_link_from_the_other_side():
    # the Borromean rings with three colors
    k = _with_colors(kp.link("L6a_4"), ("red", "green", "blue"))
    assert kp.unplugging(k) == kp.unplugging(kp.flip(k, inplace=False))


@pytest.mark.slow
@pytest.mark.parametrize("colors", ["set", "sequence"])
def test_colored_unplugging_whitehead_constituent(colors):
    # one of the constituents of the handcuff H5_1 is the Whitehead link
    k = _with_colors(kp.handcuff("H5_1"), ("blue", "blue", "red"))
    u = kp.unplugging(k, colors=colors)
    for rk in kp.r1_add_kink_generator(k):
        assert kp.unplugging(rk, colors=colors) == u, f"Diff:\n{k}\n{rk}"


def test_whitehead():
    """
    "Diagram a → V(b0), b → V(a0), c → X(d3 d2 e3 f0), d → X(f3 g0 c1 c0), e → X(g3 g2 f1 c2), f → X(c3 e2 g1 d0), g → X(d1 f2 e1 e0)"
    "Diagram a → V(b0), b → V(a0), c → X(g3 g2 e1 f2), d → X(e3 g0 f1 f0), e → X(f3 c2 g1 d0), f → X(d3 d2 c3 e0), g → X(d1 e2 c1 c0)"

    Returns:

    """
    a="c → X(d3 d2 e3 f0), d → X(f3 g0 c1 c0), e → X(g3 g2 f1 c2), f → X(c3 e2 g1 d0), g → X(d1 f2 e1 e0)"
    b="c → X(g3 g2 e1 f2), d → X(e3 g0 f1 f0), e → X(f3 c2 g1 d0), f → X(d3 d2 c3 e0), g → X(d1 e2 c1 c0)"

    knot1 = kp.from_knotpy_notation(a)
    knot2 = kp.from_knotpy_notation(b)
    print(knot1)
    print(knot2)
    print(knot1 == knot2)

    q1=knot1.copy()
    q2=knot2.copy()

    for ep in q1.endpoints:
        ep.attr["color"] = "blue"
    for ep in q2.endpoints:
        ep.attr["color"] = "blue"


    c1 = kp.canonical(knot1)
    c2 = kp.canonical(knot2)
    print(c1)
    print(c2)
    print(c1 == c2)

    c1 = kp.canonical(q1)
    c2 = kp.canonical(q2)
    print(c1)
    print(c2)
    print(c1 == c2)


if __name__ == '__main__':
    show_uncolored_unplugging()
