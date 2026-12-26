"""Tests for bugs fixed in knotpy.utils."""

import cmath
import math
import random

import pytest
import sympy as sp

from knotpy.utils.circlepack import circle_pack, invert_around
from knotpy.utils.dict_utils import IdentityDict, LazyDict, compare_dicts
from knotpy.utils.disjoint_union_set import SymmetryDSU
from knotpy.utils.geometry import (
    Circle, CircularArc, Line, PolySegment, Segment, arc_from_circle_and_points, bisect, bounding_box, middle,
    orient_arc, tangent_line
)
from knotpy.utils.laurent import laurent_to_tuples, normalize_symmetric
from knotpy.utils.module import Module
from knotpy.utils.parsing import parse_arc, parse_spaced_rows
from knotpy.utils.progressbar import ProgressBar
from knotpy.utils.set_utils import LeveledSet
from knotpy.utils.string_utils import multi_replace


def _random_point(rng):
    return complex(rng.uniform(-3, 3), rng.uniform(-3, 3))


# geometry

def test_line_length():
    assert Line(0j, 1 + 0j).length() == float("inf")


def test_line_intersection_with_unsupported_type():
    with pytest.raises(TypeError):
        Line(0j, 1 + 0j) * 5


def test_negative_segment_is_segment():
    s = -Segment(0j, 1 + 0j)
    assert isinstance(s, Segment) and (s.A, s.B) == (1 + 0j, 0j)


def test_shorten_segment_inplace():
    s = Segment(0j, 10 + 0j)
    s.shorten(1, "B", inplace=True)
    assert (s.A, s.B) == (0j, 9 + 0j)


def test_orient_arc_with_both_points():
    for g in (Segment(0j, 1 + 0j), CircularArc(0j, 1, 0, 1)):
        for start, end in ((g.A, g.B), (g.B, g.A)):
            oriented = orient_arc(g, start_point=start, end_point=end)
            assert abs(oriented.A - start) < 1e-9
            assert abs(oriented.B - end) < 1e-9


def test_nested_and_concentric_circles_do_not_intersect():
    assert Circle(0j, 1) * Circle(0.1j, 5) == []
    assert Circle(0j, 1) * Circle(0j, 2) == []
    assert Circle(0j, 1) * Circle(0j, 1) == []


def test_tangent_circles_and_lines_intersect_in_one_point():
    rng = random.Random(1)
    for _ in range(200):
        c = Circle(_random_point(rng), rng.uniform(1, 2))
        direction = cmath.exp(1j * rng.uniform(0, 6))
        point = c.center + c.radius * direction
        r = rng.uniform(0.1, 0.9)
        inner = Circle(c.center + (c.radius - r) * direction, r)
        outer = Circle(c.center + (c.radius + r) * direction, r)
        for other in (inner, outer, tangent_line(c, point)):
            intersection = c * other
            assert len(intersection) == 1
            assert abs(intersection[0] - point) < 1e-6


def test_arc_contains_its_endpoints():
    rng = random.Random(1)
    for _ in range(200):
        arc = CircularArc(_random_point(rng), rng.uniform(0.1, 3), rng.uniform(0, 7), rng.uniform(0, 7))
        assert arc.A in arc and arc.B in arc


def test_arc_from_points_not_on_circle():
    with pytest.raises(ValueError):
        arc_from_circle_and_points(Circle(0j, 1), 1 + 0j, 5j)


def test_middle_and_bisect_of_long_arc():
    arc = CircularArc(0j, 1, 0, 1.5 * math.pi)
    assert abs(middle(arc) - cmath.exp(0.75j * math.pi)) < 1e-9
    for half in bisect(arc):
        assert abs(half.angle() - 0.75 * math.pi) < 1e-9


def test_bounding_box():
    assert bounding_box(PolySegment([0j, 1 + 1j])) == (0j, 1 + 1j)
    assert bounding_box([1, 2j]) == (0j, 1 + 2j)
    # None (an invisible arc) does not add the origin to the box
    assert bounding_box([None, Segment(5 + 5j, 6 + 6j)]) == (5 + 5j, 6 + 6j)


def test_sample_degenerate_polysegment():
    assert PolySegment([1j, 1j]).sample(3) == [1j, 1j, 1j]


# circle packing

def test_invert_around_with_small_circles():
    packing = circle_pack({"A": ["B", "C", "D"]}, {"B": 1.0, "C": 1.0, "D": 1.0})
    inverted = invert_around(packing, "B", smallCircles=["C", "D"])
    z, r = inverted["B"]
    assert all(abs(w - z) + s <= r + 1e-9 for w, s in inverted.values())


# dictionaries

def test_compare_dicts_with_frozensets():
    d1, d2 = {"s": frozenset({1})}, {"s": frozenset({2})}
    assert compare_dicts(d1, d2) == -1
    assert compare_dicts(d2, d1) == 1


