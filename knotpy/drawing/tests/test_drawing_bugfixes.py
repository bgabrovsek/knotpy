"""Tests of fixed bugs in the drawing module."""

import os
import subprocess
import sys
from pathlib import Path

import matplotlib
import pytest

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Arc

import knotpy as kp
from knotpy.classes.endpoint import IngoingEndpoint
from knotpy.drawing._support import _add_support_arcs, _visible
from knotpy.drawing.alignment import canonically_rotate_circles
from knotpy.drawing.draw_tangle import TangleProduct, TangleSum, crossings, draw as draw_tangle, draw_smooth, integral
from knotpy.drawing.dynamic_network import Network, animate_simulation, simulation
from knotpy.drawing.dynamic_simulation import init_network
from knotpy.utils.geometry import Circle as GeometricCircle, bounding_box

# a knotoid that needs support arcs
KNOTOID = "a=V(b0) b=X(a0 c3 d0 c0) c=X(b3 e0 e3 b1) d=X(b2 f0 g0 h3) e=X(c1 f2 f1 c2) " \
          "f=X(d1 e2 e1 i0) g=X(d2 h2 j3 j2) h=X(j1 j0 g1 d3) i=V(f3) j=X(h1 h0 g3 g2)"


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def _draw(k, **kwargs):
    """Draw the diagram on new axes and return the axes."""
    if isinstance(k, str):
        k = kp.from_knotpy_notation(k)
    _, ax = plt.subplots()
    kp.draw(k, ax=ax, **kwargs)
    return ax


def _arrows(ax):
    return [line for line in ax.lines if line.get_zorder() == 5]


def _vertices(ax):
    return [line for line in ax.lines if line.get_marker() == "o"]


def _texts(ax):
    return sorted(text.get_text() for text in ax.texts)


# Diagrams that could not be drawn


@pytest.mark.parametrize("notation, number_of_arrows", [
    ("a=V(b0 b2 b1) b=V(a0 a2 a1)", 3),  # straight arcs
    ("a=V(b0) b=V(a0)", 1),
    ("a=V(b0) b=X(a0 c0 c3 d0) c=X(b1 d2 d1 b2) d=X(b3 c2 c1 e0) e=V(d3)", 5),  # no room at the leaves
])
def test_oriented_graphs(notation, number_of_arrows):
    ax = _draw(kp.orient(kp.from_knotpy_notation(notation)))
    assert len(_arrows(ax)) == number_of_arrows


def test_oriented_diagrams_with_support_arcs():
    _draw(kp.orient(kp.handcuff("h0_1")))
    _draw(kp.orient(kp.from_knotpy_notation(KNOTOID)))


@pytest.mark.parametrize("notation", [
    "a=V(b0) b=V(a0 c0) c=V(b1 d0) d=V(c1)",  # path
    "a=V(b0 c0 d0) b=V(a0 c1) c=V(a1 b1) d=V(a2 e0) e=V(d1)",  # two consecutive arcs that end with a leaf
    "a=V(b0 b2 c0) b=V(a0 d0 a1) c=V(a2 e0) d=V(b1) e=V(c1 f0 g0) f=V(e1) g=V(e2)",  # tree on a theta curve
    "a=V(b0 a2 a1) b=V(a0)",  # loop and a leaf at the same vertex
    "a=V(b0 c0 c1) b=V(a0 d0 d1) c=V(a1 a2) d=V(b1 b2)",
    "a=V()",
])
def test_trees_and_bridges(notation):
    ax = _draw(notation)
    assert len(_vertices(ax)) == len(kp.from_knotpy_notation(notation))
    _draw(kp.orient(kp.from_knotpy_notation(notation)))


def test_empty_diagram():
    ax = _draw(kp.PlanarDiagram(), title=False)
    assert not ax.patches and not ax.lines


def test_layout_of_unsuitable_diagram():
    with pytest.raises(ValueError, match="cut-vertices"):
        kp.layout_circle_packing(kp.from_knotpy_notation(KNOTOID))


