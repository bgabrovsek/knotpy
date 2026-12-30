"""Tests of the relaxed and the orthogonal layout."""

import cmath
import math
import os

import matplotlib
import pytest

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

import knotpy as kp
from knotpy.classes.endpoint import IngoingEndpoint
from knotpy.drawing.draw import _arrow_direction
from knotpy.tables.families import bouquet, cycle_graph, path_graph, star_graph, wheel_graph
from knotpy.tables.tests._helper import _safe_delete_file, _unique
from knotpy.utils.geometry import PolySegment, bounding_box, middle

LAYOUTS = {"relaxed": kp.layout_relaxed, "orthogonal": kp.layout_orthogonal}

NOTATION = {
    "knotoid": "a=V(b0) b=X(a0 c3 d0 c0) c=X(b3 e0 e3 b1) d=X(b2 f0 g0 h3) e=X(c1 f2 f1 c2) "
               "f=X(d1 e2 e1 i0) g=X(d2 h2 j3 j2) h=X(j1 j0 g1 d3) i=V(f3) j=X(h1 h0 g3 g2)",
    "unknot with a kink": "a=X(a1 a0 a3 a2)",
    "knotoid with a kink": "a=V(b0) b=X(a0 c0 b3 b2) c=V(b1)",
    "path": "a=V(b0) b=V(a0 c0) c=V(b1 d0) d=V(c1)",
    "tree on a theta curve": "a=V(b0 b2 c0) b=V(a0 d0 a1) c=V(a2 e0) d=V(b1) e=V(c1 f0 g0) f=V(e1) g=V(e2)",
    "loop and a leaf": "a=V(b0 a2 a1) b=V(a0)",
    "two loops": "a=V(b0 c0 c1) b=V(a0 d0 d1) c=V(a1 a2) d=V(b1 b2)",
}

DIAGRAMS = {
    **{name: (lambda s=s: kp.from_knotpy_notation(s)) for name, s in NOTATION.items()},
    **{name: (lambda name=name: kp.knot(name)) for name in ("0_1", "3_1", "8_19", "12a_300", "12a_721")},
    **{name: (lambda name=name: kp.theta(name)) for name in ("t0_1", "t3_1", "t7_31")},
    **{name: (lambda name=name: kp.handcuff(name)) for name in ("h0_1", "h2_1", "h7_20")},
    **{name: (lambda name=name: kp.link(name)) for name in ("L2a1", "L6a4")},
    "connected sum": lambda: kp.connected_sum(kp.knot("3_1"), kp.knot("4_1")),
    "cable": lambda: kp.cable(kp.knot("4_1"), 2),
    "cycle": lambda: cycle_graph(5),
    "path graph": lambda: path_graph(2),
}

HIGH_DEGREE = {
    "star": lambda: star_graph(7),
    "wheel": lambda: wheel_graph(7),
    "bouquet": lambda: bouquet(4),
    "icosahedron": lambda: kp.from_plantri_notation(
        "12 bfkgh,ahclf,bhidl,cijel,djkfl,ekabl,kjiha,gicba,hgjdc,igked,fejga,fbcde"),
}


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def _assert_is_drawing(k, layout):
    """Assert that the curves intersect only at nodes and that the cyclic order of endpoints is right."""
    segments, directions = [], {}
    for arc in k.arcs:
        ep1, ep2 = arc
        assert abs(layout[ep1].A - layout[ep1.node]) < 1e-9 and abs(layout[ep2].A - layout[ep2.node]) < 1e-9
        points = layout[ep1].points + layout[arc].points + layout[ep2].points[::-1]
        points = [p for p, q in zip(points, points[1:] + [None]) if q is None or abs(p - q) > 1e-12]
        directions[ep1], directions[ep2] = points[1] - points[0], points[-2] - points[-1]
        segments += zip(points, points[1:])

    a, b = np.array(segments).T
    direction = (b - a)[:, None].conj()
    side_a, side_b = (direction * (a - a[:, None])).imag, (direction * (b - a[:, None])).imag
    separated = side_a * side_b < -1e-18
    assert not (separated & separated.T).any()

    for node in k.nodes:
        if k.degree(node) > 2:
            z = [directions[ep] for ep in k.endpoints[node]]
            angles = [cmath.phase(z[i] / z[i - 1]) % (2 * math.pi) for i in range(len(z))]
            assert sum(angles) == pytest.approx(2 * math.pi)


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("name", DIAGRAMS)
def test_layout_is_drawing_of_the_diagram(name, layout):
    k = DIAGRAMS[name]()
    copy = k.copy()
    _assert_is_drawing(k, LAYOUTS[layout](k))
    assert k == copy


