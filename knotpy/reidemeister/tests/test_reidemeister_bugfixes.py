"""Tests for bugs that were fixed when the module ``reidemeister`` was cleaned up."""

import pytest

import knotpy as kp
from knotpy.classes.node import Vertex


@pytest.fixture(autouse=True)
def _restore_settings():
    settings = kp.settings.dump()
    allowed_moves = list(kp.settings.allowed_moves)
    yield
    kp.settings.load({**settings, "allowed_moves": allowed_moves})


def _color_edges(k):
    """Color each edge with its own color."""
    k = k.copy()
    for i, edge in enumerate(kp.edges(k)):
        for ep in edge:
            ep.attr["color"] = i
    return k


def _are_edges_colored(k):
    return all(len({ep.attr["color"] for ep in edge}) == 1 for edge in kp.edges(k))


def _trefoil_with_two_vertices():
    """Trefoil where two crossings are replaced by 4-valent vertices."""
    k = kp.knot("3_1").copy()
    for node in ("a", "b"):
        k.convert_node(node, Vertex)
    return k


# single moves


def test_random_kink_on_empty_diagram():
    k = kp.PlanarDiagram()
    assert kp.choose_reidemeister_1_add_kink(k, random=True) is None
    assert kp.choose_reidemeister_2_poke(k, random=True) is None
    assert kp.random_reidemeister_move(k) is None
    assert len(kp.randomize_diagram(k)) == 0


def test_r3_does_not_change_attributes():
    k = kp.from_knotpy_notation("a=X(b0 c3 c2 b1) b=X(a0 a3 c1 c0) c=X(b3 b2 a2 a1)")
    k = next(m for m in kp.r2_poke_generator(k) if kp.choose_reidemeister_3_triangle(m))
    k3 = kp.reidemeister_3(k, kp.choose_reidemeister_3_triangle(k))
    assert not any(k3.nodes[node].attr for node in k3.nodes)
    assert kp.canonical(k) in {kp.canonical(m) for m in kp.r3_generator(k3)}  # the move can be undone


def test_all_r3_moves_are_found():
    """In the old version, triangles between three crossings that already took part in R3 moves were skipped."""
    k = kp.from_pd_notation(
        "[20,15,3,16],[6,4,7,3],[14,6,15,22],[23,13,4,14],[1,13,2,12],[1,8,0,7],[9,0,8,19],[16,9,17,10],[10,17,11,18],"
        "[19,12,18,11],[20,5,21,22],[2,23,21,5]"
    )
    space = kp.crossing_preserving_space(k)
    assert {kp.canonical(m) for m in kp.reidemeister_preserving_moves_generator(space)} <= space
    assert len(space) == 32


@pytest.mark.parametrize("name", ["t3_1", "t4_1", "h2_1"])
def test_moves_on_oriented_graphs(name):
    k = kp.orient(kp.PlanarDiagram(name))
    unoriented = kp.PlanarDiagram(name)
    for generator in (kp.r4_generator, kp.r5_twist_generator):
        moved = list(generator(k))
        assert moved and all(kp.sanity_check(m) for m in moved)
        assert {kp.canonical(kp.unorient(m)) for m in moved} == {kp.canonical(m) for m in generator(unoriented)}
        # the edges keep their orientation
        assert all(len(kp.edges(m)) == len(kp.edges(k)) for m in moved)
    for m in kp.r5_twist_generator(k):
        assert kp.canonical(k) in {kp.canonical(u) for u in kp.r5_untwist_generator(m)}


@pytest.mark.parametrize("name", ["t3_1", "t5_2", "h2_1"])
def test_moves_keep_colors_of_edges(name):
    k = _color_edges(kp.PlanarDiagram(name))
    for m in kp.reidemeister_moves_generator(k):
        assert _are_edges_colored(m)
    for m in kp.r5_twist_generator(k):
        assert all(_are_edges_colored(u) for u in kp.r5_untwist_generator(m))


@pytest.mark.parametrize(
    "change, condition",
    [
        ("increasing", lambda n: n > 0),
        ("decreasing", lambda n: n < 0),
        ("preserve", lambda n: n == 0),
        ("nonincreasing", lambda n: n <= 0),
        ("nondecreasing", lambda n: n >= 0),
    ],
)
def test_r4_change(change, condition):
    for k in [kp.PlanarDiagram("t4_1"), *kp.r4_generator(kp.PlanarDiagram("t4_1"))]:
        moved = list(kp.r4_generator(k))
        expected = [m for m in moved if condition(len(m) - len(k))]
        assert list(kp.r4_generator(k, change=change)) == expected


def test_r4_increasing_moves_are_detour_and_increasing_moves():
    k = kp.PlanarDiagram("t4_1")
    slides = {kp.canonical(m) for m in kp.r4_generator(k, change="increase")}
    assert slides
    assert slides <= {kp.canonical(m) for m in kp.reidemeister_increasing_moves_generator(k)}
    assert slides <= kp.detour_space(k)


def test_detour_pokes_create_triangles():
    for name in ("4_1", "5_2", "6_2", "8_19"):
        k = kp.knot(name)
        triangles = {frozenset(map(tuple, face)) for face in kp.find_reidemeister_3_triangle(k)}
        for location in kp.detour_find_reidemeister_2_pokes_n_gon(k):
            poked = kp.reidemeister_2_poke(k, location)
            assert {frozenset(map(tuple, face)) for face in kp.find_reidemeister_3_triangle(poked)} - triangles


def test_flype_of_oriented_diagrams():
    kp.settings.allowed_moves = "R1,R2,R3,R4,R5,FLYPE"
    count = 0
    for name in ("6_2", "7_6", "7_7"):
        k = kp.canonical(kp.orient(kp.knot(name)))
        homflypt = kp.homflypt(k)
        for m in kp.flype_generator(k):
            assert kp.sanity_check(m)
            assert kp.homflypt(m) == homflypt
            count += 1
    assert count


