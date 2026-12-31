"""Tests of pass moves."""

import random

import pytest

import knotpy as kp


@pytest.fixture(autouse=True)
def default_settings():
    kp.settings.load({})
    random.seed(0)
    yield
    kp.settings.load({})


def _number_of_crossings(k):
    return k.number_of_crossings + k.number_of_virtual_crossings


def _without_pass_moves(invariant, k):
    """Compute an invariant while pass moves are not allowed, so that they are not used in the computation."""
    allowed_moves = kp.settings.allowed_moves
    kp.settings.allowed_moves = [move for move in allowed_moves if move != "PASS"]
    try:
        return invariant(k)
    finally:
        kp.settings.allowed_moves = allowed_moves


def _check_pass_moves(k, invariant, max_moves=5):
    """Check that pass moves do not change the invariant and do not add crossings. Return the number of moves."""
    value = _without_pass_moves(invariant, k)
    moves = list(kp.find_pass_moves(k, change="nonincrease"))
    decreasing = list(kp.find_pass_moves(k))
    for move in random.sample(moves, min(max_moves, len(moves))):
        moved = kp.pass_move(k, move)
        assert kp.sanity_check(moved)
        change = _number_of_crossings(moved) - _number_of_crossings(k)
        assert change < 0 if move in decreasing else change == 0
        assert _without_pass_moves(invariant, moved) == value
    return len(moves)


def _randomized(name, moves, number_of_moves=20, **options):
    """Return a random diagram, without changing the allowed moves."""
    allowed_moves = kp.settings.allowed_moves
    kp.settings.allowed_moves = moves
    k = kp.randomize_diagram(name, number_of_moves, 4)
    kp.settings.allowed_moves = allowed_moves
    return k


def _cut(k, arc):
    """Cut an arc, so that two termini are obtained."""
    v = kp.subdivide_arc(k, tuple(arc))
    ep = k.nodes[v][1]
    u = kp.unique_new_node_name(k)
    k.add_vertex(u, degree=1)
    k.set_arc(((u, 0), tuple(ep)))
    del k.nodes[v]._inc[1]


def test_not_allowed_by_default():
    k = kp.knot("culprit")
    assert not list(kp.find_pass_moves(k, change="nonincrease"))
    assert kp.simplify_decreasing(k).number_of_crossings == 10


@pytest.mark.parametrize("name", ["culprit", "goeritz"])
def test_hard_unknots(name):
    kp.settings.add_allowed_move("pass")
    assert kp.simplify_decreasing(kp.knot(name)).number_of_crossings == 0


def test_change():
    kp.settings.add_allowed_move("pass")
    k = kp.knot("8_19")
    assert not list(kp.find_pass_moves(k, "decrease"))
    assert list(kp.find_pass_moves(k, "preserve")) == list(kp.find_pass_moves(k, "nonincrease")) != []
    assert not list(kp.find_pass_moves(k, "increase"))
    with pytest.raises(ValueError):
        list(kp.find_pass_moves(k, "wrong"))


def test_framed_knots_and_links():
    kp.settings.add_allowed_move("pass")
    count = 0
    for k in (kp.knot("0_1"), kp.knot("4_1"), kp.knot("5_2"), kp.links(4)[0], kp.links(5)[0]):
        for _ in range(3):
            k_ = _randomized(k, "r1,r2,r3")
            k_.framing = 0
            count += _check_pass_moves(k_, lambda d: kp.bracket(d, normalize=False))
    assert count > 30


def test_oriented():
    kp.settings.add_allowed_move("pass")
    k = _randomized(kp.links(5)[0], "r1,r2,r3")
    for oriented in kp.orientations(k):
        assert _check_pass_moves(oriented, kp.homflypt)


@pytest.mark.parametrize("moves", ["r1,r2,r3,r4,r5,pass", "r1,r2,r3,r4,pass", "r1,r2,r3,r5,pass", "r1,r2,r3,pass"])
def test_framed_graphs(moves):
    kp.settings.allowed_moves = moves
    count = 0
    for k in (kp.theta("T0_1"), kp.theta("T3_1"), kp.handcuff("H0_1"), kp.handcuff("H2_1")):  # handcuffs have loops
        for _ in range(3):
            k_ = _randomized(k, "r1,r2,r3,r4,r5")
            k_.framing = 0
            count += _check_pass_moves(k_, lambda d: kp.yamada(d, normalize=False))
    assert count > 20


