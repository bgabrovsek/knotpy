import cmath
import random
from itertools import pairwise

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest
from matplotlib.colors import ListedColormap, to_hex, to_rgba

import knotpy as kp
from knotpy.drawing.draw_braid import _braid_layout

BRAIDS = [
    kp.Braid(), kp.Braid([], 3), kp.Braid([1]), kp.Braid([-1]), kp.Braid([1, 1, 1]), kp.Braid([1, -2, 1, -2]),
    kp.Braid([2], strands=5), kp.Braid([1, 1, 1, 2, -1, 2, 3, -2, 3]),
]


@pytest.fixture(autouse=True)
def close_figures():
    plt.close("all")
    yield
    plt.close("all")


def check_layout(k, layout):
    """Check that the layout is a drawing of the diagram, without additional crossings."""
    assert kp.sanity_check(k)

    # the strands leave the crossings in the CCW order of the endpoints
    for crossing in k.crossings:
        directions = []
        for ep in k.endpoints[crossing]:
            assert abs(layout[ep].A - layout[crossing]) < 1e-9
            directions.append(layout[ep].B - layout[crossing])
        turns = [cmath.phase(w / z) % (2 * cmath.pi) for z, w in zip(directions, directions[1:] + directions[:1])]
        assert sum(turns) == pytest.approx(2 * cmath.pi)

    # the three parts of each strand are joined
    for arc in k.arcs:
        ends = sorted((layout[arc].A, layout[arc].B), key=lambda z: (round(z.real, 6), round(z.imag, 6)))
        others = sorted((layout[ep].B for ep in arc), key=lambda z: (round(z.real, 6), round(z.imag, 6)))
        assert ends == pytest.approx(others)

    # the strands do not intersect outside the crossings
    segments = [(arc, p, q) for arc in k.arcs for key in (arc, *arc)
                for p, q in zip(layout[key].points, layout[key].points[1:])]

    def side(p, q, z):
        return ((z - p) * (q - p).conjugate()).imag

    for i, (arc1, p1, q1) in enumerate(segments):
        for arc2, p2, q2 in segments[:i]:
            if max(abs(p1 - p2), abs(q1 - q2)) < 3 and side(p1, q1, p2) * side(p1, q1, q2) < -1e-12 \
                    and side(p2, q2, p1) * side(p2, q2, q1) < -1e-12:
                raise AssertionError(f"The arcs {arc1} and {arc2} intersect")


@pytest.mark.parametrize("rotation", [0, 90, -37])
@pytest.mark.parametrize("b", BRAIDS, ids=str)
def test_vertical_layout(b, rotation):
    k, layout = _braid_layout(b, "vertical", rotation)
    check_layout(k, layout)

    # join the ends of the strands
    for i in range(1, b.strands + 1):
        start, end = ("start", i), ("end", i)
        first, last = k.twin((start, 0)), k.twin((end, 0))
        if first.node != end:
            k.set_arc((first, last))
        k.remove_nodes_from([start, end], remove_incident_endpoints=False)
        if first.node == end:
            kp.add_unknot(k)
    assert kp.canonical(k) == kp.canonical(b.closure())


@pytest.mark.parametrize("rotation", [0, 90, -37])
@pytest.mark.parametrize("b", BRAIDS, ids=str)
def test_annular_layout(b, rotation):
    k, layout = _braid_layout(b, "annular", rotation)
    check_layout(k, layout)
    assert k == b.closure()


@pytest.mark.parametrize("layout", ["vertical", "annular"])
def test_random_braids(layout):
    """The strands intersect only at the crossings, also if the braid is crowded."""
    random.seed(0)
    for strands, length in [(2, 5), (3, 12), (4, 1), (5, 16), (6, 3)]:
        b = kp.Braid([random.choice((1, -1)) * random.randrange(1, strands) for _ in range(length)], strands)
        check_layout(*_braid_layout(b, layout))


def strand_points(k, layout, start):
    """Return the points of the strand of an open braid that starts at the given place."""
    path = kp.path_from_endpoint(k, k.endpoints[("start", start), 0])
    points = []
    for ep1, ep2 in zip(path[::2], path[1::2]):
        for part in (layout[ep1], layout[k.arcs[ep1]], -layout[ep2]):
            part = part if not points or abs(part.A - points[-1]) < 1e-6 else -part
            points += part.points if not points else part.points[1:]
    return points


