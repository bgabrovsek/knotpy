from importlib import import_module

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

import knotpy as kp

draw_module = import_module("knotpy.drawing.draw")

CLASP = "a=V(b0) b=X(a0 c0 c3 d0) c=X(b1 e0 f0 b2) d=V(b3) e=V(c1) f=V(c2)"  # a wide linkoid


@pytest.fixture(autouse=True)
def close_figures():
    plt.close("all")
    yield
    plt.close("all")


@pytest.fixture
def drawn(monkeypatch):
    """Record the diagram, the layout, and the gap of each drawing."""
    calls = []
    original = draw_module.draw_from_layout

    def record(k, layout, ax=None, **options):
        original(k, layout, ax=ax, **options)
        calls.append((k, layout, ax, options["gap"]))

    monkeypatch.setattr(draw_module, "draw_from_layout", record)
    return calls


def in_arc_widths(length, ax, arc_width):
    ax.figure.canvas.draw()
    x0, x1 = ax.get_xlim()
    return length * ax.get_window_extent().width / (x1 - x0) * 72 / ax.figure.dpi / arc_width


@pytest.mark.parametrize("layout", ["circle_packing", "relaxed"])
@pytest.mark.parametrize("several, arc_width", [(True, 2), (False, 4)])
def test_gaps_of_a_wide_diagram_are_visible(drawn, layout, several, arc_width):
    k = kp.from_knotpy_notation(CLASP)
    kp.draw([k] * 6 if several else k, layout=layout)
    _, _, ax, gaps = drawn[0]
    assert len(gaps) == 4
    assert min(in_arc_widths(gap, ax, arc_width) for gap in gaps.values()) > 2


def test_rest_of_the_gap_is_cut_off_from_the_arc(drawn):
    k = kp.from_knotpy_notation(CLASP)
    kp.draw([k] * 6)
    kp.draw([k] * 6, gap=0.15)
    (k_wide, wide, _, gaps), (_, exact, _, _) = drawn[0], drawn[6]
    cut = [ep for ep, gap in gaps.items() if gap > exact[ep].length()]
    assert cut
    for ep in cut:
        assert wide[k_wide.arcs[ep]].length() < exact[k_wide.arcs[ep]].length()


def test_given_gap_is_exact(drawn):
    kp.draw([kp.from_knotpy_notation(CLASP)] * 2, gap=0.15)
    kp.draw(kp.from_knotpy_notation(CLASP), gap=0)
    assert [gap for *_, gap in drawn] == [0.15, 0.15, 0]


def test_large_enough_gaps_do_not_change(drawn):
    kp.draw(kp.from_knotpy_notation("a=V(b0) b=X(a0 c0 c3 c1) c=X(b1 b3 d0 b2) d=V(c2)"), arc_width=1)
    assert set(drawn[0][-1].values()) == {0.1}


@pytest.mark.parametrize("layout", ["circle_packing", "relaxed"])
def test_short_strands_stay_visible(drawn, layout):
    kp.draw([kp.knot("12a_300")], layout=layout)
    k, elements, _, gaps = drawn[0]
    for ep, gap in gaps.items():
        strand = sum(elements[key].length() for key in (k.arcs[ep], *k.arcs[ep]))
        assert gap == 0.15 or gap < strand / 3


def test_gaps_in_orthogonal_layout_are_equal(drawn):
    kp.draw([kp.knot("12a_300")], layout="orthogonal")
    k, elements, _, gap = drawn[0]
    assert gap > 0.15
    lengths = [min(gap, elements[ep].length()) for crossing in k.crossings for ep in k.endpoints[crossing][::2]]
    assert max(lengths) == pytest.approx(min(lengths))


def test_unknots_and_vertices(drawn):
    kp.draw([kp.from_knotpy_notation("a=V(b0) b=V(a0)"), kp.knot("0_1"), kp.PlanarDiagram()])
    assert len(drawn) == 3