def test_layout_does_not_change_the_diagram():
    k = kp.knot("0_1")
    kp.layout_circle_packing(k)
    assert not any(inst.attr for inst in k.nodes.values())


# Wrong drawings


def test_leaf_on_vertex_is_not_drawn_over_an_arc():
    k = kp.from_knotpy_notation("a=V(b0 c0) b=V(a0 c1 d0) c=V(a1 b1) d=V(b2)")
    layout = kp.layout_circle_packing(k)
    b = k.endpoints["b"]
    directions = [layout[ep].B - layout["b"] for ep in b]
    for i, z in enumerate(directions):
        for w in directions[:i]:
            assert (z / abs(z) * (w / abs(w)).conjugate()).real < 0.5  # the angle is larger than 60°


@pytest.mark.parametrize("notation", [
    "a=V(b0 b2 b1) b=V(a0 a2 a1)", "a=X(b1 c0 c3 b2) b=X(c1 a0 a3 c2) c=X(a1 b0 b3 a2)",
])
def test_stroke(notation):
    ax = _draw(notation, arc_stroke_width=2, arc_stroke_color="red", arc_color="blue", gap=0)
    strands = [a for a in [*ax.lines, *ax.patches] if isinstance(a, (Line2D, Arc)) and a not in _vertices(ax)]
    wide = [a for a in strands if a.get_linewidth() == 8]
    assert len(strands) == 2 * len(wide)
    for a in wide:
        color = a.get_color() if isinstance(a, Line2D) else a.get_edgecolor()
        assert matplotlib.colors.same_color(color, "red")


def test_gap_at_straight_arcs():
    """The ends of the under-passing segments must not reach into the gap."""
    ax = _draw("a=X(a1 a0 a3 a2)")  # all endpoints of the crossing are segments
    ends = [line.get_solid_capstyle() for line in ax.lines]
    assert ends.count("butt") == 2


def test_labels_do_not_contain_support_nodes():
    k = kp.handcuff("h0_1")
    ax = _draw(k, label_nodes=True, label_endpoints=True, label_arcs=True)
    arcs = [",".join(sorted(map(str, arc))) for arc in k.arcs]
    assert _texts(ax) == sorted([*map(str, k.nodes), *map(str, k.endpoints), *arcs])


def test_title():
    k = kp.knot("3_1")
    assert _draw(k).get_title() == ""
    assert _draw(k, title=True).get_title() == "3_1"
    assert _draw(k, title="trefoil").get_title() == "trefoil"
    k = kp.from_knotpy_notation(KNOTOID)
    assert _draw(k, title=True).get_title() == str(k)  # without support arcs


def test_label_font_family():
    ax = _draw(kp.knot("3_1"), label_nodes=True, label_font_family="monospace")
    assert all(text.get_fontfamily() == ["monospace"] for text in ax.texts)


def test_colormap_is_continuous_at_support_nodes():
    """The color must change by one step on consecutive elements of the unknot with a kink."""
    k = kp.from_knotpy_notation("a=X(a1 a0 a3 a2)")
    values = []

    def cmap(x):
        values.append(x)
        return x, 0, 0, 1

    _draw(k, cmap=cmap)
    assert values.count(0.0) == values.count(1.0) == 3  # one edge, colored for arcs, endpoints, and arrows


def test_closed_arrows():
    ax = _draw(kp.orient(kp.knot("3_1")), arrow_style="closed", arc_color="red")
    arrows = _arrows(ax)
    assert len(arrows) == 6
    assert all(line.get_fillstyle() == "full" for line in arrows)
    assert all(matplotlib.colors.same_color(line.get_markerfacecolor(), "red") for line in arrows)


