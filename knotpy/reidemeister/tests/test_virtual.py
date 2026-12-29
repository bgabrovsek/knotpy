"""Tests of Reidemeister moves with virtual crossings."""

import random

import pytest

import knotpy as kp
from knotpy.reidemeister._utils import _remove_crossing
from knotpy.reidemeister.detour import detour_find_reidemeister_2_pokes_n_gon
from knotpy.reidemeister.reidemeister_3 import _is_movable_triangle


@pytest.fixture(autouse=True)
def default_settings():
    kp.settings.load({})
    yield
    kp.settings.load({})


def _virtual(k, *nodes):
    k = k.copy()
    k.convert_nodes(nodes, kp.VirtualCrossing)
    k.name = None
    return k


def _triangle(*virtual):
    """Return the diagram 8_19 and the nodes of a triangle, where the crossings at the given corners are virtual."""
    k = kp.knot("8_19")
    face = kp.choose_reidemeister_3_triangle(k)
    nodes = [ep.node for ep in face]
    return _virtual(k, *(nodes[i] for i in virtual)), set(nodes)


def _is_triangle_found(k, nodes):
    return any({ep.node for ep in face} == nodes for face in kp.find_reidemeister_3_triangle(k))


def test_r1_virtual():
    k = _virtual(kp.knot("3_1"), "a")
    k.framing = 0
    kink = kp.reidemeister_1_add_kink(k, (("b", 0), kp.VirtualCrossing))
    assert kp.sanity_check(kink)
    assert (kink.number_of_crossings, kink.number_of_virtual_crossings, kink.framing) == (2, 2, 0)
    ep = kp.choose_reidemeister_1_remove_kink(kink)
    assert ep.node in kink.virtual_crossings
    unkinked = kp.reidemeister_1_remove_kink(kink, ep)
    assert unkinked.framing == 0
    assert kp.canonical(unkinked) == kp.canonical(k)


def test_r2_virtual():
    k = _virtual(kp.knot("4_1"), "a")
    for location in kp.find_reidemeister_2_poke(k):
        if len(location) == 2:
            continue
        poke = kp.reidemeister_2_poke(k, location)
        assert kp.sanity_check(poke)
        assert (poke.number_of_crossings, poke.number_of_virtual_crossings) == (3, 3)
        assert any(
            kp.canonical(kp.reidemeister_2_unpoke(poke, face)) == kp.canonical(k)
            for face in kp.find_reidemeister_2_unpoke(poke)
        )


def test_r2_needs_two_crossings_of_the_same_type():
    hopf = kp.link("L2a_1")
    assert not list(kp.find_reidemeister_2_unpoke(_virtual(hopf, "a")))
    assert len(list(kp.find_reidemeister_2_unpoke(_virtual(hopf, "a", "b")))) == 4


def test_r2_one_virtual_crossing():
    """The outer face of the figure-eight curve has length 2, but there is only one crossing."""
    k = kp.reidemeister_1_add_kink(kp.unknot(), (("a", 0), kp.VirtualCrossing))
    kp.remove_bivalent_vertices(k)
    assert len(k) == 1
    assert not list(kp.find_reidemeister_2_unpoke(k))
    assert kp.is_unknot(kp.simplify_decreasing(k))


@pytest.mark.parametrize("virtual, allowed", (
    ((), True), ((0,), False), ((1,), False), ((2,), False),
    ((0, 1), True), ((0, 2), True), ((1, 2), True), ((0, 1, 2), True),
))
def test_r3_number_of_virtual_crossings(virtual, allowed):
    k, nodes = _triangle(*virtual)
    assert _is_triangle_found(k, nodes) == allowed


def test_r3_alternating_triangle():
    k = kp.knot("3_1")
    assert not list(kp.find_reidemeister_3_triangle(k))
    assert len(list(kp.find_reidemeister_3_triangle(_virtual(k, "a")))) == 0
    assert len(list(kp.find_reidemeister_3_triangle(_virtual(k, "a", "b")))) == 2


def test_virtual_moves_only_in_virtual_diagrams():
    for k in (kp.knot("4_1"), kp.theta("t3_1")):
        assert not any(d.virtual_crossings for d in kp.all_reidemeister_moves(k))


def test_detours_give_r3_moves():
    k = kp.knot("7_6")
    for virtual in ("a", "ab", "ace", "bcdf"):
        v = _virtual(k, *virtual)
        for location in detour_find_reidemeister_2_pokes_n_gon(v):
            poke = kp.reidemeister_2_poke(v, location)
            new = set(poke.nodes) - set(v.nodes)
            assert any(
                len(face) == 3 and len(new & {ep.node for ep in face}) == 1 and _is_movable_triangle(poke, face)
                for face in poke.faces
            )


def test_moves_preserve_jones():
    random.seed(1)
    for name, virtual in (("3_1", "a"), ("4_1", "a"), ("5_2", "ac"), ("6_2", "bd")):
        k = _virtual(kp.knot(name), *virtual)
        polynomial = kp.jones(k)
        for _ in range(8):
            moved = kp.randomize_diagram(k, number_of_moves=6, max_crossings_increase=3)
            assert kp.sanity_check(moved)
            assert kp.jones(moved) == polynomial


