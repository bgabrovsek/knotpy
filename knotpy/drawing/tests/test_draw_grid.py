import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

import knotpy as kp
from knotpy.drawing.draw import _grid_size


@pytest.fixture(autouse=True)
def close_figures():
    plt.close("all")
    yield
    plt.close("all")


def drawn_axes():
    return [ax for ax in plt.gcf().axes if ax.lines or ax.patches]


def grid_of_figure():
    return plt.gcf().axes[0].get_subplotspec().get_gridspec().get_geometry()


def test_automatic_grid_size():
    sizes = {1: (1, 1), 3: (1, 3), 5: (1, 5), 6: (2, 5), 15: (3, 5), 25: (5, 5), 26: (5, 6), 100: (10, 10)}
    for n, size in sizes.items():
        assert _grid_size(n, None, None) == size
    for n in range(1, 200):
        rows, columns = _grid_size(n, None, None)
        assert (rows - 1) * columns < n <= rows * columns


def test_given_grid_size():
    assert _grid_size(7, None, 3) == (3, 3)
    assert _grid_size(7, 2, None) == (2, 4)
    assert _grid_size(7, 3, 4) == (3, 4)
    for rows, columns in [(2, 3), (0, None), (None, 0), (-1, -7)]:
        with pytest.raises(ValueError):
            _grid_size(7, rows, columns)


@pytest.mark.parametrize("layout", ["circle_packing", "relaxed", "orthogonal"])
def test_draw_several_diagrams(layout):
    knots = kp.knots(range(3, 7))
    kp.draw(knots, title=True, layout=layout)
    assert len(plt.get_fignums()) == 1
    assert grid_of_figure() == (2, 5)
    assert [ax.get_title() for ax in drawn_axes()] == [k.name for k in knots]
    assert not any(ax.axison for ax in plt.gcf().axes)


def test_draw_iterables_and_grid():
    knots = kp.knots(6)
    for diagrams in (tuple(knots), set(knots), iter(knots), (k for k in knots)):
        plt.close("all")
        kp.draw(diagrams, columns=2)
        assert grid_of_figure() == (2, 2)
        assert len(drawn_axes()) == 3
    plt.close("all")
    kp.draw([kp.knot("+3_1"), kp.theta("t3_1")], rows=2)
    assert grid_of_figure() == (2, 1)


def test_default_arc_width():
    def widths():
        return {line.get_linewidth() for ax in drawn_axes() for line in ax.lines}

    k = kp.knot("3_1")
    for diagrams, options, width in [(k, {}, 4), ([k, k], {}, 2), (k, {"arc_width": 3}, 3), ([k], {"arc_width": 3}, 3)]:
        plt.close("all")
        kp.draw(diagrams, layout="relaxed", **options)
        assert widths() == {width}


def test_show_once(monkeypatch):
    calls = []
    monkeypatch.setattr(plt, "show", lambda: calls.append(1))
    kp.draw(kp.knots(6), show=True)
    assert len(calls) == 1


def test_errors():
    knots = kp.knots(6)
    with pytest.raises(TypeError):
        kp.draw([knots, knots])
    with pytest.raises(ValueError):
        kp.draw(knots, layout="unknown")
    with pytest.raises(ValueError):
        kp.draw(knots, rows=1, columns=2)
    kp.draw([])
    assert not plt.get_fignums()  # no unfinished figures

    _, ax = plt.subplots()
    with pytest.raises(ValueError):
        kp.draw(knots, ax=ax)


def test_save_several_diagrams(tmp_path):
    for extension in ("png", "pdf", "svg"):
        path = tmp_path / f"knots.{extension}"
        kp.save_drawing(kp.knots(6), str(path), title=True, columns=2)
        assert path.stat().st_size > 1000
    with pytest.raises(ValueError):
        kp.save_drawing([], str(tmp_path / "empty.png"))
    assert not plt.get_fignums()


def test_shorten_by_the_whole_length():
    # with this gap, nothing is left of some endpoints in the orthogonal layout, except for rounding errors
    from knotpy.utils.geometry import PolySegment
    assert PolySegment([0, 0.1, 0.1 + 0.05j + 1e-16j]).shorten(0.15, "A") is None
    assert PolySegment([0, 0.15 + 1e-15]).shorten(0.15, "A") is None
    assert PolySegment([0, 0.2]).shorten(0.15, "A").length() == pytest.approx(0.05)