@pytest.mark.parametrize("name", HIGH_DEGREE)
def test_nodes_of_high_degree(name):
    k = HIGH_DEGREE[name]()
    _assert_is_drawing(k, kp.layout_relaxed(k))
    with pytest.raises(ValueError, match="degree"):
        kp.layout_orthogonal(k)


def _shortest_arc(k, layout):
    """Return the length of the shortest arc relative to the size of the picture."""
    corner1, corner2 = bounding_box([value for value in layout.values() if value is not None])
    size = max((corner2 - corner1).real, (corner2 - corner1).imag)
    return min(sum(layout[key].length() for key in (arc, *arc) if layout.get(key) is not None) for arc in k.arcs) / size


@pytest.mark.parametrize("name", ["12a_300", "knotoid", "t7_31", "h7_20"])
def test_small_parts_are_larger_than_in_circle_packing(name):
    k = DIAGRAMS[name]()
    if name != "knotoid":  # needs support arcs
        assert _shortest_arc(k, kp.layout_circle_packing(k)) < 0.08
    for layout in LAYOUTS.values():
        assert _shortest_arc(k, layout(k)) > 0.08


def test_orthogonal_layout_has_horizontal_and_vertical_arcs():
    k = kp.knot("8_18")
    layout = kp.layout_orthogonal(k)
    for ep in k.endpoints:
        direction = layout[ep].points[1] - layout[ep].A
        assert min(abs(direction.real), abs(direction.imag)) < 1e-9


LARGE_KNOT = (
    "[[0,1,2,3],[4,5,6,1],[7,7,8,9],[10,11,12,13],[14,15,4,16],[17,18,19,20],[14,3,2,15],[21,22,18,17],[23,24,25,26],"
    "[27,28,29,30],[28,31,32,29],[33,34,35,36],[37,32,33,27],[37,38,12,11],[39,30,10,40],[22,41,23,42],[19,42,39,43],"
    "[44,44,0,45],[46,13,47,26],[48,45,16,49],[8,9,48,49],[34,50,51,35],[31,36,51,50],[5,52,52,53],[25,54,55,46],"
    "[55,54,56,40],[21,56,24,41],[20,43,53,6],[57,57,38,47]]"
)


@pytest.mark.parametrize("name", [*DIAGRAMS, "large knot"])
def test_gaps_in_orthogonal_layout_are_equal(name):
    """All endpoints have the same length, and end before the first corner, so all gaps are equal for any value."""
    k = kp.from_pd_notation(LARGE_KNOT) if name == "large knot" else DIAGRAMS[name]()
    layout = kp.layout_orthogonal(k)
    for ep in k.endpoints:
        assert layout[ep].length() == pytest.approx(0.3)
        assert abs(layout[ep].B - layout[ep].A) == pytest.approx(0.3)


@pytest.mark.parametrize("name", [*DIAGRAMS, "large knot"])
def test_distance_between_parallel_strands(name):
    """Parallel segments that face each other are at least 1 apart."""
    from knotpy.drawing.layout_orthogonal import _orthogonal_paths

    k = kp.from_pd_notation(LARGE_KNOT) if name == "large knot" else DIAGRAMS[name]()
    _, paths = _orthogonal_paths(k, corner_radius=1e-6)
    segments = [pair for _, path in paths.values() for pair in zip(path.points, path.points[1:]) if
                abs(pair[0] - pair[1]) > 0.5]
    for factor in (1, 1j):
        horizontal = [(a * factor, b * factor) for a, b in segments if abs(((a - b) * factor).imag) < 1e-9]
        for i, (a, b) in enumerate(horizontal):
            for c, d in horizontal[:i]:
                overlap = min(max(a.real, b.real), max(c.real, d.real)) - max(min(a.real, b.real), min(c.real, d.real))
                if overlap > 1e-3:
                    assert abs(a.imag - c.imag) > 1 - 1e-3


def test_orthogonal_layout_is_compact():
    k = kp.from_pd_notation(LARGE_KNOT)
    layout = kp.layout_orthogonal(k)
    _assert_is_drawing(k, layout)
    assert sum(element.length() for element in layout.values() if isinstance(element, PolySegment)) < 350


