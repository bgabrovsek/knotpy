"""Drawing of diagrams with Matplotlib.

The elements are drawn from a layout, see :mod:`knotpy.drawing.layout_circle_packing`. The under-passing endpoints of
crossings are shortened by a small gap. Nodes and endpoints with the attribute ``_support=True`` are not drawn.
"""

from __future__ import annotations

__all__ = ["draw", "draw_from_layout"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import math
from collections.abc import Hashable, Iterable

import knotpy.drawing.drawing_defaults as DEFAULTS
from knotpy.algorithms.disjoint_union import disjoint_union_decomposition
from knotpy.algorithms.sanity import sanity_check
from knotpy.algorithms.topology import _is_vertex_an_unknot, edges
from knotpy.classes.endpoint import Arc, Endpoint, IngoingEndpoint
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram
from knotpy.drawing._support import _add_support_arcs, _visible
from knotpy.drawing.alignment import align_layouts
from knotpy.drawing.layout_circle_packing import layout_circle_packing
from knotpy.utils.geometry import CircularArc, Segment, middle

# colors of endpoints with integer colors
_std_colors = [
    "tab:blue", "tab:orange", "tab:green", "tab:red", "tab:purple",
    "tab:brown", "tab:pink", "tab:gray", "tab:olive", "tab:cyan",
]


def _current_axes(ax=None):
    """Return ``ax``, or the current axes if it is None."""
    import matplotlib.pyplot as plt  # imported here to keep the import of knotpy fast

    return plt.gca() if ax is None else ax


def _visible_edges(k: Diagram) -> list[list[Endpoint]]:
    """Return the edges (see :func:`~knotpy.algorithms.topology.edges`) without support, joined at support nodes."""
    paths = [path for path in edges(k) if _visible(path[0])]
    result = []
    while paths:
        path = paths.pop(next((i for i, p in enumerate(paths) if _visible(k.nodes[p[0].node])), 0))
        while not _visible(k.nodes[path[-1].node]):
            i, next_path = next(
                ((i, p if p[0].node == path[-1].node else p[::-1]) for i, p in enumerate(paths)
                 if path[-1].node in (p[0].node, p[-1].node)), (None, None)
            )
            if next_path is None:
                break
            path = path + next_path
            del paths[i]
        result.append(path)
    return result


def _endpoint_and_arc_colors(k: Diagram, cmap) -> dict[Endpoint | Arc, tuple]:
    """Return the colors of endpoints and arcs, which change along each edge according to the colormap.

    If ``cmap`` is None, return an empty dictionary.
    """
    if cmap is None:
        return {}
    if isinstance(cmap, str):
        from matplotlib.pyplot import get_cmap
        cmap = get_cmap(cmap)

    colors = {}
    for edge in _visible_edges(k):
        elements = [edge[0]]
        for ep1, ep2 in zip(edge, edge[1:]):
            elements += [frozenset((ep1, ep2)), ep2]
        for i, element in enumerate(elements):
            colors[element] = cmap(i / (len(elements) - 1))
    return colors


def _element_color(*endpoints: Endpoint, default):
    """Return the attribute "color" of the first endpoint that has it, or the default color."""
    color = next((ep.attr["color"] for ep in endpoints if "color" in ep.attr), default)
    return _std_colors[color % len(_std_colors)] if isinstance(color, int) else color


def _sorted_arc(arc: Arc) -> list[Endpoint]:
    """Return the endpoints of the arc in a fixed order."""
    return sorted(arc, key=str)


def _draw_element(ax, element, cut=False, **kwargs) -> None:
    """Draw a circular arc or a segment. The keyword arguments are passed to Matplotlib.

    The ends of a segment are extended by half of the line width, except if ``cut`` is True, i.e. if the segment is
    shortened at an under-passing.
    """
    from matplotlib.lines import Line2D
    from matplotlib.patches import Arc as ArcPatch

    if isinstance(element, CircularArc):
        ax.add_patch(ArcPatch(
            xy=(element.center.real, element.center.imag),
            width=2 * element.radius,
            height=2 * element.radius,
            theta1=math.degrees(element.theta1),
            theta2=math.degrees(element.theta2),
            **kwargs,
        ))
    elif isinstance(element, Segment):
        if cut:
            kwargs["solid_capstyle"] = "butt"
        ax.add_line(Line2D((element.A.real, element.B.real), (element.A.imag, element.B.imag), **kwargs))


def draw_arcs(
    k: Diagram,
    layout: dict,
    arcs_to_draw: Iterable[Arc] | None = None,
    ax=None,
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    arc_width=DEFAULTS._DEFAULT_ARC_WIDTH,
    arc_style=DEFAULTS._DEFAULT_ARC_STYLE,
    arc_alpha=DEFAULTS._DEFAULT_ARC_ALPHA,
    arc_stroke_color=DEFAULTS._DEFAULT_ARC_STROKE_COLOR,
    arc_stroke_width=DEFAULTS._DEFAULT_ARC_STROKE_WIDTH,
    arc_stroke_alpha=DEFAULTS._DEFAULT_ARC_STROKE_ALPHA,
    cmap=DEFAULTS._DEFAULT_CMAP,
) -> None:
    """Draw the arcs. An arc is only the middle part of the strand, see :func:`draw_endpoints` for the other two parts.

    Args:
        k: Diagram.
        layout: Layout of the diagram, arcs that are not in the layout are skipped.
        arcs_to_draw: Arcs, if None, draw all arcs.
        ax: Matplotlib axes, if None, use the current axes.
    """
    ax = _current_axes(ax)
    colors = _endpoint_and_arc_colors(k, cmap)

    for arc in k.arcs if arcs_to_draw is None else arcs_to_draw:
        element = layout.get(arc)
        color = _element_color(*_sorted_arc(arc), default=colors.get(arc, arc_color))
        if arc_stroke_width:
            _draw_element(ax, element, color=arc_stroke_color, linewidth=arc_width + arc_stroke_width * 2,
                          linestyle="solid", alpha=arc_stroke_alpha, zorder=DEFAULTS._Z_ARC_STROKE)
        _draw_element(ax, element, color=color, linewidth=arc_width, linestyle=arc_style, alpha=arc_alpha,
                      zorder=DEFAULTS._Z_ARC)


def draw_endpoints(
    k: Diagram,
    layout: dict,
    endpoints_to_draw: Iterable[Endpoint] | None = None,
    ax=None,
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    arc_width=DEFAULTS._DEFAULT_ARC_WIDTH,
    arc_style=DEFAULTS._DEFAULT_ARC_STYLE,
    arc_alpha=DEFAULTS._DEFAULT_ARC_ALPHA,
    arc_stroke_color=DEFAULTS._DEFAULT_ARC_STROKE_COLOR,
    arc_stroke_width=DEFAULTS._DEFAULT_ARC_STROKE_WIDTH,
    arc_stroke_alpha=DEFAULTS._DEFAULT_ARC_STROKE_ALPHA,
    gap=DEFAULTS._DEFAULT_GAP,
    cmap=DEFAULTS._DEFAULT_CMAP,
) -> None:
    """Draw the parts of the strands between the nodes and the arcs.

    Args:
        k: Diagram.
        layout: Layout of the diagram.
        endpoints_to_draw: Endpoints, if None, draw all endpoints.
        ax: Matplotlib axes, if None, use the current axes.
        gap: Length that is cut off at the under-passing endpoints (even positions) of crossings.
    """
    ax = _current_axes(ax)
    colors = _endpoint_and_arc_colors(k, cmap)

    for ep in k.endpoints if endpoints_to_draw is None else endpoints_to_draw:
        element = layout.get(ep)
        if element is None or not _visible(ep):
            continue

        color = _element_color(ep, default=colors.get(ep, arc_color))
        z, z_stroke = DEFAULTS._Z_ENDPOINT_UNDER, DEFAULTS._Z_ENDPOINT_STROKE_UNDER
        cut = False
        if isinstance(k.nodes[ep.node], Crossing):
            if ep.position % 2:
                z, z_stroke = DEFAULTS._Z_ENDPOINT_OVER, DEFAULTS._Z_ENDPOINT_STROKE_OVER
            elif gap > 0:
                element = element.shorten(gap, side="A")
                cut = True

        if arc_stroke_width:
            _draw_element(ax, element, cut, color=arc_stroke_color, linewidth=arc_width + arc_stroke_width * 2,
                          linestyle="solid", alpha=arc_stroke_alpha, zorder=z_stroke)
        _draw_element(ax, element, cut, color=color, linewidth=arc_width, linestyle=arc_style, alpha=arc_alpha,
                      zorder=z)


def draw_vertices(
    k: Diagram,
    layout: dict,
    vertices_to_draw: Iterable[Hashable] | None = None,
    ax=None,
    vertex_color=DEFAULTS._DEFAULT_VERTEX_COLOR,
    vertex_size=DEFAULTS._DEFAULT_VERTEX_SIZE,
    vertex_alpha=DEFAULTS._DEFAULT_VERTEX_ALPHA,
    vertex_stroke_color=DEFAULTS._DEFAULT_VERTEX_STROKE_COLOR,
    vertex_stroke_width=DEFAULTS._DEFAULT_VERTEX_STROKE_WIDTH,
    vertex_stroke_alpha=DEFAULTS._DEFAULT_VERTEX_STROKE_ALPHA,
) -> None:
    """Draw the vertices as disks.

    Args:
        k: Diagram.
        layout: Layout of the diagram, vertices that are not in the layout are skipped.
        vertices_to_draw: Vertices, if None, draw all vertices except the ones that represent an unknot.
        ax: Matplotlib axes, if None, use the current axes.
    """
    from matplotlib.colors import to_rgba
    from matplotlib.patches import Circle

    ax = _current_axes(ax)
    if vertex_stroke_alpha is None:
        vertex_stroke_alpha = vertex_alpha

    if vertices_to_draw is None:
        vertices_to_draw = [v for v in k.vertices if not _is_vertex_an_unknot(k, v)]

    for v in vertices_to_draw:
        xy = layout.get(v)
        if xy is None:
            continue
        ax.add_patch(Circle(
            xy=(xy.real, xy.imag),
            radius=vertex_size / 2,
            facecolor=to_rgba(vertex_color, vertex_alpha),
            edgecolor=to_rgba(vertex_stroke_color, vertex_stroke_alpha),
            linewidth=vertex_stroke_width,
            zorder=DEFAULTS._Z_VERTEX,
        ))


def _arrow_head_and_tail(k: Diagram, layout: dict, ep: Endpoint, length: float) -> tuple[complex, complex] | None:
    """Return the head and the tail of the arrow on the arc of an ingoing endpoint, or None if the arc is not drawn."""
    arc = k.arcs[ep]
    element = layout.get(arc)
    if element is None:  # the arc of a leaf is drawn by the endpoint at the leaf
        element = next((layout.get(e) for e in arc if k.degree(e.node) == 1), None)
    if element is None or layout.get(ep) is None:
        return None

    # is the start of the element closer to the endpoint?
    end = layout[ep.node] if element is layout[ep] else layout[ep].B
    is_reversed = abs(element.A - end) < abs(element.B - end)

    if isinstance(element, CircularArc):
        angle = length / element.radius
        return element.A, element(element.theta1 + (angle if is_reversed else -angle))

    direction = (element.B - element.A) / element.length() * (-1 if is_reversed else 1)
    return middle(element) + 0.5 * length * direction, middle(element) - 0.5 * length * direction


def draw_arrows(
    k: Diagram,
    layout: dict,
    endpoints_to_draw: Iterable[Endpoint] | None = None,
    ax=None,
    arrow_line_width=DEFAULTS._DEFAULT_ARC_WIDTH,
    arrow_color=DEFAULTS._DEFAULT_ARROW_COLOR,
    arrow_width=DEFAULTS._DEFAULT_ARROW_WIDTH,
    arrow_length=DEFAULTS._DEFAULT_ARROW_LENGTH,
    arrow_style=DEFAULTS._DEFAULT_ARROW_STYLE,
    arrow_cap_style=DEFAULTS._DEFAULT_ARROW_CAP_STYLE,
    arrow_position=DEFAULTS._DEFAULT_ARROW_POSITION,
    arrow_alpha=DEFAULTS._DEFAULT_ARROW_ALPHA,
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    arc_stroke_color=DEFAULTS._DEFAULT_ARC_STROKE_COLOR,
    arc_stroke_width=DEFAULTS._DEFAULT_ARC_STROKE_WIDTH,
    arc_stroke_alpha=DEFAULTS._DEFAULT_ARC_STROKE_ALPHA,
    cmap=DEFAULTS._DEFAULT_CMAP,
) -> None:
    """Draw an arrow on each arc of an oriented diagram.

    Args:
        k: Diagram, in an unoriented diagram there are no arrows.
        layout: Layout of the diagram.
        endpoints_to_draw: Endpoints, if None, consider all endpoints. The arrows are on the arcs of the ingoing ones.
        ax: Matplotlib axes, if None, use the current axes.
        arrow_style: "open" (V-shaped) or "closed" (filled triangle).
        arrow_position: Currently only "middle" is supported.

    Raises:
        ValueError: If the arrow style is not supported.
    """
    from matplotlib.lines import Line2D
    from matplotlib.patches import Polygon

    if arrow_style not in ("open", "closed"):
        raise ValueError(f"Unsupported arrow style: {arrow_style}")
    if arrow_position != "middle":
        return

    ax = _current_axes(ax)
    colors = _endpoint_and_arc_colors(k, cmap)

    for ep in k.endpoints if endpoints_to_draw is None else map(k.endpoint_from_pair, endpoints_to_draw):
        if not isinstance(ep, IngoingEndpoint):
            continue
        arrow = _arrow_head_and_tail(k, layout, ep, arrow_length)
        if arrow is None:
            continue

        head, tail = arrow
        side = 1j * (tail - head) / abs(tail - head) * (arrow_width * 0.5)
        points = [(z.real, z.imag) for z in (tail + side, head, tail - side)]
        color = arrow_color
        if color is None:
            color = _element_color(*_sorted_arc(k.arcs[ep]), default=colors.get(ep, arc_color))

        if arrow_style == "closed":
            # TODO: add stroke
            ax.add_patch(Polygon(points, closed=True, edgecolor="none", facecolor=color, alpha=arrow_alpha, linewidth=0,
                                 zorder=DEFAULTS._Z_ARROW))
            continue

        lines = [tuple(zip(*points[:2])), tuple(zip(*points[1:]))]
        if arc_stroke_width:
            for x, y in lines:
                ax.add_line(Line2D(x, y, color=arc_stroke_color, linewidth=arrow_line_width + 2 * arc_stroke_width,
                                   zorder=DEFAULTS._Z_ENDPOINT_STROKE_UNDER, solid_capstyle=arrow_cap_style,
                                   alpha=arc_stroke_alpha))
        for x, y in lines:
            ax.add_line(Line2D(x, y, color=color, linewidth=arrow_line_width, zorder=DEFAULTS._Z_ARROW,
                               solid_capstyle=arrow_cap_style, alpha=arrow_alpha))


def _add_label(
        ax, position: complex, text: str, label_color, label_font_size, label_font_family,
        label_horizontal_alignment, label_vertical_alignment, label_alpha,
) -> None:
    """Write a text at the position."""
    ax.text(
        position.real, position.imag, text,
        color=label_color,
        fontsize=label_font_size,
        fontfamily=label_font_family,
        horizontalalignment=label_horizontal_alignment,
        verticalalignment=label_vertical_alignment,
        alpha=label_alpha,
        zorder=DEFAULTS._Z_TEXT,
    )


def draw_node_labels(
    k: Diagram,
    layout: dict,
    nodes_to_draw: Iterable[Hashable] | None = None,
    ax=None,
    label_color=DEFAULTS._DEFAULT_LABEL_COLOR,
    label_font_size=DEFAULTS._DEFAULT_LABEL_FONT_SIZE,
    label_font_family=DEFAULTS._DEFAULT_LABEL_FONT_FAMILY,
    label_horizontal_alignment=DEFAULTS._DEFAULT_LABEL_HORIZONTAL_ALIGNMENT,
    label_vertical_alignment=DEFAULTS._DEFAULT_LABEL_VERTICAL_ALIGNMENT,
    label_alpha=DEFAULTS._DEFAULT_LABEL_ALPHA,
) -> None:
    """Write the names of the nodes.

    Args:
        k: Diagram.
        layout: Layout of the diagram, nodes that are not in the layout are skipped.
        nodes_to_draw: Nodes, if None, label all nodes.
        ax: Matplotlib axes, if None, use the current axes.
    """
    ax = _current_axes(ax)
    for node in k.nodes if nodes_to_draw is None else nodes_to_draw:
        if layout.get(node) is not None:
            _add_label(ax, layout[node], str(node), label_color, label_font_size, label_font_family,
                       label_horizontal_alignment, label_vertical_alignment, label_alpha)


def draw_endpoint_labels(
    k: Diagram,
    layout: dict,
    endpoints_to_draw: Iterable[Endpoint] | None = None,
    ax=None,
    label_color=DEFAULTS._DEFAULT_LABEL_COLOR,
    label_font_size=DEFAULTS._DEFAULT_LABEL_FONT_SIZE,
    label_font_family=DEFAULTS._DEFAULT_LABEL_FONT_FAMILY,
    label_horizontal_alignment=DEFAULTS._DEFAULT_LABEL_HORIZONTAL_ALIGNMENT,
    label_vertical_alignment=DEFAULTS._DEFAULT_LABEL_VERTICAL_ALIGNMENT,
    label_alpha=DEFAULTS._DEFAULT_LABEL_ALPHA,
) -> None:
    """Write the names of the endpoints, e.g. "a0", next to the endpoints.

    Args:
        k: Diagram.
        layout: Layout of the diagram.
        endpoints_to_draw: Endpoints, if None, label all endpoints. Endpoints at support nodes are skipped.
        ax: Matplotlib axes, if None, use the current axes.
    """
    ax = _current_axes(ax)
    for ep in k.endpoints if endpoints_to_draw is None else map(k.endpoint_from_pair, endpoints_to_draw):
        if layout.get(ep) is not None and _visible(k.nodes[ep.node]):
            _add_label(ax, middle(layout[ep]), str(ep), label_color, label_font_size, label_font_family,
                       label_horizontal_alignment, label_vertical_alignment, label_alpha)


def _original_arc(k: Diagram, arc: Arc) -> Arc:
    """Return the arc of the diagram without support that contains the given visible arc."""
    ends = []
    for ep in arc:
        while not _visible(k.nodes[ep.node]):
            ep = k.twin(next(e for e in k.endpoints[ep.node] if _visible(e) and e != ep))
        ends.append(ep)
    return frozenset(ends)


def draw_arc_labels(
    k: Diagram,
    layout: dict,
    arcs_to_draw: Iterable[Arc] | None = None,
    ax=None,
    label_color=DEFAULTS._DEFAULT_LABEL_COLOR,
    label_font_size=DEFAULTS._DEFAULT_LABEL_FONT_SIZE,
    label_font_family=DEFAULTS._DEFAULT_LABEL_FONT_FAMILY,
    label_horizontal_alignment=DEFAULTS._DEFAULT_LABEL_HORIZONTAL_ALIGNMENT,
    label_vertical_alignment=DEFAULTS._DEFAULT_LABEL_VERTICAL_ALIGNMENT,
    label_alpha=DEFAULTS._DEFAULT_LABEL_ALPHA,
) -> None:
    """Write the names of the arcs, e.g. "a0,b1", at the middle of the arcs.

    If an arc is subdivided by support nodes, the label is written once, at the longest part.

    Args:
        k: Diagram.
        layout: Layout of the diagram, arcs that are not in the layout are skipped.
        arcs_to_draw: Arcs, if None, label all arcs.
        ax: Matplotlib axes, if None, use the current axes.
    """
    ax = _current_axes(ax)
    elements = {}
    for arc in k.arcs if arcs_to_draw is None else arcs_to_draw:
        if layout.get(arc) is not None:
            elements.setdefault(_original_arc(k, arc), []).append(layout[arc])
    for arc, parts in elements.items():
        longest = max(parts, key=lambda element: element.length())
        text = ",".join(map(str, _sorted_arc(arc)))
        _add_label(ax, middle(longest), text, label_color, label_font_size, label_font_family,
                       label_horizontal_alignment, label_vertical_alignment, label_alpha)


def autoscale_with_padding(ax, pad_frac: float = DEFAULTS._DEFAULT_PADDING_FRACTION) -> None:
    """Fit the axes to the drawing with equal aspect ratio and add padding, a fraction of the width and height."""
    ax.relim()
    ax.autoscale_view()

    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    x_pad, y_pad = (x1 - x0) * pad_frac, (y1 - y0) * pad_frac
    ax.set_xlim(x0 - x_pad, x1 + x_pad)
    ax.set_ylim(y0 - y_pad, y1 + y_pad)
    ax.set_aspect("equal", adjustable="box")


def draw_from_layout(
    k: Diagram,
    layout: dict,
    ax=None,
    # Arc
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    arc_width=DEFAULTS._DEFAULT_ARC_WIDTH,
    arc_style=DEFAULTS._DEFAULT_ARC_STYLE,
    arc_alpha=DEFAULTS._DEFAULT_ARC_ALPHA,
    arc_stroke_color=DEFAULTS._DEFAULT_ARC_STROKE_COLOR,
    arc_stroke_width=DEFAULTS._DEFAULT_ARC_STROKE_WIDTH,
    arc_stroke_alpha=DEFAULTS._DEFAULT_ARC_STROKE_ALPHA,
    gap=DEFAULTS._DEFAULT_GAP,
    cmap=DEFAULTS._DEFAULT_CMAP,
    # Vertex
    vertex_color=DEFAULTS._DEFAULT_VERTEX_COLOR,
    vertex_size=DEFAULTS._DEFAULT_VERTEX_SIZE,
    vertex_alpha=DEFAULTS._DEFAULT_VERTEX_ALPHA,
    vertex_stroke_color=DEFAULTS._DEFAULT_VERTEX_STROKE_COLOR,
    vertex_stroke_width=DEFAULTS._DEFAULT_VERTEX_STROKE_WIDTH,
    vertex_stroke_alpha=DEFAULTS._DEFAULT_VERTEX_STROKE_ALPHA,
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
    padding_fraction=DEFAULTS._DEFAULT_PADDING_FRACTION,
    show_axis=DEFAULTS._DEFAULT_SHOW_AXIS,
    show=DEFAULTS._DEFAULT_SHOW,
) -> None:
    """Draw a diagram from a layout.

    Args:
        k: Diagram.
        layout: Layout of the diagram, see :func:`~knotpy.drawing.layout_circle_packing.layout_circle_packing`.
        ax: Matplotlib axes, if None, create a new figure.

    For other parameters, see :func:`draw`.
    """
    options = dict(locals())
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots()

    def select(*prefixes, exclude=()):
        return {key: value for key, value in options.items() if key.startswith(prefixes) and key not in exclude}

    arcs = select("arc_")
    draw_arcs(k, layout, ax=ax, cmap=cmap, **arcs)
    draw_endpoints(k, layout, ax=ax, gap=gap, cmap=cmap, **arcs)
    draw_arrows(k, layout, ax=ax, cmap=cmap, arc_color=arc_color, **select("arc_stroke_", "arrow_"))
    draw_vertices(k, layout, ax=ax, **select("vertex_"))

    labels = select("label_", exclude=("label_nodes", "label_endpoints", "label_arcs"))
    if label_nodes:
        draw_node_labels(k, layout, ax=ax, **labels)
    if label_endpoints:
        draw_endpoint_labels(k, layout, ax=ax, **labels)
    if label_arcs:
        draw_arc_labels(k, layout, ax=ax, **labels)

    autoscale_with_padding(ax, pad_frac=padding_fraction)

    if title:
        ax.set_title(
            title if isinstance(title, str) else k.name or str(k),
            color=title_color, fontsize=title_font_size, fontfamily=title_font_family, alpha=title_alpha,
        )
    if not show_axis:
        ax.set_axis_off()
    if show:
        plt.show()


def draw(
    k: Diagram,
    ax=None,
    rotation=DEFAULTS._DEFAULT_ROTATION,  # degrees, counterclockwise
    # Arc
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    arc_width=DEFAULTS._DEFAULT_ARC_WIDTH,
    arc_style=DEFAULTS._DEFAULT_ARC_STYLE,
    arc_alpha=DEFAULTS._DEFAULT_ARC_ALPHA,
    arc_stroke_color=DEFAULTS._DEFAULT_ARC_STROKE_COLOR,
    arc_stroke_width=DEFAULTS._DEFAULT_ARC_STROKE_WIDTH,
    arc_stroke_alpha=DEFAULTS._DEFAULT_ARC_STROKE_ALPHA,
    gap=DEFAULTS._DEFAULT_GAP,
    cmap=DEFAULTS._DEFAULT_CMAP,
    # Vertex
    vertex_color=DEFAULTS._DEFAULT_VERTEX_COLOR,
    vertex_size=DEFAULTS._DEFAULT_VERTEX_SIZE,
    vertex_alpha=DEFAULTS._DEFAULT_VERTEX_ALPHA,
    vertex_stroke_color=DEFAULTS._DEFAULT_VERTEX_STROKE_COLOR,
    vertex_stroke_width=DEFAULTS._DEFAULT_VERTEX_STROKE_WIDTH,
    vertex_stroke_alpha=DEFAULTS._DEFAULT_VERTEX_STROKE_ALPHA,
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
    show=DEFAULTS._DEFAULT_SHOW,
) -> None:
    """Draw a diagram.

    Support arcs are added around bridges and cut-vertices, the layout of each connected component is computed by circle
    packing, and the components are drawn side by side.

    Args:
        k: Diagram.
        ax: Matplotlib axes, if None, create a new figure.
        rotation: Rotation in degrees, counterclockwise.
        arc_color: Color of the arcs. The attribute "color" of endpoints (a color or an integer) has priority.
        arc_width: Width of the arcs, similarly ``arc_style`` ("solid", "dashed", ...) and ``arc_alpha`` (transparency).
        arc_stroke_width: Width of the border around the arcs, with ``arc_stroke_color`` and ``arc_stroke_alpha``.
        gap: Length of the gap at under-passings.
        cmap: Name of a Matplotlib colormap (or a colormap), the color changes along each edge or component.
        vertex_color, vertex_size, vertex_alpha: Style of the vertices, and ``vertex_stroke_...`` of their border.
        arrow_style: Style of the arrows in oriented diagrams, "open" or "closed".
        arrow_color: Color of the arrows, by default the color of the arc.
        label_nodes, label_endpoints, label_arcs: If True, write the names of nodes, endpoints, or arcs.
        title: String, or True for the name of the diagram (the notation, if it has no name), or False for no title.
        show_circle_packing: If True, draw also the circles of the circle packing.
        padding_fraction: Padding around the diagram as a fraction of its size.
        show_axis: If True, show the coordinate axes.
        show: If True, show the figure.

    Raises:
        ValueError: If the diagram is not valid.

    Example:
        >>> import knotpy as kp
        >>> kp.draw(kp.knot("4_1"), arc_color="black", show=True)  # doctest: +SKIP
    """
    # TODO: minimize the number of arguments by adding **kwargs with non-essential arguments (alpha, ...)
    options = dict(locals())
    for key in ("k", "ax", "rotation", "show_circle_packing"):
        del options[key]
    import matplotlib.pyplot as plt

    if not sanity_check(k):
        raise ValueError("Diagram is not a valid knotted diagram.")

    supported_k = _add_support_arcs(k)

    pairs = [
        layout_circle_packing(component, rotation=rotation, return_circles=True)
        for component in (disjoint_union_decomposition(supported_k) if len(k) else ())
    ]
    align_layouts(pairs)

    layout, circles = {}, {}
    for component_layout, component_circles in pairs:
        layout |= component_layout
        circles |= component_circles

    if ax is None:
        _, ax = plt.subplots(constrained_layout=True)
    if show_circle_packing:
        _plot_circles(supported_k, circles, ax)

    if title and not isinstance(title, str):
        options["title"] = k.name or str(k)  # without support
    draw_from_layout(supported_k, layout, ax=ax, **options)


def _plot_circles(k: Diagram, circles: dict, ax) -> None:
    """Draw the circles of the circle packing: nodes are blue, arcs are red, and faces are green."""
    from matplotlib.patches import Circle

    for key, circle in circles.items():
        color = "b" if key in k.nodes else "r" if key in k.arcs else "g"
        ax.add_patch(Circle((circle.center.real, circle.center.imag), circle.radius, alpha=0.05, facecolor=color,
                            ls="none", zorder=DEFAULTS._Z_CIRCLES))