def test_turning_the_end_needs_r5():
    k = kp.reidemeister_5_twist(kp.theta("T0_1"), kp.choose_reidemeister_5_twist(kp.theta("T0_1")))
    kp.settings.allowed_moves = "pass,r4"
    assert not list(kp.find_pass_moves(k))
    kp.settings.allowed_moves = "pass,r4,r5"
    assert kp.pass_move(k, kp.choose_pass_move(k)).number_of_crossings == 0


def test_termini_are_not_crossed():
    """A minimal diagram of a knotoid. It would be trivial if strands could be moved across the termini."""
    k = kp.from_knotpy_notation("a=V(b0) b=X(a0 c3 d0 c0) c=X(b3 e0 e3 b1) d=X(b2 e2 e1 f0) e=X(c1 d2 d1 c2) f=V(d3)")
    assert kp.simplify_decreasing(k).number_of_crossings < 4  # R4 is allowed
    for moves in ("r1,r2,r3,pass", "r1,r2,r3,r5,pass", "pass,r4"):
        kp.settings.allowed_moves = moves
        assert not list(kp.find_pass_moves(k))


def test_knotoids_and_linkoids():
    """The class in the skein module changes if a strand is moved across a terminus."""
    def skein(k):
        allowed_moves, kp.settings.allowed_moves = kp.settings.allowed_moves, "r1,r2,r3"
        module = {state: coefficient.expand() for coefficient, state in kp.kauffman_bracket_skein_module(k)}
        kp.settings.allowed_moves = allowed_moves
        return module

    kp.settings.add_allowed_move("pass")  # R4 is allowed, but termini are never crossed
    count = 0
    for i in range(60):
        k = kp.knot(("6_2", "7_6", "8_18", "8_19")[i % 4])
        k = kp.mirror(k, crossings=[c for c in k.crossings if random.random() < 0.5], inplace=False)
        k.name = None
        for arc in random.sample(sorted(k.arcs, key=str), 1 + i % 3):
            _cut(k, arc)
        count += _check_pass_moves(k, skein)
    assert count > 50


def test_virtual():
    kp.settings.add_allowed_move("pass")
    count = 0
    for name in ("3_1", "4_1", "5_2", "6_2"):
        k = kp.knot(name)
        k.convert_node("a", kp.VirtualCrossing)
        k.name = None
        for _ in range(4):
            k_ = _randomized(k, "r1,r2,r3")
            k_.framing = 0
            count += _check_pass_moves(k_, lambda d: kp.bracket(d, normalize=False))
    assert count > 30


def test_vertices_are_not_crossed():
    """A loop of the arc around a vertex can be removed only if the strand can be moved across the vertex."""
    k = kp.from_knotpy_notation("a=V(e0 f0 f3) b=V(e2 e1 f2) e=X(a0 b1 b0 f1) f=X(a1 e3 b2 a2)")
    kp.settings.allowed_moves = "r1,r2,r3,r4,pass"
    assert kp.pass_move(k, kp.choose_pass_move(k)).number_of_crossings == 0
    kp.settings.pass_crossings_only = True
    assert not list(kp.find_pass_moves(k))
    kp.settings.pass_crossings_only = False
    kp.settings.allowed_moves = "r1,r2,r3,pass"
    assert not list(kp.find_pass_moves(k))


def test_simplify_and_settings():
    kp.settings.add_allowed_move("pass")
    k = _randomized(kp.theta("T3_1"), "r1,r2,r3,r4,r5")
    simplified = kp.simplify_decreasing(k)
    assert _without_pass_moves(kp.yamada, simplified) == _without_pass_moves(kp.yamada, k)
    space = kp.crossing_preserving_space(kp.knot("8_19"))
    assert {d.number_of_crossings for d in space} == {8}
    kp.settings.trace_moves = True
    k = kp.knot("culprit")
    assert "PASS" in kp.simplify_decreasing(k).attr["_sequence"]
