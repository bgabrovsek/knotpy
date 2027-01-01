"""Save drawings to files.

The style options are the same as in :func:`~knotpy.drawing.draw.draw`.
"""

from __future__ import annotations

__all__ = ["export_pdf", "export_pdf_groups", "save_drawing"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import math
from collections.abc import Iterable
from typing import TYPE_CHECKING

import knotpy.drawing.drawing_defaults as DEFAULTS
from knotpy.drawing.draw import Drawable, draw
from knotpy.drawing.drawing_defaults import DrawingStyle, _check_style
from knotpy.utils.progressbar import bar

if TYPE_CHECKING:
    from typing_extensions import Unpack  # in typing since Python 3.11


def _draw_error_diagram(k: Drawable, error_text: str, ax) -> None:
    """Draw a cross and the error message instead of the diagram."""
    ax.clear()  # remove the unfinished drawing
    ax.plot([0, 1], [0, 1], color="blue", linewidth=2)
    ax.plot([0, 1], [1, 0], color="blue", linewidth=2)
    ax.text(0.5, 0.5, f"Error ({error_text})", ha="center", va="center", fontsize=12, color="red", weight="bold")
    ax.set_title(str(getattr(k, "name", "") or type(k).__name__))
    ax.set_xlim(-0.5, 1.5)
    ax.set_ylim(-0.5, 1.5)
    ax.set_aspect("equal")
    ax.axis("off")


def _draw_or_error(k: Drawable, ax, ignore_errors: bool, options: dict) -> None:
    """Draw the diagram. If ``ignore_errors`` is True, draw the error message if the diagram cannot be drawn."""
    try:
        draw(k, ax=ax, show=False, **options)
    except Exception as error:
        if not ignore_errors:
            raise
        _draw_error_diagram(k, str(error), ax)


def export_pdf(
    diagrams: Drawable | Iterable[Drawable],
    filename: str,
    *,
    layout: str = DEFAULTS._DEFAULT_LAYOUT,
    rotation: float = DEFAULTS._DEFAULT_ROTATION,
    title: bool | str = False,
    show_progress: bool = True,
    ignore_errors: bool = False,
    **style: Unpack[DrawingStyle],
) -> None:
    """Save diagrams or braids to a PDF file, one per page.

    Args:
        diagrams: Diagram or braid, or an iterable of them.
        filename: Path of the PDF file.
        show_progress: If True, show a progress bar if there are at least 10 diagrams.
        ignore_errors: If True, a diagram that cannot be drawn is replaced by a page with the error message.

    For other arguments and the style options, see :func:`~knotpy.drawing.draw.draw`.

    Example:
        >>> import knotpy as kp
        >>> kp.export_pdf(kp.knots(5), "knots.pdf")  # doctest: +SKIP
    """
    _check_style(style, export_pdf)
    options = {"layout": layout, "rotation": rotation, "title": title, **style}

    import matplotlib.pyplot as plt  # imported here to keep the import of knotpy fast
    from matplotlib.backends.backend_pdf import PdfPages

    diagrams = [diagrams] if isinstance(diagrams, Drawable) else list(diagrams)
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
    groups: Iterable[Iterable[Drawable]],
    filename: str,
    *,
    layout: str = DEFAULTS._DEFAULT_LAYOUT,
    rotation: float = DEFAULTS._DEFAULT_ROTATION,
    title: bool | str = False,
    show_progress: bool = True,
    ignore_errors: bool = False,
    **style: Unpack[DrawingStyle],
) -> None:
    """Save groups of diagrams or braids to a PDF file, one group per page. The diagrams of a group are drawn in a grid.

    Args:
        groups: Iterable of groups, where a group is an iterable of diagrams or braids.
        filename: Path of the PDF file.
        show_progress: If True, show a progress bar if there are at least 10 diagrams.
        ignore_errors: If True, a diagram that cannot be drawn is replaced by the error message.

    For other arguments and the style options, see :func:`~knotpy.drawing.draw.draw`.

    Raises:
        TypeError: If a group is a diagram or a braid.

    Example:
        >>> import knotpy as kp
        >>> kp.export_pdf_groups([kp.knots(5), kp.knots(6)], "knots.pdf")  # doctest: +SKIP
    """
    _check_style(style, export_pdf_groups)
    options = {"layout": layout, "rotation": rotation, "title": title, **style}

    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    groups = [groups] if isinstance(groups, Drawable) else list(groups)
    if any(isinstance(group, Drawable) for group in groups):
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
    k: Drawable | Iterable[Drawable],
    filename: str,
    ax=None,
    *,
    layout: str = DEFAULTS._DEFAULT_LAYOUT,
    rotation: float = DEFAULTS._DEFAULT_ROTATION,
    title: bool | str = False,
    rows: int | None = None,
    columns: int | None = None,
    **style: Unpack[DrawingStyle],
) -> None:
    """Save the drawing of a diagram or a braid, or of several of them in a grid, to a file.

    The format is given by the extension, e.g. "png", "pdf", or "svg".

    Args:
        k: Diagram or braid, or an iterable of them, e.g. a knot table.
        filename: Path of the file.
        ax: Matplotlib axes, if given, save the whole figure of the axes.

    For other arguments and the style options, see :func:`~knotpy.drawing.draw.draw`.

    Raises:
        ValueError: If there are no diagrams, or see :func:`~knotpy.drawing.draw.draw`.

    Example:
        >>> import knotpy as kp
        >>> kp.save_drawing(kp.knot("4_1"), "4_1.png")  # doctest: +SKIP
        >>> kp.save_drawing(kp.knots(range(8)), "knots.png", title=True)  # doctest: +SKIP
    """
    _check_style(style, save_drawing)
    options = {"layout": layout, "rotation": rotation, "title": title, "rows": rows, "columns": columns, **style}

    import matplotlib.pyplot as plt

    if ax is not None:
        draw(k, ax=ax, show=False, **options)
        ax.figure.savefig(filename, bbox_inches="tight", pad_inches=0.05, dpi=ax.figure.dpi)
        return

    if not isinstance(k, Drawable):
        k = list(k)
        if not k:
            raise ValueError("There are no diagrams to save")
    draw(k, show=False, **options)  # creates a new figure
    fig = plt.gcf()
    try:
        fig.savefig(filename, bbox_inches="tight", pad_inches=0.05, dpi=fig.dpi)
    finally:
        plt.close(fig)
