"""Drawing of diagrams with Matplotlib.

The elements are drawn from a layout, see :mod:`knotpy.drawing.layout_circle_packing`,
:mod:`knotpy.drawing.layout_relaxed`, and :mod:`knotpy.drawing.layout_orthogonal`. The under-passing endpoints of
crossings are shortened by a small gap. A virtual crossing has no gaps and is marked by a circle. Nodes and endpoints
with the attribute ``_support=True`` are not drawn.
"""

from __future__ import annotations

__all__ = ["draw", "draw_from_layout"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import cmath
import math
from collections.abc import Hashable, Iterable

import knotpy.drawing.drawing_defaults as DEFAULTS
from knotpy.algorithms.disjoint_union import disjoint_union_decomposition
from knotpy.algorithms.sanity import sanity_check
from knotpy.algorithms.topology import _is_vertex_an_unknot, edges
from knotpy.classes.endpoint import Arc, Endpoint, IngoingEndpoint
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.drawing._support import _add_support_arcs, _visible
from knotpy.drawing.alignment import align_layouts
from knotpy.drawing.layout_circle_packing import layout_circle_packing
from knotpy.drawing.layout_orthogonal import layout_orthogonal
from knotpy.drawing.layout_relaxed import layout_relaxed
from knotpy.utils.geometry import CircularArc, PolySegment, Segment, bounding_box, middle, orient_arc

# colors of endpoints with integer colors
_std_colors = [
    "tab:blue", "tab:orange", "tab:green", "tab:red", "tab:purple",
    "tab:brown", "tab:pink", "tab:gray", "tab:olive", "tab:cyan",
]

# minimal free space around an arrow and minimal distance between arrows, relative to the size of the diagram
_ARROW_SPACE = 0.05
_ARROW_DISTANCE = 0.2

# length by which the parts of strands given by polylines are extended
_OVERLAP = 0.01

# distance between disjoint components, except in circle packing layouts
_COMPONENT_DISTANCE = 1.0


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
    """Draw a circular arc, a segment, or a polyline. The keyword arguments are passed to Matplotlib.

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
    elif isinstance(element, PolySegment):
        first, second, *_ = element.points
        *_, second_last, last = element.points
        # consecutive parts of a strand overlap only slightly, larger overlaps are visible
        end = last + _OVERLAP * (last - second_last) / abs(last - second_last)
        start = first if cut else first + _OVERLAP * (first - second) / abs(first - second)
        points = [start, *element.points, end]
        ax.add_line(Line2D([z.real for z in points], [z.imag for z in points], solid_capstyle="butt",
                           solid_joinstyle="round", snap=False, **kwargs))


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
        gap: Length that is cut off at the under-passing endpoints (even positions) of crossings, or a dictionary with
            the length for each of these endpoints. At most the whole endpoint is cut off.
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
            elif (length := gap[ep] if isinstance(gap, dict) else gap) > 0:
                element = element.shorten(length, side="A")
                cut = True
        elif isinstance(k.nodes[ep.node], VirtualCrossing) and ep.position % 2:
            z = DEFAULTS._Z_ENDPOINT_OVER  # if the strands have different colors, the same one is on top on both sides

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
    arc_width=DEFAULTS._DEFAULT_ARC_WIDTH,
) -> None:
    """Draw the vertices as disks of diameter ``vertex_size * arc_width``.

    Args:
        k: Diagram.
        layout: Layout of the diagram, vertices that are not in the layout are skipped.
        vertices_to_draw: Vertices, if None, draw all vertices except the ones that represent an unknot.
        ax: Matplotlib axes, if None, use the current axes.
    """
    from matplotlib.colors import to_rgba
    from matplotlib.lines import Line2D

    ax = _current_axes(ax)
    if vertex_stroke_alpha is None:
        vertex_stroke_alpha = vertex_alpha

    if vertices_to_draw is None:
        vertices_to_draw = [v for v in k.vertices if not _is_vertex_an_unknot(k, v)]

    for v in vertices_to_draw:
        xy = layout.get(v)
        if xy is None:
            continue
        ax.add_line(Line2D(
            [xy.real], [xy.imag],
            linestyle="none",
            marker="o",
            markersize=vertex_size * arc_width,  # in points, as the width of the arcs
            markerfacecolor=to_rgba(vertex_color, vertex_alpha),
            markeredgecolor=to_rgba(vertex_stroke_color, vertex_stroke_alpha),
            markeredgewidth=vertex_stroke_width,
            clip_on=False,
            zorder=DEFAULTS._Z_VERTEX,
        ))


def _average_color(colors: Iterable) -> tuple[float, float, float]:
    """Return the average of Matplotlib colors as a triple (red, green, blue)."""
    from matplotlib.colors import to_rgb

    channels = zip(*map(to_rgb, colors))
    return tuple(sum(values) / len(values) for values in channels)


def draw_virtual_crossings(
    k: Diagram,
    layout: dict,
    crossings_to_draw: Iterable[Hashable] | None = None,
    ax=None,
    virtual_color=DEFAULTS._DEFAULT_VIRTUAL_COLOR,
    virtual_size=DEFAULTS._DEFAULT_VIRTUAL_SIZE,
    virtual_width=DEFAULTS._DEFAULT_VIRTUAL_WIDTH,
    arc_width=DEFAULTS._DEFAULT_ARC_WIDTH,
    arc_color=DEFAULTS._DEFAULT_ARC_COLOR,
    cmap=DEFAULTS._DEFAULT_CMAP,
) -> None:
    """Draw a circle around each virtual crossing, with diameter ``virtual_size * arc_width``.

    Args:
        k: Diagram.
        layout: Layout of the diagram, crossings that are not in the layout are skipped.
        crossings_to_draw: Virtual crossings, if None, draw all virtual crossings.
        ax: Matplotlib axes, if None, use the current axes.
        virtual_color: Color of the circles, if None, use the average color of the four strands at the crossing.
    """
    from matplotlib.lines import Line2D

    crossings = list(k.virtual_crossings if crossings_to_draw is None else crossings_to_draw)
    if not crossings:
        return

    ax = _current_axes(ax)
    colors = _endpoint_and_arc_colors(k, cmap)
    for crossing in crossings:
        xy = layout.get(crossing)
        if xy is None:
            continue
        color = virtual_color
        if color is None:
            color = _average_color(
                _element_color(ep, default=colors.get(ep, arc_color)) for ep in k.endpoints[crossing]
            )
        ax.add_line(Line2D(
            [xy.real], [xy.imag],
            linestyle="none",
            marker="o",
            markersize=virtual_size * arc_width,  # in points, as the width of the arcs
            markerfacecolor="none",
            markeredgecolor=color,
            markeredgewidth=virtual_width * arc_width,
            clip_on=False,
            zorder=DEFAULTS._Z_VERTEX,
        ))


def _arrow_element(k: Diagram, layout: dict, ep: Endpoint) -> CircularArc | Segment | PolySegment | None:
    """Return the element of the layout with the arrow of an ingoing endpoint, or None if the arc is not drawn."""
    if layout.get(ep) is None:
        return None
    arc = k.arcs[ep]
    if layout.get(arc) is not None:
        return layout[arc]
    # the arc of a leaf is drawn by the endpoint at the leaf
    return next((layout[e] for e in arc if k.degree(e.node) == 1 and layout.get(e) is not None), None)


def _arrow_direction(layout: dict, ep: Endpoint, element: CircularArc | Segment | PolySegment) -> complex:
    """Return the unit tangent vector at the middle of the element, directed towards the endpoint."""
    end = layout[ep.node] if element is layout[ep] else layout[ep].B

    if isinstance(element, CircularArc):
        direction = 1j * cmath.exp(1j * (element.theta1 + 0.5 * element.angle()))  # counterclockwise
        start_point, end_point = element(element.theta1), element(element.theta2)
    elif isinstance(element, PolySegment):
        half = 0.5 * element.length() if element.middle_distance is None else element.middle_distance
        part = element.subpath(0.99 * half, 1.01 * half)
        direction = (part.B - part.A) / abs(part.B - part.A)
        start_point, end_point = element.A, element.B
    else:
        direction = (element.B - element.A) / element.length()
        start_point, end_point = element.A, element.B

    return -direction if abs(start_point - end) < abs(end_point - end) else direction


def _distance(point: complex, element: CircularArc | Segment | PolySegment | complex) -> float:
    """Return the distance from the point to an element of the layout."""
    if isinstance(element, complex):
        return abs(point - element)
    if isinstance(element, PolySegment):
        return min(_distance(point, Segment(a, b)) for a, b in zip(element.points, element.points[1:]))
    if isinstance(element, CircularArc):
        angle = cmath.phase(point - element.center)
        if (angle - element.theta1) % (2 * math.pi) <= element.angle():
            return abs(abs(point - element.center) - element.radius)
    else:
        direction = element.B - element.A
        if 0 < ((point - element.A) * direction.conjugate()).real < abs(direction) ** 2:
            return abs(((point - element.A) * direction.conjugate()).imag) / abs(direction)
    return min(abs(point - element.A), abs(point - element.B))


def _uncrowded_endpoints(k: Diagram, layout: dict, ax, arrow_size: float) -> list[Endpoint]:
    """Return the ingoing endpoints whose arcs get an arrow.

    Each edge or closed component gets an arrow where it has the most free space around. Other arcs get an arrow only if
    it is not close to nodes, other arcs, and other arrows. The size of the arrow is in points.
    """
    arc_names = {arc: _original_arc(k, arc) for arc in k.arcs if all(map(_visible, arc))}
    obstacles = [(None, layout[node]) for node in k.nodes if _visible(k.nodes[node]) and layout.get(node) is not None]
    for arc, name in arc_names.items():
        obstacles += [(name, layout[key]) for key in (arc, *arc) if layout.get(key) is not None]

    # free space around the middles of the arcs
    middles, space = {}, {}
    for arc, name in arc_names.items():
        ep = next((ep for ep in arc if isinstance(ep, IngoingEndpoint)), None)
        element = None if ep is None else _arrow_element(k, layout, ep)
        if element is not None:
            middles[ep] = middle(element)
            space[ep] = min((_distance(middles[ep], g) for other, g in obstacles if other != name), default=math.inf)
    if not middles:
        return []

    bottom_left, top_right = bounding_box([g for _, g in obstacles])
    box = top_right - bottom_left
    size = abs(box)
    # approximate size of the arrow in the units of the layout
    arrow_size *= ax.figure.dpi / 72 * max(box.real / ax.bbox.width, box.imag / ax.bbox.height)
    min_space = max(arrow_size, _ARROW_SPACE * size)
    min_distance = max(3 * arrow_size, _ARROW_DISTANCE * size)

    by_space = sorted(middles, key=lambda ep: -round(space[ep], 6))
    edge_of = {ep: i for i, edge in enumerate(_visible_edges(k)) for ep in edge}
    result = list({edge_of[ep]: ep for ep in reversed(by_space)}.values())
    for ep in by_space:
        if space[ep] >= min_space and all(abs(middles[ep] - middles[other]) >= min_distance for other in result):
            result.append(ep)
    return result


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
    """Draw arrows on the arcs of an oriented diagram.

    Each edge or closed component has at least one arrow, arcs where arrows would be crowded have none.

    Args:
        k: Diagram, in an unoriented diagram there are no arrows.
        layout: Layout of the diagram.
        endpoints_to_draw: Endpoints, an arrow is drawn on the arc of each ingoing one. If None, choose arcs where the
            arrows are not crowded.
        ax: Matplotlib axes, if None, use the current axes.
        arrow_line_width: Width of the arcs, the unit for ``arrow_length`` and ``arrow_width``.
        arrow_style: "open" (V-shaped) or "closed" (filled triangle).
        arrow_position: Currently only "middle" is supported.

    Raises:
        ValueError: If the arrow style is not supported.
    """
    from matplotlib.lines import Line2D
    from matplotlib.markers import MarkerStyle
    from matplotlib.path import Path

    if arrow_style not in ("open", "closed"):
        raise ValueError(f"Unsupported arrow style: {arrow_style}")
    if arrow_position != "middle":
        return

    ax = _current_axes(ax)
    colors = _endpoint_and_arc_colors(k, cmap)

    if endpoints_to_draw is None:
        endpoints_to_draw = _uncrowded_endpoints(k, layout, ax, max(arrow_length, arrow_width) * arrow_line_width)

    is_closed = arrow_style == "closed"
    # end, head, and end of an arrow directed to the right, scaled by 2
    points = [complex(-arrow_length, arrow_width), complex(arrow_length, 0), complex(-arrow_length, -arrow_width)]

    for ep in map(k.endpoint_from_pair, endpoints_to_draw):
        element = _arrow_element(k, layout, ep) if isinstance(ep, IngoingEndpoint) else None
        if element is None:
            continue

        direction = _arrow_direction(layout, ep, element)
        rotated = [z * direction for z in points]
        path = Path([(z.real, z.imag) for z in rotated + rotated[:1] * is_closed], closed=is_closed)
        # the largest coordinate of a marker is scaled to 0.5
        marker_size = max(max(abs(z.real), abs(z.imag)) for z in rotated) * arrow_line_width
        marker = MarkerStyle(path, fillstyle="full" if is_closed else "none", capstyle=arrow_cap_style,
                             joinstyle="round")
        position = middle(element)
        color = arrow_color
        if color is None:
            color = _element_color(*_sorted_arc(k.arcs[ep]), default=colors.get(ep, arc_color))

        def add_arrow(color, line_width, alpha, zorder):
            ax.add_line(Line2D([position.real], [position.imag], linestyle="none", marker=marker, color=color,
                               markersize=marker_size, markeredgewidth=line_width, alpha=alpha,
                               clip_on=False, zorder=zorder))

        if is_closed:
            # TODO: add stroke
            add_arrow(color, 0, arrow_alpha, DEFAULTS._Z_ARROW)
            continue
        if arc_stroke_width:
            add_arrow(arc_stroke_color, arrow_line_width + 2 * arc_stroke_width, arc_stroke_alpha,
                      DEFAULTS._Z_ENDPOINT_STROKE_UNDER)
        add_arrow(color, arrow_line_width, arrow_alpha, DEFAULTS._Z_ARROW)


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


def _minimal_gap(layout: dict, ax, arc_width: float, padding_fraction: float) -> float:
    """Return the smallest default gap, which is relative to the arc width, in the units of the layout."""
    bottom_left, top_right = bounding_box([element for element in layout.values() if element is not None])
    box = (top_right - bottom_left) * (1 + 2 * padding_fraction)
    unit = ax.figure.dpi / 72 * max(box.real / ax.bbox.width, box.imag / ax.bbox.height)  # size of a point
    return DEFAULTS._MINIMAL_GAP * arc_width * unit


def _largest_wide_gap(k: Diagram, layout: dict, ep: Endpoint) -> float:
    """Return the largest length to which the gap at the endpoint can be widened, so that the strand stays visible.

    This is a sixth of the strand up to the next crossing, or a quarter of the strand up to a vertex, where support
    nodes are skipped.
    """
    length = 0.0
    while True:
        arc, twin = k.arcs[ep], k.twin(ep)
        length += sum(layout[key].length() for key in (arc, ep, twin) if layout.get(key) is not None)
        if _visible(k.nodes[twin.node]):
            return length / (6 if isinstance(k.nodes[twin.node], (Crossing, VirtualCrossing)) else 4)
        ep = next(e for e in k.endpoints[twin.node] if e != twin and _visible(e))


def _widen_gaps(k: Diagram, layout: dict, gap: float, minimal_gap: float) -> tuple[dict, dict[Endpoint, float]]:
    """Return the layout and the gaps at the under-passing endpoints, which are at least ``minimal_gap`` if possible.

    At short strands, the gaps can be smaller, see :func:`_largest_wide_gap`. If an endpoint is shorter than the gap, the
    rest is cut off from its arc in the returned layout.
    """
    layout = dict(layout)
    gaps = {}
    for crossing in k.crossings:
        for ep in k.endpoints[crossing][::2]:
            element, arc = layout.get(ep), k.arcs[ep]
            if element is None:
                continue
            gaps[ep] = max(gap, min(minimal_gap, _largest_wide_gap(k, layout, ep)))
            rest = gaps[ep] - element.length()
            if gaps[ep] > gap and rest > 0 and isinstance(layout.get(arc), (CircularArc, Segment)):
                if isinstance(layout[arc], Segment):  # its ends are extended by half of the line width
                    rest += 0.5 * minimal_gap / DEFAULTS._MINIMAL_GAP
                rest = min(rest, layout[arc].length() / 2)
                layout[arc] = orient_arc(layout[arc], start_point=element.B).shorten(rest, side="A")
    return layout, gaps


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
    padding_fraction=DEFAULTS._DEFAULT_PADDING_FRACTION,
    show_axis=DEFAULTS._DEFAULT_SHOW_AXIS,
    show=DEFAULTS._DEFAULT_SHOW,
) -> None:
    """Draw a diagram from a layout.

    Args:
        k: Diagram.
        layout: Layout of the diagram, see :func:`~knotpy.drawing.layout_circle_packing.layout_circle_packing`,
            :func:`~knotpy.drawing.layout_relaxed.layout_relaxed`, and
            :func:`~knotpy.drawing.layout_orthogonal.layout_orthogonal`.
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
    draw_arrows(k, layout, ax=ax, cmap=cmap, arc_color=arc_color, arrow_line_width=arc_width,
                **select("arc_stroke_", "arrow_"))
    draw_vertices(k, layout, ax=ax, arc_width=arc_width, **select("vertex_"))
    draw_virtual_crossings(k, layout, ax=ax, cmap=cmap, arc_color=arc_color, arc_width=arc_width, **select("virtual_"))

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


# functions that return the layout of a connected diagram without support arcs
_LAYOUTS = {"relaxed": layout_relaxed, "orthogonal": layout_orthogonal}


def _components(k: Diagram) -> list[Diagram]:
    """Return the disjoint components of the diagram."""
    return disjoint_union_decomposition(k) if len(k) else []


def _circle_packing_of_components(k: Diagram, rotation: float) -> tuple[dict, dict]:
    """Return the circle packing layout and the circles of a diagram with support arcs, with components side by side."""
    pairs = [layout_circle_packing(component, rotation=rotation, return_circles=True) for component in _components(k)]
    align_layouts(pairs)

    layout, circles = {}, {}
    for component_layout, component_circles in pairs:
        layout |= component_layout
        circles |= component_circles
    return layout, circles


def _grid_size(n: int, rows: int | None, columns: int | None) -> tuple[int, int]:
    """Return the number of rows and columns of a grid for ``n`` diagrams, where None means automatic.

    An automatic grid has one row for up to 5 diagrams, then 5 columns, and it is a square for more than 25 diagrams.
    """
    if any(size is not None and size < 1 for size in (rows, columns)):
        raise ValueError("The numbers of rows and columns must be positive")
    if columns is None:
        columns = min(n, max(5, math.ceil(math.sqrt(n)))) if rows is None else math.ceil(n / rows)
    if rows is None:
        rows = math.ceil(n / columns)
    if rows * columns < n:
        raise ValueError(f"{n} diagrams do not fit in a grid with {rows} rows and {columns} columns")
    return rows, columns


def _draw_grid(diagrams: list[Diagram], rows: int | None, columns: int | None, options: dict) -> None:
    """Draw the diagrams in a grid in a new figure. The options are the arguments of :func:`draw`."""
    import matplotlib.pyplot as plt

    if not all(isinstance(k, Diagram) for k in diagrams):
        raise TypeError("Only a diagram or an iterable of diagrams can be drawn")
    if not diagrams:
        return
    rows, columns = _grid_size(len(diagrams), rows, columns)

    options = dict(options)
    show = options.pop("show")
    if options["arc_width"] is None:
        options["arc_width"] = DEFAULTS._DEFAULT_GRID_ARC_WIDTH

    size = DEFAULTS._GRID_CELL_SIZE
    fig, axes = plt.subplots(rows, columns, figsize=(size * columns, size * rows), squeeze=False,
                             constrained_layout=True)
    try:
        for ax in axes.flat[len(diagrams):]:
            ax.set_axis_off()
        for k, ax in zip(diagrams, axes.flat):
            _draw_diagram(k, ax, DEFAULTS._DEFAULT_GRID_GAP, **options)
    except Exception:
        plt.close(fig)  # do not leave an unfinished figure
        raise
    if show:
        plt.show()


def draw(
    k: Diagram | Iterable[Diagram],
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
    show=DEFAULTS._DEFAULT_SHOW,
    layout=DEFAULTS._DEFAULT_LAYOUT,  # or "relaxed", "orthogonal"
    # Several diagrams
    rows=None,
    columns=None,
) -> None:
    """Draw a diagram, or several diagrams in a grid.

    The layout of each connected component is computed separately and the components are drawn side by side.

    Args:
        k: Diagram, or an iterable of diagrams, e.g. a knot table.
        ax: Matplotlib axes, if None, create a new figure. Several diagrams are always drawn in a new figure.
        rotation: Rotation in degrees, counterclockwise.
        arc_color: Color of the arcs. The attribute "color" of endpoints (a color or an integer) has priority.
        arc_width: Width of the arcs, similarly ``arc_style`` ("solid", "dashed", ...) and ``arc_alpha`` (transparency).
            The default width is 4, or 2 if several diagrams are drawn.
        arc_stroke_width: Width of the border around the arcs, with ``arc_stroke_color`` and ``arc_stroke_alpha``.
        gap: Length of the gap at under-passings, in the units of the layout. By default, it is 0.1, or 0.15 if several
            diagrams are drawn, and where this is less than 3 arc widths, it is widened to 3 arc widths, or less at short
            strands. In the orthogonal layout, where the distance between parallel strands is at least 1, larger values
            than 0.3 have the same effect as 0.3.
        cmap: Name of a Matplotlib colormap (or a colormap), the color changes along each edge or component.
        vertex_size: Diameter of the vertices relative to the width of the arcs, e.g. 2.5 for 2.5 times the arc width.
        vertex_color, vertex_alpha: Style of the vertices, and ``vertex_stroke_...`` of their border.
        virtual_size: Diameter of the circles around virtual crossings relative to the width of the arcs.
        virtual_width: Line width of these circles relative to the width of the arcs.
        virtual_color: Color of these circles, by default the average color of the four strands at the crossing.
        arrow_style: Style of the arrows in oriented diagrams, "open" or "closed".
        arrow_length, arrow_width: Size of the arrows relative to the width of the arcs.
        arrow_color: Color of the arrows, by default the color of the arc.
        label_nodes, label_endpoints, label_arcs: If True, write the names of nodes, endpoints, or arcs.
        title: String, or True for the name of the diagram (the notation, if it has no name), or False for no title.
        show_circle_packing: If True, draw also the circles of the circle packing.
        padding_fraction: Padding around the diagram as a fraction of its size.
        show_axis: If True, show the coordinate axes.
        show: If True, show the figure.
        layout: Positions of nodes and shapes of arcs:

            - "circle_packing": circular arcs, parts of large diagrams can be very small,
            - "relaxed": smooth curves with more even distances, slower,
            - "orthogonal": horizontal and vertical segments with rounded corners, for nodes of degree at most 4.
        rows, columns: Size of the grid for several diagrams. By default, it is chosen from the number of diagrams. If
            only one of them is given, the other one is as small as possible.

    Raises:
        ValueError: If the diagram is not valid, or if the layout is not known or not suitable for the diagram, or if
            the diagrams do not fit in the grid, or if ``ax`` is given for several diagrams.
        TypeError: If an element of the iterable is not a diagram.

    Example:
        >>> import knotpy as kp
        >>> kp.draw(kp.knot("4_1"), arc_color="black", show=True)  # doctest: +SKIP
        >>> kp.draw(kp.knot("12a_300"), layout="relaxed", show=True)  # doctest: +SKIP
        >>> kp.draw(kp.knots(range(8)), title=True, show=True)  # doctest: +SKIP
        >>> kp.draw(kp.knots(7), columns=4, show=True)  # doctest: +SKIP
    """
    # TODO: minimize the number of arguments by adding **kwargs with non-essential arguments (alpha, ...)
    options = dict(locals())
    for key in ("k", "ax", "rotation", "show_circle_packing", "layout", "rows", "columns"):
        del options[key]

    if not isinstance(k, Diagram):
        if ax is not None:
            raise ValueError("Several diagrams cannot be drawn on the given axes")
        options |= {"rotation": rotation, "show_circle_packing": show_circle_packing, "layout": layout}
        _draw_grid(list(k), rows, columns, options)
        return

    if arc_width is None:
        options["arc_width"] = DEFAULTS._DEFAULT_ARC_WIDTH
    _draw_diagram(k, ax, DEFAULTS._DEFAULT_GAP, rotation, layout, show_circle_packing, **options)


def _draw_diagram(
    k: Diagram, ax, default_gap: float, rotation: float, layout: str, show_circle_packing: bool, **options
) -> None:
    """Draw one diagram. The options are the arguments of :func:`draw_from_layout`.

    If the option "gap" is None, the gap is ``default_gap``, or larger if it would be too small for the arc width.
    """
    import matplotlib.pyplot as plt

    if not sanity_check(k):
        raise ValueError("Diagram is not a valid knotted diagram.")

    if layout not in ("circle_packing", *_LAYOUTS):
        raise ValueError(f"Unknown layout: {layout}")
    if show_circle_packing and layout != "circle_packing":
        raise ValueError('Circles can only be shown with layout="circle_packing"')

    circles = {}
    if layout == "circle_packing":
        k_to_draw = _add_support_arcs(k)
        elements, circles = _circle_packing_of_components(k_to_draw, rotation)
    else:
        k_to_draw = k
        pairs = [(_LAYOUTS[layout](component, rotation=rotation), {}) for component in _components(k)]
        align_layouts(pairs, gap=_COMPONENT_DISTANCE)
        elements = {key: element for component_layout, _ in pairs for key, element in component_layout.items()}

    if ax is None:
        _, ax = plt.subplots(constrained_layout=True)
    if show_circle_packing:
        _plot_circles(k_to_draw, circles, ax)

    if options["title"] and not isinstance(options["title"], str):
        options["title"] = k.name or str(k)  # without support
    if options["gap"] is None:
        options["gap"] = default_gap
        if elements:
            minimal_gap = _minimal_gap(elements, ax, options["arc_width"], options["padding_fraction"])
            if layout == "orthogonal":  # all strands are long enough for equal gaps
                options["gap"] = max(default_gap, minimal_gap)
            else:
                elements, options["gap"] = _widen_gaps(k_to_draw, elements, default_gap, minimal_gap)
    draw_from_layout(k_to_draw, elements, ax=ax, **options)


def _plot_circles(k: Diagram, circles: dict, ax) -> None:
    """Draw the circles of the circle packing: nodes are blue, arcs are red, and faces are green."""
    from matplotlib.patches import Circle

    for key, circle in circles.items():
        color = "b" if key in k.nodes else "r" if key in k.arcs else "g"
        ax.add_patch(Circle((circle.center.real, circle.center.imag), circle.radius, alpha=0.05, facecolor=color,
                            ls="none", zorder=DEFAULTS._Z_CIRCLES))