def test_only_virtual_crossings_is_trivial():
    for name in ("3_1", "6_3", "8_18"):
        k = kp.knot(name)
        assert kp.is_unknot(kp.simplify(_virtual(k, *k.nodes)))


def test_virtual_trefoil():
    k = _virtual(kp.knot("3_1"), "a")
    s = kp.simplify(k, depth=2)
    assert (s.number_of_crossings, s.number_of_virtual_crossings) == (2, 1)
    assert kp.jones(k) not in (1, kp.jones(kp.knot("3_1")))


def test_reduce_virtual():
    k = _virtual(kp.knot("4_1"), "a")
    diagrams = [k, kp.reidemeister_1_add_kink(k, (("b", 0), kp.VirtualCrossing)), _virtual(kp.knot("3_1"), "a")]
    assert sorted(map(len, kp.reduce_equivalent_diagrams(diagrams).values())) == [0, 1]


def test_flypes_without_virtual_tangles():
    kp.settings.allowed_moves = "R1,R2,R3,FLYPE"
    for crossings_only in (True, False):
        kp.settings.flype_crossings_only = crossings_only
        k = _virtual(kp.knot("7_6"), "a")
        for nodes, _ in kp.find_flypes(k):
            assert "a" not in nodes
        polynomial = kp.jones(k)
        assert all(kp.jones(kp.flype(k, place)) == polynomial for place in kp.find_flypes(k))


def _constituent_jones(k):
    """Return the Jones polynomials of the three knots in a (virtual) theta curve, an invariant of the curve."""
    result = []
    for i in range(3):
        g = k.copy()
        v = next(iter(g.vertices))
        path = kp.path_from_endpoint(g, g.endpoints[v, i])
        for node in {ep.node for ep in path} - set(k.vertices):
            _remove_crossing(g, node)  # the edge passes straight through
        g.remove_arc(g.arcs[v, i])
        kp.remove_bivalent_vertices(g)
        result.append(str(kp.jones(g)))
    return sorted(result)


def test_r4_virtual():
    theta = kp.theta("t0_1")
    k = kp.reidemeister_2_poke(theta, (*next(f for f in theta.faces if len(f) == 2), kp.VirtualCrossing))
    assert k.number_of_virtual_crossings == 2
    places = list(kp.find_reidemeister_4_slide(k))
    assert places
    for v, positions in places:
        moved = kp.reidemeister_4_slide(k, (v, positions))
        assert kp.sanity_check(moved)
        assert moved.number_of_crossings == 0
        assert moved.number_of_virtual_crossings == 2 + 3 - 2 * len(positions)
        # only the longest strands are found, the inverse move can use a part of the strand
        assert any(
            kp.canonical(kp.reidemeister_4_slide(moved, (w, strand[i:j]))) == kp.canonical(k)
            for w, strand in kp.find_reidemeister_4_slide(moved)
            for i in range(len(strand)) for j in range(i + 1, len(strand) + 1)
        )


@pytest.mark.parametrize("virtual, allowed", (("", True), ("b", False), ("c", False), ("bc", True)))
def test_r4_needs_crossings_of_the_same_type(virtual, allowed):
    k = kp.from_knotpy_notation("a=V(b0 b3 c0) b=X(a0 c3 d0 a1) c=X(a2 d2 d1 b1) d=V(b2 c2 c1)")
    k = _virtual(k, *virtual)
    assert kp.sanity_check(k)
    assert (("d", [0, 1]) in list(kp.find_reidemeister_4_slide(k))) == allowed
    if allowed:
        moved = kp.reidemeister_4_slide(k, ("d", [0, 1]))
        assert kp.sanity_check(moved)
        assert (moved.number_of_crossings, moved.number_of_virtual_crossings) == ((0, 1) if virtual else (1, 0))


def test_moves_preserve_constituent_knots():
    random.seed(2)
    kp.settings.allowed_moves = "R1,R2,R3,R4,R5"
    for name in ("t3_1", "t4_1", "t5_1", "t5_3"):
        k = kp.theta(name)
        k = _virtual(k, *list(k.crossings)[:2])
        jones = _constituent_jones(k)
        number_of_slides = 0
        for _ in range(12):
            for location in kp.find_reidemeister_4_slide(k):
                k_slide = kp.reidemeister_4_slide(k, location)
                assert kp.sanity_check(k_slide)
                assert _constituent_jones(k_slide) == jones
                number_of_slides += location is not None
            k = kp.random_reidemeister_move(k, allow_increase=len(k) < 9)
            assert _constituent_jones(k) == jones
        assert number_of_slides
        assert _constituent_jones(kp.simplify(k)) == jones


def test_graph_with_only_virtual_crossings():
    """All virtual strands can be moved away, except twists at the vertices, which would be a virtual R5 move."""
    k = kp.theta("t0_1")
    for face_length in (2, 3):
        face = next(f for f in k.faces if len(f) >= face_length)
        k = kp.reidemeister_2_poke(k, (face[0], face[1], kp.VirtualCrossing))
    for place in list(kp.find_reidemeister_4_slide(k)):
        assert kp.canonical(kp.simplify(kp.reidemeister_4_slide(k, place))) == kp.canonical(kp.theta("t0_1"))