def test_arrows_have_the_color_of_the_arc():
    k = kp.orient(kp.knot("3_1"))
    for ep in k.endpoints:
        ep.attr["color"] = "green"
    assert all(line.get_color() == "green" for line in _arrows(_draw(k)))
    assert all(line.get_color() == "black" for line in _arrows(_draw(k, arrow_color="black")))


@pytest.mark.parametrize("notation", ["a=V()", "a=V(b0) b=V(a0)", KNOTOID])
def test_vertex_size_is_relative_to_the_arc_width(notation):
    for kwargs, size in [({}, 10), ({"arc_width": 2}, 5), ({"arc_width": 3, "vertex_size": 4}, 12)]:
        vertices = _vertices(_draw(notation, **kwargs))
        assert vertices and all(vertex.get_markersize() == size for vertex in vertices)


def _position(line):
    return complex(line.get_xdata()[0], line.get_ydata()[0])


def _arrow_points(line):
    """Return the ends and the head of the arrow in points, relative to the position of the arrow."""
    vertices = line.get_marker().vertices
    points = vertices * line.get_markersize() * 0.5 / abs(vertices).max()  # the scale used by Matplotlib
    return [complex(x, y) for x, y in points[:3]]


@pytest.mark.parametrize("notation", ["a=V(b0) b=V(a0)", "a=V(b0 b2 b1) b=V(a0 a2 a1)", KNOTOID])
@pytest.mark.parametrize("style", ["open", "closed"])
def test_arrow_size_is_relative_to_the_arc_width(notation, style):
    k = kp.orient(kp.from_knotpy_notation(notation))
    for arc_width in (2, 4):
        arrows = _arrows(_draw(k, arc_width=arc_width, arrow_length=3, arrow_width=5, arrow_style=style))
        assert arrows
        for line in arrows:
            end1, head, end2 = _arrow_points(line)
            assert abs(end1 - end2) == pytest.approx(5 * arc_width)
            assert abs(head - (end1 + end2) / 2) == pytest.approx(3 * arc_width)
            assert line.get_markeredgewidth() == (arc_width if style == "open" else 0)


def test_arrows_are_directed_from_outgoing_to_ingoing_endpoints():
    k = kp.orient(kp.from_knotpy_notation("a=V(b0) b=V(a0)"))
    ax = _draw(k, label_nodes=True)
    nodes = {text.get_text(): complex(*text.get_position()) for text in ax.texts}
    tail, head = sorted("ab", key=lambda node: isinstance(k.endpoint_from_pair((node, 0)), IngoingEndpoint))
    end1, tip, end2 = _arrow_points(_arrows(ax)[0])
    direction = (tip - (end1 + end2) / 2) / (nodes[head] - nodes[tail])
    assert direction.real > 0 and direction.imag == pytest.approx(0)


@pytest.mark.parametrize("k", [kp.knot("8_19"), kp.knot("10_132"), kp.from_knotpy_notation(KNOTOID)])
def test_arrows_are_not_crowded(k):
    ax = _draw(kp.orient(k))
    middles = [_position(line) for line in _arrows(ax)]
    assert 4 <= len(middles) < len(k.arcs)
    assert all(abs(z - w) > 0.4 for i, z in enumerate(middles) for w in middles[:i])
    nodes = [_position(line) for line in _vertices(ax)]
    assert all(abs(z - node) > 0.14 for z in middles for node in nodes)


@pytest.mark.parametrize("k", [kp.link("L6a4"), kp.theta("t5_3"), kp.handcuff("h0_1"), kp.unknot(3)])
def test_each_edge_has_an_arrow(k):
    k = kp.orient(k)
    for i, edge in enumerate(kp.edges(k)):
        for ep in edge:
            k.endpoints[ep].attr["color"] = i
    colors = {line.get_color() for line in _arrows(_draw(k))}
    assert len(colors) == len(kp.edges(k))


def test_unknot_has_no_vertex():
    assert not _vertices(_draw(kp.knot("0_1")))