def test_strand_through_consecutive_crossings_is_straight():
    k, layout = _braid_layout(kp.Braid([1, 2, 3, 4, 5]), "vertical")
    points = strand_points(k, layout, 1)
    a, b = layout[0], layout[4]
    for z in points:
        if b.imag < z.imag < a.imag:
            assert abs(((z - a) * (b - a).conjugate()).imag) / abs(b - a) < 0.03


def test_strands_are_smooth():
    """The direction changes gradually, and far from crossings the strands are vertical."""
    b = kp.Braid([1, 2, 3, 1, 1, 1, -2, 3, -2, -1, 3, 3, 3, 3])
    k, layout = _braid_layout(b, "vertical")
    for start in range(1, 5):
        points = strand_points(k, layout, start)
        steps = [q - p for p, q in pairwise(points) if abs(q - p) > 1e-3]
        assert max(abs(cmath.phase(w / z)) for z, w in pairwise(steps)) < 0.25
        for z in points:
            if z.imag < layout[9].imag - 1.5 and z.real < 0:  # the first two places, after their last crossing
                assert min(abs(z.real + 1.5), abs(z.real + 0.5)) < 0.01


def test_directions():
    """An open braid runs downwards, the first strand is on the left. A closed one runs counterclockwise from the top."""
    b = kp.Braid([1, 2, 3, 3])
    k, layout = _braid_layout(b, "vertical")
    x, y = [layout[c].real for c in k.crossings], [layout[c].imag for c in k.crossings]
    assert x[:3] == sorted(x[:3]) and x[2] == pytest.approx(x[3])
    assert y == sorted(y, reverse=True)

    k, layout = _braid_layout(b, "annular")
    crossings = [layout[c] for c in k.crossings]
    center = (crossings[2] * abs(crossings[0]) + crossings[0] * abs(crossings[2])) / 2  # they are opposite
    radii = [abs(z - center) for z in crossings]
    assert crossings[0].real < crossings[3].real and crossings[0].imag > crossings[1].imag
    assert radii[0] > radii[1] > radii[2]


def test_layout_names():
    """A layout for braids has no effect on knots, and vice versa."""
    b, k = kp.Braid([1, 1]), kp.knot("3_1")

    def drawing(obj, **options):
        plt.close("all")
        kp.draw(obj, **options)
        return sorted(tuple(map(tuple, line.get_xydata().round(6))) for line in plt.gca().lines), len(plt.gca().patches)

    assert drawing(b) == drawing(b, layout="vertical") == drawing(b, layout="relaxed") != drawing(b, layout="annular")
    assert drawing(k)[1] == drawing(k, layout="annular")[1] > 0
    for obj in (b, k, [b, k]):
        with pytest.raises(ValueError):
            kp.draw(obj, layout="unknown")


def test_long_braid_has_larger_figure():
    kp.draw(kp.Braid([1, 1]))
    size = plt.gcf().get_size_inches()
    kp.draw(kp.Braid([1, -2] * 20))
    assert plt.gcf().get_figheight() > 2 * size[1] and plt.gcf().get_figwidth() == size[0]
    kp.draw(kp.Braid([1] * 1000))
    assert plt.gcf().get_figheight() == 30


def test_title():
    b = kp.Braid([1, -2, 1, -2])
    for title, text in [(True, "σ₁σ₂⁻¹σ₁σ₂⁻¹"), ("Braid", "Braid"), (False, "")]:
        kp.draw(b, title=title)
        assert plt.gca().get_title() == text


def test_style_and_ignored_parameters():
    b = kp.Braid([1, -2, 1, -2])
    kp.draw(b, arc_color="red", arc_width=3)
    assert {(line.get_color(), line.get_linewidth()) for line in plt.gca().lines} == {("red", 3)}
    number_of_lines = len(plt.gca().lines)
    kp.draw(b, layout="orthogonal", show_circle_packing=True, label_nodes=True, label_arcs=True, label_endpoints=True,
            vertex_size=5)
    assert len(plt.gca().lines) == number_of_lines
    assert not plt.gca().texts and not plt.gca().patches


def drawn_colors():
    """Return the colors of the drawn lines, in the order in which they are first used."""
    return list(dict.fromkeys(to_hex(line.get_color()) for line in plt.gca().lines))