def test_straight_strand_at_a_bond():
    """The two endpoints of the same color are opposite, the bond is perpendicular."""
    k = kp.from_pd_notation("V[0,1,2],V[0,3,4],X[1,5,6,7],X[7,8,3,2],X[8,6,5,4]")
    k = kp.bond_colorings(k, bond_color="red", non_bonded_color=None)[0]
    layout = kp.layout_orthogonal(k)
    for vertex in k.vertices:
        strand = [layout[ep].points[1] - layout[vertex] for ep in k.endpoints[vertex] if ep.attr.get("color") != "red"]
        assert len(strand) == 2
        assert cmath.phase(strand[0] / strand[1]) % (2 * math.pi) == pytest.approx(math.pi)


@pytest.mark.parametrize("layout", LAYOUTS)
def test_rotation(layout):
    k = kp.knot("3_1")
    a, b = LAYOUTS[layout](k), LAYOUTS[layout](k, rotation=90)
    assert all(abs(a[node] * 1j - b[node]) < 1e-9 for node in k.nodes)


@pytest.mark.parametrize("layout", LAYOUTS)
def test_draw(layout):
    k = kp.orient(kp.disjoint_union(kp.link("L2a1"), kp.theta("t3_1"), kp.unknot()))
    k.add_vertex("isolated", degree=0)
    _, ax = plt.subplots()
    kp.draw(k, ax=ax, layout=layout, label_nodes=True, label_arcs=True, label_endpoints=True, cmap="viridis",
            arc_stroke_width=1, title=True)
    assert {text.get_text() for text in ax.texts} >= {*map(str, k.nodes), *map(str, k.endpoints)}


@pytest.mark.parametrize("layout", LAYOUTS)
def test_components_do_not_overlap(layout):
    from knotpy.drawing.draw import _COMPONENT_DISTANCE

    _, ax = plt.subplots()
    kp.draw(kp.disjoint_union(kp.unknot(), kp.unknot()), ax=ax, layout=layout)
    x = sorted((min(line.get_xdata()), max(line.get_xdata())) for line in ax.lines)
    gaps = [b[0] - max(a[1] for a in x[:i + 1]) for i, b in enumerate(x[1:])]
    assert max(gaps) == pytest.approx(_COMPONENT_DISTANCE, abs=0.05)


@pytest.mark.parametrize("layout", LAYOUTS)
def test_arrows_are_directed_to_ingoing_endpoints(layout):
    k = kp.orient(kp.knot("5_2"))
    elements = LAYOUTS[layout](k)
    for ep in k.endpoints:
        if isinstance(ep, IngoingEndpoint):
            element = elements[k.arcs[ep]]
            towards = _arrow_direction(elements, ep, element)
            away = _arrow_direction(elements, k.twin(ep), element)
            assert abs(towards + away) < 1e-9
            # move along the curve from the middle to the end next to the endpoint
            path = element if abs(element.B - elements[ep].B) < 1e-9 else -element
            half = path.length() / 2 if path.middle_distance is None else path.middle_distance
            step = path.subpath(half, half * 1.01)
            assert ((step.B - middle(element)) / towards).real > 0


def test_arguments():
    k = kp.knot("3_1")
    with pytest.raises(ValueError, match="Unknown layout"):
        kp.draw(k, layout="spiral")
    with pytest.raises(ValueError, match="circle_packing"):
        kp.draw(k, layout="relaxed", show_circle_packing=True)
    for layout in LAYOUTS.values():
        with pytest.raises(ValueError, match="disjoint"):
            layout(kp.unlink(2))


@pytest.mark.parametrize("layout", LAYOUTS)
def test_export(layout):
    filename = f"{_unique}_{layout}.pdf"
    for export in (
        lambda: kp.export_pdf([kp.knot("3_1"), kp.knot("4_1")], filename, layout=layout),
        lambda: kp.export_pdf_groups([[kp.knot("3_1"), kp.knot("4_1")]], filename, layout=layout),
        lambda: kp.save_drawing(kp.knot("3_1"), filename, layout=layout),
    ):
        try:
            export()
            assert os.path.getsize(filename) > 1000
        finally:
            _safe_delete_file(filename)


def test_polyline():
    path = PolySegment([0j, 2 + 0j, 2 + 2j])
    assert (path.A, path.B, middle(path)) == (0j, 2 + 2j, 2 + 0j)
    assert path.subpath(1, 3).points == [1 + 0j, 2 + 0j, 2 + 1j]
    assert path.shorten(1, "A").points == [1 + 0j, 2 + 0j, 2 + 2j]
    assert path.shorten(1, "B").points == [0j, 2 + 0j, 2 + 1j]
    assert path.shorten(4, "A") is None
    assert (-path).points == [2 + 2j, 2 + 0j, 0j]