def test_support_arcs_are_invisible():
    k = kp.from_knotpy_notation(KNOTOID)
    supported = _add_support_arcs(k)
    assert kp.sanity_check(supported)
    assert sum(not _visible(ep) for ep in supported.endpoints) > 0
    assert all(_visible(ep) for ep in k.endpoints)


def test_rotation_without_scikit_learn():
    """The circles are widest in the horizontal direction, sklearn is not needed."""
    circles = {i: GeometricCircle(z, 1) for i, z in enumerate([0j, 1 + 2j, 2 + 4j, 3 + 6j, 1 + 2.1j])}
    centers = [c.center for c in canonically_rotate_circles(circles).values()]
    assert max(abs(z.imag) for z in centers) < 0.1
    code = "import sys; sys.modules['sklearn'] = None; import matplotlib; matplotlib.use('Agg'); " \
           "import knotpy as kp; kp.draw(kp.knot('4_1'))"
    root = str(Path(kp.__file__).resolve().parent.parent)
    env = os.environ | {"PYTHONPATH": root, "PYTHONIOENCODING": "utf-8"}
    subprocess.run([sys.executable, "-c", code], check=True, env=env)


# Saving


def test_export_raises_errors(tmp_path):
    good = kp.knot("3_1")
    bad = kp.from_knotpy_notation("a=X(b0 b1 b2 b3) b=X(a0 a1 a2 a3)")
    assert not kp.sanity_check(bad)
    for export, argument in ((kp.export_pdf, [good, bad, good]), (kp.export_pdf_groups, [[good, bad], [good]])):
        with pytest.raises(ValueError):
            export(argument, str(tmp_path / "bad.pdf"))
        export(argument, str(tmp_path / "ignored.pdf"), ignore_errors=True)
        assert (tmp_path / "ignored.pdf").stat().st_size > 1000


def test_export_keeps_other_figures(tmp_path):
    figure = plt.figure()
    kp.export_pdf(kp.knot("3_1"), str(tmp_path / "a.pdf"))
    kp.export_pdf_groups(([k] for k in kp.knots(4)), str(tmp_path / "b.pdf"))
    kp.save_drawing(kp.knot("3_1"), str(tmp_path / "c.png"))
    assert plt.get_fignums() == [figure.number]


def test_save_drawing_on_given_axes(tmp_path):
    """The figure of the axes is saved, not the current one."""
    _, ax = plt.subplots()
    plt.figure()
    kp.save_drawing(kp.knot("3_1"), str(tmp_path / "a.png"), ax=ax)
    assert plt.imread(str(tmp_path / "a.png"))[..., :3].min() < 0.5


# Tangles and simulations


def test_tangles():
    tangle = integral(-1) + integral(3) * 0 + 1 * integral(-2)
    assert repr(tangle) == "((-1 + ((1 + (1 + 1)) * 0)) + (1 * (-1 + -1)))"
    assert crossings(tangle) == 7
    for expression in (tangle, TangleSum(1, 1), TangleProduct(0, 0), -1):
        plt.figure()
        draw_tangle(expression)
        assert plt.gca().lines


def test_smooth_tangle():
    pytest.importorskip("scipy")
    draw_smooth(TangleProduct(integral(3), integral(-2)))
    assert plt.gca().lines


def test_simulation():
    k = kp.knot("6_2")
    network = init_network(k)
    layout = kp.layout_circle_packing(k)
    # the beads are inside the drawing, also the ones on the arcs
    corner1, corner2 = bounding_box(layout.values())
    for z in network.positions:
        assert corner1.real <= z.real <= corner2.real and corner1.imag <= z.imag <= corner2.imag
    stability = simulation(network)
    assert len(stability) == 100 and stability[-1] < stability[0]


def test_animation_is_not_deleted():
    network = Network(1.0)
    network.add_connection(((0j, "a"), (3 + 0j, "b")))
    animation = animate_simulation(network, show=False)
    animation._init_draw()  # the first frame
    assert network.frame >= 1
    assert network.distances()[0] < 3