@pytest.mark.parametrize("cmap", ["tab10", "viridis", "hsv", plt.get_cmap("tab20")])
@pytest.mark.parametrize("b", BRAIDS)
def test_colors_of_strands_and_components(b, cmap):
    """With a colormap, each strand of an open braid and each component of a closed braid has its own color."""
    for layout in ("vertical", "annular"):
        kp.draw(b, cmap=cmap, layout=layout)
        number = b.strands if layout == "vertical" else len(kp.link_components_endpoints(b.closure()))
        assert len(drawn_colors()) == number

        k, _ = _braid_layout(b, layout, 0, cmap)
        for arc in k.arcs:
            assert len({ep.attr["color"] for ep in arc}) == 1
        for crossing in k.crossings:  # the color does not change at a crossing
            colors = [ep.attr["color"] for ep in k.endpoints[crossing]]
            assert colors[:2] == colors[2:]


def test_list_of_colors():
    """The strands have the colors of the list from left to right, and the colors are repeated."""
    b = kp.Braid([1, 2], strands=4)
    k, _ = _braid_layout(b, "vertical", 0, ListedColormap(["red", "green", "blue"]))
    colors = [k.twin((("start", i), 0)).attr["color"] for i in range(1, 5)]
    assert colors == [to_rgba(color) for color in ("red", "green", "blue", "red")]


def test_colors_do_not_change_other_drawings():
    """Without a colormap, a braid has one color, and the colors of a knot change along the knot."""
    b = kp.Braid([1, -2, 1, -2])
    kp.draw(b, cmap="tab10")
    kp.draw(b)
    assert len(drawn_colors()) == 1
    kp.draw(kp.knot("4_1"), cmap="viridis")
    assert len({patch.get_edgecolor() for patch in plt.gca().patches}) > 8


def test_gaps_of_long_braids():
    """The gaps and all parts of the strands are visible also in long braids."""
    random.seed(0)
    b = kp.Braid([random.choice((1, -1)) * random.randint(1, 3) for _ in range(20)])
    for diagrams in (b, [b, b]):
        kp.draw(diagrams)
        ax = plt.gcf().axes[0]
        plt.gcf().canvas.draw()
        k, layout = _braid_layout(b, "vertical")
        ends = [line.get_xydata()[0] for line in ax.lines]
        scale = ax.transData.transform((1, 0))[0] - ax.transData.transform((0, 0))[0]
        arc_width = ax.lines[0].get_linewidth() * ax.figure.dpi / 72
        for crossing in k.crossings:
            under = min(abs(complex(*z) - layout[crossing]) for z in ends if abs(complex(*z) - layout[crossing]) > 0.02)
            assert under * scale > 0.75 * arc_width


def test_draw_braids_and_knots_in_a_grid():
    for layout in ("circle_packing", "relaxed", "vertical", "annular"):
        kp.draw([kp.Braid([1, 1, 1]), kp.knot("3_1"), kp.Braid([], 2)], title=True, layout=layout)
        assert [ax.get_title() for ax in plt.gcf().axes] == ["σ₁³", "3_1", "1"]
    with pytest.raises(TypeError):
        kp.draw([kp.Braid([1]), [1, 2]])


def test_save_and_export(tmp_path):
    b = kp.Braid([1, -2, 1, -2])
    k = kp.knot("4_1")
    for extension in ("png", "pdf", "svg"):
        kp.save_drawing(b, str(tmp_path / f"braid.{extension}"), title=True, rotation=90)
    kp.save_drawing([b, k], str(tmp_path / "both.png"))
    kp.export_pdf(b, str(tmp_path / "one.pdf"))
    kp.export_pdf([b, k], str(tmp_path / "two.pdf"), title=True, layout="annular")
    kp.export_pdf_groups([[b, k], [b]], str(tmp_path / "groups.pdf"))
    assert all(path.stat().st_size > 1000 for path in tmp_path.iterdir())
    assert len(list(tmp_path.iterdir())) == 7
    with pytest.raises(TypeError):
        kp.export_pdf_groups([b, [k]], str(tmp_path / "wrong.pdf"))
    kp.export_pdf(b, str(tmp_path / "error.pdf"), arc_style="unknown", ignore_errors=True)
    assert not plt.get_fignums()
