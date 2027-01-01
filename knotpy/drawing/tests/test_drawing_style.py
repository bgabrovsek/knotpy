"""Tests of the style options, which are common to all drawing functions."""

import inspect

import matplotlib.pyplot as plt
import pytest

import knotpy as kp
from knotpy.drawing.drawing_defaults import _DEFAULT_STYLE


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def _line_widths(ax):
    return {line.get_linewidth() for line in ax.lines if line.get_linestyle() != "None"} | {
        patch.get_linewidth() for patch in ax.patches
    }


def _functions(path):
    """Return the functions that draw a knot with the given options."""
    k = kp.knot("3_1")
    layout = kp.layout_circle_packing(k)
    return {
        "draw": lambda **options: kp.draw(k, **options),
        "draw_from_layout": lambda **options: kp.draw_from_layout(k, layout, **options),
        "save_drawing": lambda **options: kp.save_drawing(k, str(path), **options),
        "export_pdf": lambda **options: kp.export_pdf(k, str(path), **options),
        "export_pdf_groups": lambda **options: kp.export_pdf_groups([[k]], str(path), **options),
    }


NAMES = ["draw", "draw_from_layout", "save_drawing", "export_pdf", "export_pdf_groups"]


@pytest.mark.parametrize("name", NAMES)
def test_unknown_option(name, tmp_path):
    path = tmp_path / "a.pdf"
    function = _functions(path)[name]
    with pytest.raises(TypeError, match=rf"{name}\(\) got an unknown option 'arc_colour', did you mean 'arc_color'\?"):
        function(arc_colour="red")
    with pytest.raises(TypeError, match="unknown option 'xyz', see kp.DrawingStyle"):
        function(xyz=1)
    with pytest.raises(TypeError, match="did you mean 'title'"):
        function(titel=True)
    assert not path.exists()
    assert not plt.get_fignums()


def test_unknown_option_is_not_ignored(tmp_path):
    with pytest.raises(TypeError):
        kp.export_pdf(kp.knot("3_1"), str(tmp_path / "a.pdf"), ignore_errors=True, arc_colour="red")
    with pytest.raises(TypeError):
        kp.draw([], arc_colour="red")


@pytest.mark.parametrize("name", NAMES)
def test_default_options(name, tmp_path):
    """All options exist in all functions."""
    options = dict(_DEFAULT_STYLE)
    _functions(tmp_path / "a.pdf")[name](title=True, **options)


@pytest.mark.parametrize("name", NAMES)
def test_style_options_are_not_arguments(name):
    assert not set(inspect.signature(getattr(kp, name)).parameters) & set(_DEFAULT_STYLE)


def test_documentation():
    assert all(f"    {name} " in kp.DrawingStyle.__doc__ for name in _DEFAULT_STYLE)


def test_default_arc_width():
    k = kp.knot("3_1")
    for options in {}, {"arc_width": None, "gap": None}:
        kp.draw(k, **options)
        assert _line_widths(plt.gca()) == {4}
        kp.draw([k, k], **options)
        assert all(_line_widths(ax) == {2} for ax in plt.gcf().axes)
    kp.draw([k, k], arc_width=3)
    assert all(_line_widths(ax) == {3} for ax in plt.gcf().axes)


def test_style_is_not_changed():
    style = {"arc_color": "black", "gap": None}
    kp.draw([kp.knot("3_1"), kp.Braid([1, 1])], **style)
    assert style == {"arc_color": "black", "gap": None}


def test_circles_from_layout():
    k = kp.knot("3_1")
    with pytest.raises(TypeError, match="circles"):
        kp.draw_from_layout(k, kp.layout_circle_packing(k), show_circle_packing=True)


def test_single_elements():
    k = kp.knot("+3_1")
    layout = kp.layout_circle_packing(k)
    _, ax = plt.subplots()
    module = inspect.getmodule(kp.draw)
    module.draw_arcs(k, layout, ax=ax, arc_width=7, vertex_color="red")
    assert _line_widths(ax) == {7}
    with pytest.raises(TypeError, match="draw_arrows"):
        module.draw_arrows(k, layout, ax=ax, arrow_colour="red")
