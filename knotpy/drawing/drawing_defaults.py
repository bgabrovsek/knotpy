"""Options and default values of the drawing functions.

The style options are listed once, in :class:`DrawingStyle`. To add an option, add one line there and use it in
:mod:`knotpy.drawing.draw`.
"""

__all__ = ["DrawingStyle"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import inspect
import textwrap
from collections.abc import Callable
from difflib import get_close_matches
from typing import Annotated, Any, TypedDict, get_type_hints

# TypedDict allows editors to suggest the names. The annotations are evaluated below, so they are not postponed by
# "from __future__ import annotations".


class DrawingStyle(TypedDict, total=False):
    """Style options of the drawing functions, e.g. ``kp.draw(k, arc_color="black", arc_width=2)``.

    Colors, line styles, and colormaps are the ones of Matplotlib. Transparency is a number from 0 (invisible) to 1
    (opaque), or None for opaque.

    A style can be stored in a dictionary and used several times:

        >>> import knotpy as kp
        >>> style = {"arc_color": "black", "arc_width": 2}
        >>> kp.draw(kp.knot("4_1"), **style)  # doctest: +SKIP
        >>> kp.export_pdf(kp.knots(5), "knots.pdf", **style)  # doctest: +SKIP
    """

    # option: Annotated[type, default value, description]
    # Arc
    arc_color: Annotated[Any, "tab:blue",
                         'Color of the arcs. The attribute "color" of endpoints (a color or an integer) has priority.']
    arc_width: Annotated[float | None, 4.0, "Width of the arcs in points. The default is 2 if several diagrams are "
                                            "drawn in a grid by draw or save_drawing."]
    arc_style: Annotated[str, "solid", 'Line style of the arcs: "solid", "dashed", "dotted", or "dashdot".']
    arc_alpha: Annotated[float | None, None, "Transparency of the arcs."]
    arc_stroke_color: Annotated[Any, "white", "Color of the border around the arcs."]
    arc_stroke_width: Annotated[float | None, None, "Width of the border around the arcs, None for no border."]
    arc_stroke_alpha: Annotated[float | None, None, "Transparency of the border around the arcs."]
    gap: Annotated[float | None, 0.1,
                   "Length of the gap at under-passings, in the units of the layout. The default is 0.15 if several "
                   "diagrams are drawn in a grid by draw or save_drawing. Where the default is less than 3 arc widths, "
                   "it is widened to 3 arc widths, or less at short strands. In the orthogonal layout, where the "
                   "distance between parallel strands is at least 1, larger values than 0.3 have the same effect as "
                   "0.3."]
    cmap: Annotated[Any, None, "Colormap or its name, the color changes along each edge or component. In a braid, "
                          'each strand has its own color, e.g. with "tab10", or each component if the braid is closed.']
    # Vertex
    vertex_color: Annotated[Any, "black", "Color of the vertices."]
    vertex_size: Annotated[float, 2.5, "Diameter of the vertices relative to the arc width."]
    vertex_alpha: Annotated[float | None, None, "Transparency of the vertices."]
    vertex_stroke_color: Annotated[Any, "black", "Color of the border of the vertices."]
    vertex_stroke_width: Annotated[float, 0, "Width of the border of the vertices."]
    vertex_stroke_alpha: Annotated[float | None, None,
                                   "Transparency of the border of the vertices, None for the one of the vertices."]
    # Virtual crossing
    virtual_color: Annotated[Any, None, "Color of the circles around virtual crossings, None for the average color of "
                                        "the four strands at the crossing."]
    virtual_size: Annotated[float, 5.0, "Diameter of these circles relative to the arc width."]
    virtual_width: Annotated[float, 0.48, "Line width of these circles relative to the arc width."]
    # Arrow
    arrow_color: Annotated[Any, None, "Color of the arrows in oriented diagrams, None for the color of the arc."]
    arrow_width: Annotated[float, 3.5, "Width of the arrows relative to the arc width."]
    arrow_length: Annotated[float, 2.8, "Length of the arrows relative to the arc width."]
    arrow_style: Annotated[str, "open", 'Style of the arrows, "open" (V-shaped) or "closed" (filled triangle).']
    arrow_cap_style: Annotated[str, "round", 'Ends of the lines of open arrows: "round", "butt", or "projecting".']
    arrow_position: Annotated[str, "middle", 'Currently only "middle" is supported, there are no arrows otherwise.']
    arrow_alpha: Annotated[float | None, None, "Transparency of the arrows."]
    # Labels
    label_endpoints: Annotated[bool, False, "If True, write the names of endpoints."]
    label_arcs: Annotated[bool, False, "If True, write the names of arcs."]
    label_nodes: Annotated[bool, False, "If True, write the names of nodes."]
    label_color: Annotated[Any, "black", "Color of the labels."]
    label_font_size: Annotated[float, 14, "Font size of the labels."]
    label_font_family: Annotated[str | None, None, 'Font family of the labels, e.g. "serif", "sans-serif", or '
                                                   '"monospace", None for the default of Matplotlib.']
    label_horizontal_alignment: Annotated[str, "left", 'Alignment of the labels: "left", "center", or "right".']
    label_vertical_alignment: Annotated[str, "top", 'Alignment of the labels: "top", "center", "baseline", or '
                                                    '"bottom".']
    label_alpha: Annotated[float | None, None, "Transparency of the labels."]
    # Title
    title_color: Annotated[Any, "black", "Color of the title."]
    title_font_size: Annotated[float, 16, "Font size of the title."]
    title_font_family: Annotated[str | None, "serif", "Font family of the title."]
    title_alpha: Annotated[float | None, None, "Transparency of the title."]
    # Other
    show_circle_packing: Annotated[bool, False, "If True, draw also the circles of the circle packing."]
    padding_fraction: Annotated[float, 0.05, "Padding around the diagram as a fraction of its size."]
    show_axis: Annotated[bool, False, "If True, show the coordinate axes."]


_OPTIONS = {name: hint.__metadata__ for name, hint in get_type_hints(DrawingStyle, include_extras=True).items()}
_DEFAULT_STYLE = {name: default for name, (default, _) in _OPTIONS.items()}


def _options_table() -> str:
    """Return the table of the style options for the documentation."""
    rows = [(name, f"``{default!r}``", text) for name, (default, text) in _OPTIONS.items()]
    first, second = (max(len(row[i]) for row in rows) for i in range(2))
    line = f"{'=' * first}  {'=' * second}  {'=' * 60}"
    lines = [line, f"{'Option':{first}}  {'Default':{second}}  Description", line]
    for name, default, text in rows:
        part, *parts = textwrap.wrap(text, 60)
        lines.append(f"{name:{first}}  {default:{second}}  {part}")
        lines += [" " * (first + second + 4) + part for part in parts]
    return textwrap.indent("\n".join([*lines, line]), "    ")


DrawingStyle.__doc__ = f"{DrawingStyle.__doc__ or ''}\n{_options_table()}\n    "


def _check_style(style: dict, function: Callable) -> None:
    """Check the names of the style options that were given to the function.

    Raises:
        TypeError: If an option does not exist. The message contains a similar name, if there is one.
    """
    for name in style:
        if name not in _DEFAULT_STYLE:
            arguments = [p.name for p in inspect.signature(function).parameters.values() if p.kind != p.VAR_KEYWORD]
            similar = get_close_matches(name, [*arguments, *_DEFAULT_STYLE], n=1, cutoff=0.7)
            hint = f"did you mean '{similar[0]}'?" if similar else "see kp.DrawingStyle for the list of options"
            raise TypeError(f"{function.__name__}() got an unknown option '{name}', {hint}")


def _complete_style(style: dict, function: Callable) -> dict:
    """Return the style with the default values of the options that are not given.

    Raises:
        TypeError: If an option does not exist.
    """
    _check_style(style, function)
    return _DEFAULT_STYLE | style


# Arguments that are not style options
_DEFAULT_LAYOUT = "circle_packing"  # or "relaxed", "orthogonal"
_DEFAULT_ROTATION = 0.0  # degrees, counterclockwise
_MINIMAL_GAP = 3.0  # smallest default gap, relative to the arc width, except at short strands
# Several diagrams in one figure
_DEFAULT_GRID_ARC_WIDTH = 2.0
_DEFAULT_GRID_GAP = 0.15
_GRID_CELL_SIZE = 2.5  # width and height of the space for one diagram, in inches

# Z-order (stacking) of the plot elements, lower values are drawn first.
_Z_CIRCLES = 0
_Z_ARC_STROKE = 1
_Z_ARC = 2
_Z_ENDPOINT_STROKE_UNDER = 1
_Z_ENDPOINT_UNDER = 2
_Z_ENDPOINT_STROKE_OVER = 3
_Z_ENDPOINT_OVER = 4
_Z_ARROW = 5
_Z_VERTEX = 6
_Z_TEXT = 7
