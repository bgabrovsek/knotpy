"""Save drawings to files.

The drawing parameters are the same as in :func:`~knotpy.drawing.draw.draw`.
"""

from __future__ import annotations

__all__ = ["export_pdf", "export_pdf_groups", "save_drawing"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import math
from collections.abc import Iterable

import knotpy.drawing.drawing_defaults as DEFAULTS
from knotpy.classes.planardiagram import Diagram
from knotpy.drawing.draw import draw
from knotpy.utils.progressbar import bar


def _draw_error_diagram(k: Diagram, error_text: str, ax) -> None:
    """Draw a cross and the error message instead of the diagram."""
    ax.clear()  # remove the unfinished drawing
    ax.plot([0, 1], [0, 1], color="blue", linewidth=2)
    ax.plot([0, 1], [1, 0], color="blue", linewidth=2)
    ax.text(0.5, 0.5, f"Error ({error_text})", ha="center", va="center", fontsize=12, color="red", weight="bold")
    ax.set_title(str(k.name) if k.name else type(k).__name__)
    ax.set_xlim(-0.5, 1.5)
    ax.set_ylim(-0.5, 1.5)
    ax.set_aspect("equal")
    ax.axis("off")


def _draw_or_error(k: Diagram, ax, ignore_errors: bool, options: dict) -> None:
    """Draw the diagram. If ``ignore_errors`` is True, draw the error message if the diagram cannot be drawn."""
    try:
        draw(k, ax=ax, show=False, **options)
    except Exception as error:
        if not ignore_errors:
            raise
        _draw_error_diagram(k, str(error), ax)


def export_pdf(
    diagrams: Diagram | Iterable[Diagram],
    filename: str,
    rotation=DEFAULTS._DEFAULT_ROTATION,  # degrees, counterclockwise
    # Arc
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    arc_width=DEFAULTS._DEFAULT_ARC_WIDTH,
    arc_style=DEFAULTS._DEFAULT_ARC_STYLE,
    arc_alpha=DEFAULTS._DEFAULT_ARC_ALPHA,
    arc_stroke_color=DEFAULTS._DEFAULT_ARC_STROKE_COLOR,
    arc_stroke_width=DEFAULTS._DEFAULT_ARC_STROKE_WIDTH,
    arc_stroke_alpha=DEFAULTS._DEFAULT_ARC_STROKE_ALPHA,
    gap=None,  # 0.1, larger if it would be hardly visible
    cmap=DEFAULTS._DEFAULT_CMAP,
    # Vertex
    vertex_color=DEFAULTS._DEFAULT_VERTEX_COLOR,
    vertex_size=DEFAULTS._DEFAULT_VERTEX_SIZE,
    vertex_alpha=DEFAULTS._DEFAULT_VERTEX_ALPHA,
    vertex_stroke_color=DEFAULTS._DEFAULT_VERTEX_STROKE_COLOR,
    vertex_stroke_width=DEFAULTS._DEFAULT_VERTEX_STROKE_WIDTH,
    vertex_stroke_alpha=DEFAULTS._DEFAULT_VERTEX_STROKE_ALPHA,
    # Virtual crossing
    virtual_color=DEFAULTS._DEFAULT_VIRTUAL_COLOR,
    virtual_size=DEFAULTS._DEFAULT_VIRTUAL_SIZE,
    virtual_width=DEFAULTS._DEFAULT_VIRTUAL_WIDTH,
    # Arrow
    arrow_color=DEFAULTS._DEFAULT_ARROW_COLOR,
    arrow_width=DEFAULTS._DEFAULT_ARROW_WIDTH,
    arrow_length=DEFAULTS._DEFAULT_ARROW_LENGTH,
    arrow_style=DEFAULTS._DEFAULT_ARROW_STYLE,
    arrow_cap_style=DEFAULTS._DEFAULT_ARROW_CAP_STYLE,
    arrow_position=DEFAULTS._DEFAULT_ARROW_POSITION,
    arrow_alpha=DEFAULTS._DEFAULT_ARROW_ALPHA,
    # Labels
    label_endpoints=DEFAULTS._DEFAULT_LABEL_ENDPOINTS,
    label_arcs=DEFAULTS._DEFAULT_LABEL_ARCS,
    label_nodes=DEFAULTS._DEFAULT_LABEL_NODES,
    label_color=DEFAULTS._DEFAULT_LABEL_COLOR,
    label_font_size=DEFAULTS._DEFAULT_LABEL_FONT_SIZE,
    label_font_family=DEFAULTS._DEFAULT_LABEL_FONT_FAMILY,
    label_horizontal_alignment=DEFAULTS._DEFAULT_LABEL_HORIZONTAL_ALIGNMENT,
    label_vertical_alignment=DEFAULTS._DEFAULT_LABEL_VERTICAL_ALIGNMENT,
    label_alpha=DEFAULTS._DEFAULT_LABEL_ALPHA,
    # Title
    title=DEFAULTS._DEFAULT_TITLE,  # bool or string
    title_color=DEFAULTS._DEFAULT_TITLE_COLOR,
    title_font_size=DEFAULTS._DEFAULT_TITLE_FONT_SIZE,
    title_font_family=DEFAULTS._DEFAULT_TITLE_FONT_FAMILY,
    title_alpha=DEFAULTS._DEFAULT_TITLE_ALPHA,
    # Other
    show_circle_packing=DEFAULTS._DEFAULT_SHOW_CIRCLE_PACKING,
    padding_fraction=DEFAULTS._DEFAULT_PADDING_FRACTION,
    show_axis=DEFAULTS._DEFAULT_SHOW_AXIS,
    show_progress=DEFAULTS._DEFAULT_SHOW_PROGRESS,
    ignore_errors=DEFAULTS._DEFAULT_IGNORE_DRAWING_ERRORS,
    layout=DEFAULTS._DEFAULT_LAYOUT,  # or "relaxed", "orthogonal"
) -> None:
    """Save diagrams to a PDF file, one diagram per page.

    Args:
        diagrams: Diagram or an iterable of diagrams.
        filename: Path of the PDF file.
        show_progress: If True, show a progress bar if there are at least 10 diagrams.
        ignore_errors: If True, a diagram that cannot be drawn is replaced by a page with the error message.

    For other parameters, see :func:`~knotpy.drawing.draw.draw`.

    Example:
        >>> import knotpy as kp
        >>> kp.export_pdf(kp.knots(5), "knots.pdf")  # doctest: +SKIP
    """
    # TODO: minimize the number of arguments by adding **kwargs with non-essential arguments (alpha, ...)
    options = dict(locals())
    for key in ("diagrams", "filename", "show_progress", "ignore_errors"):
        del options[key]

    import matplotlib.pyplot as plt  # imported here to keep the import of knotpy fast
    from matplotlib.backends.backend_pdf import PdfPages

    diagrams = [diagrams] if isinstance(diagrams, Diagram) else list(diagrams)
    if show_progress and len(diagrams) >= 10:
        diagrams = bar(diagrams, comment="exporting to PDF")

    with PdfPages(filename) as pdf:
        for k in diagrams:
            fig, ax = plt.subplots()
            try:
                _draw_or_error(k, ax, ignore_errors, options)
                pdf.savefig(fig, pad_inches=0)
            finally:
                plt.close(fig)


def export_pdf_groups(
    groups: Iterable[Iterable[Diagram]],
    filename: str,
    rotation=DEFAULTS._DEFAULT_ROTATION,  # degrees, counterclockwise
    # Arc
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    arc_width=DEFAULTS._DEFAULT_ARC_WIDTH,
    arc_style=DEFAULTS._DEFAULT_ARC_STYLE,
    arc_alpha=DEFAULTS._DEFAULT_ARC_ALPHA,
    arc_stroke_color=DEFAULTS._DEFAULT_ARC_STROKE_COLOR,
    arc_stroke_width=DEFAULTS._DEFAULT_ARC_STROKE_WIDTH,
    arc_stroke_alpha=DEFAULTS._DEFAULT_ARC_STROKE_ALPHA,
    gap=None,  # 0.1, larger if it would be hardly visible
    cmap=DEFAULTS._DEFAULT_CMAP,
    # Vertex
    vertex_color=DEFAULTS._DEFAULT_VERTEX_COLOR,
    vertex_size=DEFAULTS._DEFAULT_VERTEX_SIZE,
    vertex_alpha=DEFAULTS._DEFAULT_VERTEX_ALPHA,
    vertex_stroke_color=DEFAULTS._DEFAULT_VERTEX_STROKE_COLOR,
    vertex_stroke_width=DEFAULTS._DEFAULT_VERTEX_STROKE_WIDTH,
    vertex_stroke_alpha=DEFAULTS._DEFAULT_VERTEX_STROKE_ALPHA,
    # Virtual crossing
    virtual_color=DEFAULTS._DEFAULT_VIRTUAL_COLOR,
    virtual_size=DEFAULTS._DEFAULT_VIRTUAL_SIZE,
    virtual_width=DEFAULTS._DEFAULT_VIRTUAL_WIDTH,
    # Arrow
    arrow_color=DEFAULTS._DEFAULT_ARROW_COLOR,
    arrow_width=DEFAULTS._DEFAULT_ARROW_WIDTH,
    arrow_length=DEFAULTS._DEFAULT_ARROW_LENGTH,
    arrow_style=DEFAULTS._DEFAULT_ARROW_STYLE,
    arrow_cap_style=DEFAULTS._DEFAULT_ARROW_CAP_STYLE,
    arrow_position=DEFAULTS._DEFAULT_ARROW_POSITION,
    arrow_alpha=DEFAULTS._DEFAULT_ARROW_ALPHA,
    # Labels
    label_endpoints=DEFAULTS._DEFAULT_LABEL_ENDPOINTS,
    label_arcs=DEFAULTS._DEFAULT_LABEL_ARCS,
    label_nodes=DEFAULTS._DEFAULT_LABEL_NODES,
    label_color=DEFAULTS._DEFAULT_LABEL_COLOR,
    label_font_size=DEFAULTS._DEFAULT_LABEL_FONT_SIZE,
    label_font_family=DEFAULTS._DEFAULT_LABEL_FONT_FAMILY,
    label_horizontal_alignment=DEFAULTS._DEFAULT_LABEL_HORIZONTAL_ALIGNMENT,
    label_vertical_alignment=DEFAULTS._DEFAULT_LABEL_VERTICAL_ALIGNMENT,
    label_alpha=DEFAULTS._DEFAULT_LABEL_ALPHA,
    # Title
    title=DEFAULTS._DEFAULT_TITLE,  # bool or string
    title_color=DEFAULTS._DEFAULT_TITLE_COLOR,
    title_font_size=DEFAULTS._DEFAULT_TITLE_FONT_SIZE,
    title_font_family=DEFAULTS._DEFAULT_TITLE_FONT_FAMILY,
    title_alpha=DEFAULTS._DEFAULT_TITLE_ALPHA,
    # Other
    show_circle_packing=DEFAULTS._DEFAULT_SHOW_CIRCLE_PACKING,
    padding_fraction=DEFAULTS._DEFAULT_PADDING_FRACTION,
    show_axis=DEFAULTS._DEFAULT_SHOW_AXIS,
    show_progress=DEFAULTS._DEFAULT_SHOW_PROGRESS,
    ignore_errors=DEFAULTS._DEFAULT_IGNORE_DRAWING_ERRORS,
    layout=DEFAULTS._DEFAULT_LAYOUT,  # or "relaxed", "orthogonal"
) -> None:
    """Save groups of diagrams to a PDF file, one group per page. The diagrams of a group are drawn in a grid.

    Args:
        groups: Iterable of groups, where a group is an iterable of diagrams.
        filename: Path of the PDF file.
        show_progress: If True, show a progress bar if there are at least 10 diagrams.
        ignore_errors: If True, a diagram that cannot be drawn is replaced by the error message.

    For other parameters, see :func:`~knotpy.drawing.draw.draw`.

    Raises:
        TypeError: If a group is a diagram.

    Example:
        >>> import knotpy as kp
        >>> kp.export_pdf_groups([kp.knots(5), kp.knots(6)], "knots.pdf")  # doctest: +SKIP
    """
    # TODO: minimize the number of arguments by adding **kwargs with non-essential arguments (alpha, ...)
    options = dict(locals())
    for key in ("groups", "filename", "show_progress", "ignore_errors"):
        del options[key]

    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    groups = [groups] if isinstance(groups, Diagram) else list(groups)
    if any(isinstance(group, Diagram) for group in groups):
        raise TypeError("groups must be a sequence of sequences of diagrams")
    groups = [list(group) for group in groups]
    if not groups:
        return
    if show_progress and sum(map(len, groups)) >= 10:
        groups = bar(groups, comment="exporting to PDF")

    with PdfPages(filename) as pdf:
        for group in groups:
            cols = max(math.ceil(math.sqrt(len(group))), 1)
            rows = max(math.ceil(len(group) / cols), 1)
            fig, axes = plt.subplots(rows, cols, figsize=(3 * cols, 3 * rows), squeeze=False)
            try:
                for ax in axes.flat[len(group):]:
                    ax.axis("off")
                for k, ax in zip(group, axes.flat):
                    _draw_or_error(k, ax, ignore_errors, options)
                pdf.savefig(fig, bbox_inches="tight", pad_inches=0.05, dpi=fig.dpi)
            finally:
                plt.close(fig)


def save_drawing(
    k: Diagram | Iterable[Diagram],
    filename: str,
    ax=None,
    rotation=DEFAULTS._DEFAULT_ROTATION,  # degrees, counterclockwise
    # Arc
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    arc_width=None,  # 4, or 2 for several diagrams
    arc_style=DEFAULTS._DEFAULT_ARC_STYLE,
    arc_alpha=DEFAULTS._DEFAULT_ARC_ALPHA,
    arc_stroke_color=DEFAULTS._DEFAULT_ARC_STROKE_COLOR,
    arc_stroke_width=DEFAULTS._DEFAULT_ARC_STROKE_WIDTH,
    arc_stroke_alpha=DEFAULTS._DEFAULT_ARC_STROKE_ALPHA,
    gap=None,  # 0.1, or 0.15 for several diagrams, larger if it would be hardly visible
    cmap=DEFAULTS._DEFAULT_CMAP,
    # Vertex
    vertex_color=DEFAULTS._DEFAULT_VERTEX_COLOR,
    vertex_size=DEFAULTS._DEFAULT_VERTEX_SIZE,
    vertex_alpha=DEFAULTS._DEFAULT_VERTEX_ALPHA,
    vertex_stroke_color=DEFAULTS._DEFAULT_VERTEX_STROKE_COLOR,
    vertex_stroke_width=DEFAULTS._DEFAULT_VERTEX_STROKE_WIDTH,
    vertex_stroke_alpha=DEFAULTS._DEFAULT_VERTEX_STROKE_ALPHA,
    # Virtual crossing
    virtual_color=DEFAULTS._DEFAULT_VIRTUAL_COLOR,
    virtual_size=DEFAULTS._DEFAULT_VIRTUAL_SIZE,
    virtual_width=DEFAULTS._DEFAULT_VIRTUAL_WIDTH,
    # Arrow
    arrow_color=DEFAULTS._DEFAULT_ARROW_COLOR,
    arrow_width=DEFAULTS._DEFAULT_ARROW_WIDTH,
    arrow_length=DEFAULTS._DEFAULT_ARROW_LENGTH,
    arrow_style=DEFAULTS._DEFAULT_ARROW_STYLE,
    arrow_cap_style=DEFAULTS._DEFAULT_ARROW_CAP_STYLE,
    arrow_position=DEFAULTS._DEFAULT_ARROW_POSITION,
    arrow_alpha=DEFAULTS._DEFAULT_ARROW_ALPHA,
    # Labels
    label_endpoints=DEFAULTS._DEFAULT_LABEL_ENDPOINTS,
    label_arcs=DEFAULTS._DEFAULT_LABEL_ARCS,
    label_nodes=DEFAULTS._DEFAULT_LABEL_NODES,
    label_color=DEFAULTS._DEFAULT_LABEL_COLOR,
    label_font_size=DEFAULTS._DEFAULT_LABEL_FONT_SIZE,
    label_font_family=DEFAULTS._DEFAULT_LABEL_FONT_FAMILY,
    label_horizontal_alignment=DEFAULTS._DEFAULT_LABEL_HORIZONTAL_ALIGNMENT,
    label_vertical_alignment=DEFAULTS._DEFAULT_LABEL_VERTICAL_ALIGNMENT,
    label_alpha=DEFAULTS._DEFAULT_LABEL_ALPHA,
    # Title
    title=DEFAULTS._DEFAULT_TITLE,  # bool or string
    title_color=DEFAULTS._DEFAULT_TITLE_COLOR,
    title_font_size=DEFAULTS._DEFAULT_TITLE_FONT_SIZE,
    title_font_family=DEFAULTS._DEFAULT_TITLE_FONT_FAMILY,
    title_alpha=DEFAULTS._DEFAULT_TITLE_ALPHA,
    # Other
    show_circle_packing=DEFAULTS._DEFAULT_SHOW_CIRCLE_PACKING,
    padding_fraction=DEFAULTS._DEFAULT_PADDING_FRACTION,
    show_axis=DEFAULTS._DEFAULT_SHOW_AXIS,
    layout=DEFAULTS._DEFAULT_LAYOUT,  # or "relaxed", "orthogonal"
    # Several diagrams
    rows=None,
    columns=None,
) -> None:
    """Save the drawing of a diagram, or of several diagrams in a grid, to a file.

    The format is given by the extension, e.g. "png", "pdf", or "svg".

    Args:
        k: Diagram, or an iterable of diagrams, e.g. a knot table.
        filename: Path of the file.
        ax: Matplotlib axes, if given, save the whole figure of the axes.

    For other parameters, see :func:`~knotpy.drawing.draw.draw`.

    Raises:
        ValueError: If there are no diagrams, or see :func:`~knotpy.drawing.draw.draw`.

    Example:
        >>> import knotpy as kp
        >>> kp.save_drawing(kp.knot("4_1"), "4_1.png")  # doctest: +SKIP
        >>> kp.save_drawing(kp.knots(range(8)), "knots.png", title=True)  # doctest: +SKIP
    """
    options = dict(locals())
    for key in ("k", "filename", "ax"):
        del options[key]

    import matplotlib.pyplot as plt

    if ax is not None:
        draw(k, ax=ax, show=False, **options)
        ax.figure.savefig(filename, bbox_inches="tight", pad_inches=0.05, dpi=ax.figure.dpi)
        return

    if not isinstance(k, Diagram):
        k = list(k)
        if not k:
            raise ValueError("There are no diagrams to save")
    draw(k, show=False, **options)  # creates a new figure
    fig = plt.gcf()
    try:
        fig.savefig(filename, bbox_inches="tight", pad_inches=0.05, dpi=fig.dpi)
    finally:
        plt.close(fig)