def test_find_flypes_of_graphs():
    kp.settings.allowed_moves = "R1,R2,R3,R4,R5,FLYPE"
    for name in ("t5_2", "t6_2", "h2_1", "t4_1"):
        k = kp.PlanarDiagram(name)
        yamada = kp.yamada(k)
        for m in kp.flype_generator(k):
            assert kp.sanity_check(m) and kp.yamada(m) == yamada


# simplification


def test_simplify_does_not_change_the_diagram():
    k = kp.reidemeister_1_add_kink(kp.knot("3_1"), (("a", 0), 1))
    original = k.copy()
    assert len(kp.simplify(k)) == 3
    assert k == original


def test_non_increasing_space_does_not_change_the_diagrams():
    k = kp.canonical(kp.reidemeister_1_add_kink(kp.knot("3_1"), (("a", 0), 1)))
    original = k.copy()
    kp.crossing_non_increasing_space(k, greediness=1, assume_canonical=True)
    assert k == original


def test_simplify_keeps_orientation_framing_and_name():
    k = kp.knot("+3_1")
    k = kp.reidemeister_1_add_kink(k, (("a", 0), 1))
    s = kp.simplify(k)
    assert s.is_oriented() and s.name == "+3_1"
    assert s == kp.canonical(kp.knot("+3_1"))

    kp.settings.framed = True
    k = kp.knot("3_1").copy()
    k.framing = 3
    assert kp.simplify(kp.reidemeister_1_add_kink(k, (("a", 0), 1))).framing == 3


def test_simplify_keeps_colors():
    k = _color_edges(kp.PlanarDiagram("t3_1"))
    s = kp.simplify(kp.reidemeister_2_poke(k, kp.choose_reidemeister_2_poke(k)))
    assert _are_edges_colored(s) and {ep.attr["color"] for ep in s.endpoints} == {0, 1, 2}
    s = kp.simplify(k, keep_attributes=False)
    assert not any(ep.attr for ep in s.endpoints)
    assert k.arcs and all("color" in ep.attr for ep in k.endpoints)


def test_simplify_keeps_node_types():
    k = _trefoil_with_two_vertices()
    s = kp.simplify(k)
    assert s.number_of_vertices == 2

    k = kp.knot("3_1").copy()
    k.convert_node("a", kp.VirtualCrossing)
    assert kp.simplify(k).number_of_virtual_crossings == 1


@pytest.mark.parametrize("flype", [False, True])
def test_simplify_does_not_change_the_settings(flype):
    allowed_moves = set(kp.settings.allowed_moves)
    assert "FLYPE" not in allowed_moves
    kp.simplify(kp.knot("4_1"), flype=flype)
    kp.reduce_equivalent_diagrams([kp.knot("3_1"), kp.knot("4_1")], depth=0, flype=flype)
    assert set(kp.settings.allowed_moves) == allowed_moves


def test_flype_option_makes_flypes():
    k = kp.knot("8_6")
    kp.settings.allowed_moves = "R1,R2,R3,FLYPE"
    flyped = next(kp.flype_generator(k))
    kp.settings.allowed_moves = "R1,R2,R3"
    assert len(kp.reduce_equivalent_diagrams([k, flyped], depth=0)) == 2
    assert len(kp.reduce_equivalent_diagrams([k, flyped], depth=0, flype=True)) == 1


def test_reduce_distinguishes_orientations_and_framings():
    links = [kp.orient(kp.link("L2a_1")), kp.reverse(kp.orient(kp.link("L2a_1")))]
    signs = kp.orientations(kp.link("L2a_1"), up_to_reversal=True)
    assert len(signs) == 2 and kp.homflypt(signs[0]) != kp.homflypt(signs[1])
    assert len(kp.reduce_equivalent_diagrams(signs, depth=0)) == 2
    assert len(kp.reduce_equivalent_diagrams(links, depth=0)) == 1

    framed = []
    for framing in (0, 1):
        k = kp.knot("3_1").copy()
        k.framing = framing
        framed.append(k)
    assert len(kp.reduce_equivalent_diagrams(framed, depth=0)) == 2


def test_reduce_does_not_lose_diagrams():
    for name in ("3_1", "t3_1"):
        k = kp.PlanarDiagram(name)
        kinked = next(kp.r1_add_kink_generator(k))
        for poked in list(kp.r2_poke_generator(k))[:5]:
            groups = kp.reduce_equivalent_diagrams([kinked, poked], depth=0)
            assert groups == {min(kinked, poked): {max(kinked, poked)}}


def test_depth_of_crossing_preserving_space():
    k = kp.from_knotpy_notation(
        "a=X(c0 b0 b3 e0) b=X(a1 c3 f0 a2) c=X(a0 e3 d3 b1) d=X(e2 g0 f1 c2) e=X(a3 g1 d0 c1) f=X(b2 d2 g3 g2) "
        "g=X(d1 e1 f3 f2)"
    )
    one_move = {kp.canonical(k)} | {kp.canonical(m) for m in kp.reidemeister_preserving_moves_generator(k)}
    assert len(one_move) > 1
    assert kp.crossing_preserving_space(k, depth=0) == {kp.canonical(k)}
    assert kp.crossing_preserving_space(k, depth=1) == one_move


def test_isolate_bonds_keeps_colors():
    k = _color_edges(kp.PlanarDiagram("t4_1"))
    isolated = kp.isolate_bonds(k, bond_color=0)
    assert kp.sanity_check(isolated) and _are_edges_colored(isolated)
    assert kp.yamada(isolated) == kp.yamada(kp.PlanarDiagram("t4_1"))