def test_identity_dict_copy():
    assert IdentityDict().copy() == {}


def test_lazy_dict_before_loading():
    def lazy():
        return LazyDict(lambda: {"a": "1", "b": "2"}, int)

    assert lazy() == {"a": 1, "b": 2}
    assert not lazy() != {"a": 1, "b": 2}
    assert lazy() == lazy()
    assert lazy().pop("a") == 1
    assert lazy().pop("c", None) is None
    d = lazy()
    del d["a"]
    assert d == {"b": 2}


def test_lazy_dict_does_not_evaluate_assigned_values():
    d = LazyDict(lambda: {"a": 1}, lambda value: value * 10)
    d["b"] = 1
    assert d["b"] == 1
    assert d["a"] == 10


# disjoint set union

def test_symmetry_dsu():
    s = SymmetryDSU(iterable="abcde")
    s.relate("a", "b", "mirror")
    s.relate("c", "d", "mirror")
    s.relate("d", "e", "flip")
    assert sorted(map(sorted, s.orbit_items("a"))) == [["a"], ["b"]]
    assert sorted(map(sorted, s.orbit_items("c"))) == [["c"], ["d"], ["e"]]
    assert sorted(map(sorted, s.orbit_items("c", allowed=["mirror"]))) == [["c"], ["d"]]
    assert s.orbit_items("x") == []

    s.union("a", "c")
    assert sorted(map(sorted, s.orbit_items("b", allowed=["mirror"]))) == [["a", "c"], ["b"], ["d"]]

    s.collapse("mirror")
    assert sorted(map(sorted, s.classes())) == [["a", "b", "c", "d"], ["e"]]
    assert [sym for *_, sym in s.edges()] == ["flip"]


# Laurent polynomials

def test_normalize_symmetric():
    t = sp.Symbol("t")
    # antisymmetric polynomials (previously 0), odd span (previously wrong)
    assert normalize_symmetric(1 - t**2, t) == t - 1/t
    assert normalize_symmetric(t - 1, t) == sp.sqrt(t) - 1/sp.sqrt(t)
    # omitted variable
    assert normalize_symmetric(-t**3 + t**2 - t) == t - 1 + 1/t
    assert normalize_symmetric(sp.Integer(-1)) == 1
    with pytest.raises(ValueError):
        normalize_symmetric(t + sp.Symbol("x"))


def test_laurent_to_tuples_collects_terms():
    a, b, x = sp.symbols("a b x")
    assert laurent_to_tuples(a*x + b*x, x) == ([((1,), a + b)], (x,))


# Module

def test_module_nested_iteration():
    m = Module(1, "a") + Module(2, "b")
    assert len([(t1, t2) for t1 in m for t2 in m]) == 4


def test_zero_minus_module():
    m = Module(1, "a")
    assert 0 - m == -m


# parsing and strings

def test_parse_arc_rejects_garbage():
    assert parse_arc(" a12  b003 ") == (("a", 12), ("b", 3))
    for arc in ("xa1b5", "a1??b5", "a1b5c", "a1"):
        with pytest.raises(ValueError):
            parse_arc(arc)


def test_parse_spaced_rows_with_one_row():
    assert parse_spaced_rows("1 2 3") == [[1, 2, 3]]
    assert parse_spaced_rows("1 2 3; 4 5 -6") == [[1, 2, 3], [4, 5, -6]]
    assert parse_spaced_rows(" ") == []


def test_multi_replace():
    assert multi_replace("AAAABC", ("AA", "a"), {"B": "b"}, ("C", "c")) == "aabc"
    # replacements that never stabilize (previously an endless loop)
    for replacements in ([("a", "b"), ("b", "ca")], [("a", "aa")], [("a", "b"), ("b", "c"), ("c", "ab")]):
        with pytest.raises(ValueError):
            multi_replace("a" * 10, *replacements)


# leveled sets and progress bar

def test_leveled_set_add_after_removing_all_levels():
    ls = LeveledSet()
    ls.remove_empty_levels()
    ls.add(1)
    assert ls.level_sizes() == (1,)


def test_progress_bar_loop_with_shared_counter(capsys):
    class Counter:
        value = 0

    counter = Counter()
    assert list(ProgressBar(range(5), shared_counter=counter)) == [0, 1, 2, 3, 4]
    assert counter.value == 5
    assert "5/5" in capsys.readouterr().out


def test_progress_bar_tick(capsys):
    pb = ProgressBar(total=3)
    pb.set_comment("text")
    for _ in range(3):
        pb.tick()
    pb.refresh()
    out = capsys.readouterr().out
    assert "3/3" in out and "(text)" in out


if __name__ == "__main__":
    pytest.main([__file__])
