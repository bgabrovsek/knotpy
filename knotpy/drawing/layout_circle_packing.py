"""Layouts of diagrams by circle packing.

A layout is a dictionary, where the keys are nodes, endpoints, and arcs of the diagram, and the values are points,
circular arcs, and segments. An arc is drawn in three parts, by the element of the arc and the elements of its two
endpoints, which start at the nodes.

See https://katlas.org/wiki/Drawing_Planar_Diagrams.
"""

from __future__ import annotations

__all__ = ["layout_circle_packing"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import cmath
import math
from collections import defaultdict
from collections.abc import Hashable
from itertools import chain

from knotpy.algorithms.disjoint_union import number_of_disjoint_components
from knotpy.algorithms.sanity import sanity_check
from knotpy.algorithms.topology import bridges, is_unknot, kinks, leafs, loops
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, Vertex, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.drawing._support import _visible
from knotpy.drawing.alignment import canonically_rotate_circles
from knotpy.utils.circlepack import circle_pack
from knotpy.utils.geometry import (
    Circle, CircularArc, Line, Segment, angle_between, arc_from_circle_and_points, bisect, middle, orient_arc,
    perpendicular_arc, perpendicular_arc_through_point, split,
)

external_node_radius = 1.0  # radius of external circles corresponding to nodes
external_arc_radius = 0.5  # radius of external circles corresponding to arcs


def _is_bridge_graph(k: Diagram) -> bool:
    """Return True if the diagram consists of two leaves connected by an arc."""
    return len(k) == 2 and len(k.arcs) == 1 and all(k.degree(node) == 1 for node in k.nodes)


def _sort_geometric_arcs(
    arc1: CircularArc | Segment, arc2: CircularArc | Segment, circle1: Circle, circle2: Circle
) -> tuple[CircularArc | Segment, CircularArc | Segment]:
    """Return the arcs in such order that the first one is closer to ``circle1`` and the second one to ``circle2``.

    Raises:
        ValueError: If the same arc is closer to both circles.
    """

    def closer(point):
        distance1, distance2 = (min(abs(arc.A - point), abs(arc.B - point)) for arc in (arc1, arc2))
        return arc1 if distance1 < distance2 else arc2

    first, second = closer(circle1.center), closer(circle2.center)
    if first is second:
        raise ValueError("layout_circle_packing: cannot sort the arcs")
    return first, second


def _external_face(k: Diagram, faces: list[tuple[Endpoint, ...]]) -> tuple[Endpoint, ...]:
    """Return the face that contains the endpoints with the attribute "outer" or "external", by default a longest face.

    Raises:
        ValueError: If there is no such face.
    """
    endpoints = [ep for ep in k.endpoints if ep.attr.get("outer") or ep.attr.get("external")]
    if not endpoints:
        return min(faces, key=lambda face: (-len(face), face))

    external_faces = [face for face in faces if set(face).issuperset(endpoints)]
    if len(external_faces) != 1:
        raise ValueError("Circle packing layout failed: the external endpoints do not determine a face")
    return external_faces[0]


def circle_packing(k: Diagram) -> dict[Hashable, Circle]:
    """Return the circle packing of a diagram, where nodes, arcs, and faces (except the external one) are circles.

    The circle of an arc is tangent to the circles of its nodes and faces, the circle of a node is tangent to the
    circles of its arcs and faces.

    Args:
        k: Connected diagram without kinks, loops, bridges, and cut-vertices. The external face can be given by the
            attribute ``external=True`` (or ``outer=True``) of its endpoints, by default it is a longest face.

    Raises:
        ValueError: If the diagram is not suitable for circle packing.
    """
    for name, obstructions in (("kinks", kinks(k)), ("loops", loops(k)), ("bridges", bridges(k)),
                               ("disjoint components", number_of_disjoint_components(k) > 1)):
        if obstructions:
            raise ValueError(f"Circle packing layout failed: the diagram contains {name}")

    faces = list(k.faces)
    external_face = _external_face(k, faces)
    faces.remove(external_face)

    arc_of = {ep: arc for arc in k.arcs for ep in arc}
    face_of = {ep: face for face in faces for ep in face}

    external_circles = {ep.node: external_node_radius for ep in external_face}
    external_circles |= {arc_of[ep]: external_arc_radius for ep in external_face}

    # neighbours of the circles in cyclic order
    internal_circles = {face: list(chain(*((arc_of[ep], ep.node) for ep in face))) for face in faces}
    internal_circles |= {
        node: list(chain(*((arc_of[ep], face_of[ep]) for ep in k.nodes[node])))
        for node in k.nodes if node not in external_circles
    }
    internal_circles |= {
        arc: [face_of[ep1], ep0.node, face_of[ep0], ep1.node]
        for arc in k.arcs if arc not in external_circles for ep0, ep1 in (arc,)
    }

    try:
        circles = circle_pack(internal=internal_circles, external=external_circles)
    except KeyError as error:  # not all circles can be placed
        raise ValueError("Circle packing layout failed: the diagram contains cut-vertices") from error

    # conjugate, since the packing is in CW order
    return {key: Circle(center.conjugate(), radius) for key, (center, radius) in circles.items()}


def _layout_arcs(k: Diagram, circles: dict, layout: dict) -> None:
    """Add the visible arcs to the layout, an arc connects the tangent points of its circle with the node circles."""
    # TODO: if the endpoints have different colors, split the arc in half by bisect()
    for arc in k.arcs:
        ep1, ep2 = arc
        if _visible(ep1) and _visible(ep2):
            layout[arc] = perpendicular_arc(circles[arc], circles[ep1.node], circles[ep2.node])


def _smooth_pair(k: Diagram, endpoints: list[Endpoint], circles: dict) -> tuple[Endpoint, Endpoint] | tuple:
    """Return the two endpoints of a vertex that are drawn as one smooth arc, or an empty tuple if there are none.

    These are, in this order, the only two visible endpoints, two endpoints of the same color, two endpoints next to a
    removed leaf, or, at a trivalent vertex, two endpoints with an angle that is at least 20 % larger than the others.
    """
    pairs = [tuple(ep for ep in endpoints if _visible(ep))]

    for attribute in ("color", "_leaf_adjacent"):
        groups = defaultdict(list)
        for ep in endpoints:
            groups[ep.attr.get(attribute)].append(ep)
        pairs += [tuple(group) for group in groups.values()]

    if len(endpoints) == 3:
        z = [circles[k.arcs[ep]].center for ep in endpoints]
        center = circles[endpoints[0].node].center
        angles = [angle_between(z[i], center, z[(i + 1) % 3]) for i in range(3)]
        _, second, largest = sorted(angles)
        if largest > 1.2 * second:
            i = angles.index(largest)
            pairs.append((endpoints[i], endpoints[(i + 1) % 3]))

    return next((pair for pair in pairs if len(pair) == 2 and all(_visible(ep) for ep in pair)), ())


def _layout_endpoints(k: Diagram, circles: dict, layout: dict) -> None:
    """Add the nodes and the visible endpoints to the layout.

    At a crossing, the over-arc and the under-arc are circular arcs, split at their intersection. At a vertex, two
    endpoints can form a smooth arc, see :func:`_smooth_pair`, the vertex is then moved to the middle of the arc.
    """
    for node in k.nodes:
        circle = circles[node]
        endpoints = k.endpoints[node]
        arc_circles = [circles[arc] for arc in k.arcs[node]]

        if isinstance(k.nodes[node], (Crossing, VirtualCrossing)):
            under_arc = perpendicular_arc(circle, arc_circles[0], arc_circles[2])
            over_arc = perpendicular_arc(circle, arc_circles[1], arc_circles[3])
            point = over_arc * under_arc
            if not isinstance(point, complex):
                point = sum(point) / len(point)

            for g_arc, i, j in ((under_arc, 0, 2), (over_arc, 1, 3)):
                layout[endpoints[i]], layout[endpoints[j]] = _sort_geometric_arcs(
                    *split(g_arc, point), arc_circles[i], arc_circles[j]
                )
        else:
            point = circle.center
            pair = _smooth_pair(k, endpoints, circles)

            if pair:
                circle1, circle2 = (arc_circles[endpoints.index(ep)] for ep in pair)
                smooth_arc = perpendicular_arc(circle, circle1, circle2)
                point = middle(smooth_arc)
                layout[pair[0]], layout[pair[1]] = _sort_geometric_arcs(*bisect(smooth_arc), circle1, circle2)

            for ep, arc_circle in zip(endpoints, arc_circles):
                if ep not in pair and _visible(ep):
                    boundary_point = (arc_circle * circle)[0]
                    layout[ep] = perpendicular_arc_through_point(circle, boundary_point, point)

        layout[node] = point

        # the elements start at the node
        for ep in endpoints:
            if layout[ep] is not None:
                layout[ep] = orient_arc(layout[ep], start_point=point)


def _preprocess_knot(k: Diagram) -> Diagram:
    """Return a copy of the diagram without leaves and without kinks at crossings with the attribute "_fixed".

    A crossing adjacent to a leaf becomes a vertex. The removed parts are stored in attributes, so that they can be
    added to the layout, see :func:`_post_process_layout`.
    """
    k = k.copy()

    # At the moment, "_fixed" is not set anywhere, kinks are drawn by support arcs.
    while fixed_kinks := [ep for ep in kinks(k) if "_fixed" in k.nodes[ep.node].attr]:
        node, position = fixed_kinks[0]
        crossing = k.nodes[node]
        ep1, ep2 = crossing[(position + 1) % 4], crossing[(position + 2) % 4]
        del k._nodes[node]
        k.set_arc((ep1, ep2), _kink=node)

    for leaf in leafs(k):
        ep = k.nodes[leaf][0]
        node = ep.node
        if isinstance(k.nodes[node], (Crossing, VirtualCrossing)):
            k.convert_node(node_for_converting=node, node_type=Vertex)
        k.nodes[node].attr["_leaf_ep"] = ep

        # the endpoints that should form a smooth arc
        degree = k.degree(node)
        if 3 <= degree <= 4:
            for step in (-1, 1):
                k.endpoints[node, (ep.position + step) % degree].attr["_leaf_adjacent"] = leaf

        k.remove_node(node_for_removing=leaf, remove_incident_endpoints=True)

    return k


def _shorter_arc(arc: CircularArc) -> CircularArc:
    """Return the shorter of the arc and its complementary arc."""
    return min(arc, -arc, key=lambda a: a.length())


def _insert_kink(k: Diagram, layout: dict, circles: dict, crossing: Hashable, circle: Circle) -> None:
    """Add a removed kink to the layout. The kink is drawn on the arc that replaced it, inside the circle of the arc."""
    # the inner endpoint of the kink, its twin, and the adjacent endpoints a and b
    ep = next(iter(kinks(k, crossing)))
    twin_ep = k.twin(ep)
    ep_a, ep_b = (k.endpoints[crossing, (ep.position + step) % 4] for step in (1, 2))
    circle_a, circle_b = circles[k.twin(ep_a).node], circles[k.twin(ep_b).node]

    # the arc from a to b, on which the kink should lie
    ab_arc = orient_arc(perpendicular_arc(circle, circle_a, circle_b), start_point=circle_a.center)
    perpendicular = 1j * (ab_arc.B - ab_arc.A) / abs(ab_arc.B - ab_arc.A)
    is_convex = isinstance(ab_arc, CircularArc) and ((middle(ab_arc) - ab_arc.center) / perpendicular).real > 0
    # TODO: choose this point so that it makes sense for small/large inner/external kinks
    point = middle(ab_arc) + circle.radius * (0.4 if is_convex else 0.25) * perpendicular  # position of the crossing

    arc_a = orient_arc(perpendicular_arc_through_point(circle, ab_arc.A, point), start_point=point)
    arc_b = orient_arc(perpendicular_arc_through_point(circle, ab_arc.B, point), start_point=point)

    # continue both arcs up to the line through their centers
    full_a, full_b = Circle(arc_a.center, arc_a.radius), Circle(arc_b.center, arc_b.radius)
    centers = Line(arc_a.center, arc_b.center)
    end_a = min(full_a * centers, key=lambda z: abs(point - z))
    end_b = min(full_b * centers, key=lambda z: abs(point - z))
    arc_ep = orient_arc(_shorter_arc(arc_from_circle_and_points(full_b, arc_b.A, end_b)), start_point=point)
    arc_twin_ep = orient_arc(_shorter_arc(arc_from_circle_and_points(full_a, arc_a.A, end_a)), start_point=point)

    # shorten the arcs if they are too long
    # TODO: 0.75 should be a global parameter
    if (difference := arc_ep.length() - 0.75 * arc_a.length()) > 0:
        arc_ep = arc_ep.shorten(difference, side="B")
        arc_twin_ep = arc_twin_ep.shorten(difference, side="B")

    # close the kink by a circular arc
    center = Segment(arc_ep.center, arc_ep.B) * Segment(arc_twin_ep.center, arc_twin_ep.B)
    cap = Circle(center, abs(arc_ep.B - center))

    layout[crossing] = point
    layout[ep_a], layout[ep_b], layout[ep], layout[twin_ep] = arc_a, arc_b, arc_ep, arc_twin_ep
    layout[k.arcs[ep]] = -arc_from_circle_and_points(cap, arc_ep.B, arc_twin_ep.B)


def _insert_leaf(k: Diagram, preprocessed_k: Diagram, layout: dict, circles: dict, ep: Endpoint) -> None:
    """Add a removed leaf to the layout, where ``ep`` is the endpoint at the node adjacent to the leaf.

    If the node has degree 4, the leaf continues the opposite arc, otherwise it is in the middle between its neighbours.
    """
    node, position = ep
    degree = k.degree(node)
    circle = circles[node]
    point = layout[node]

    if degree == 4:
        opposite = layout[k.endpoints[node, (position + 2) % 4]]
        if isinstance(opposite, Segment):
            curve = Line(opposite.A, opposite.B)
        else:
            curve = Circle(opposite.center, opposite.radius)
        boundary_point = max(circle * curve, key=lambda z: abs(opposite.B - z))
    else:
        previous, following = (
            circles[k.arcs[node, (position + step) % degree]].center - circle.center for step in (-1, 1)
        )
        angle = cmath.phase(following / previous) % (2 * math.pi)
        boundary_point = circle.center + circle.radius * previous / abs(previous) * cmath.exp(0.5j * angle)

    # the leaf lies in a face, its length is half of the radius of the face
    adjacent_ep = preprocessed_k.endpoints[node, position % preprocessed_k.degree(node)]
    face = next(face for face in preprocessed_k.faces if adjacent_ep in face)
    length = circles[face].radius / 2 if face in circles else external_arc_radius / 2
    direction = (boundary_point - circle.center) / abs(boundary_point - circle.center)

    leaf_ep = k.twin(ep)
    segment = Segment(boundary_point + length * direction, boundary_point)
    layout[ep] = orient_arc(perpendicular_arc_through_point(circle, boundary_point, point), start_point=point)
    layout[leaf_ep] = segment
    layout[leaf_ep.node] = segment.A
    layout[k.arcs[ep]] = None  # the arc is already drawn by its endpoints
    circles[leaf_ep.node] = Circle(segment.A, length)
    circles[k.arcs[ep]] = Circle(middle(segment), length / 2)


def _post_process_layout(k: Diagram, preprocessed_k: Diagram, layout: dict, circles: dict) -> None:
    """Add the kinks and leaves of ``k`` that are not in ``preprocessed_k`` to the layout and to the circles."""
    for arc in preprocessed_k.arcs:
        ep = next(iter(arc))
        if "_kink" in ep.attr:
            _insert_kink(k, layout, circles, crossing=ep.attr["_kink"], circle=circles[arc])

    leaf_endpoints = [inst.attr["_leaf_ep"] for inst in preprocessed_k.nodes.values() if "_leaf_ep" in inst.attr]

    # at a node without its leaf, the endpoints that follow the leaf were shifted by one position
    old_layout, old_circles = dict(layout), dict(circles)
    for node, position in leaf_endpoints:
        for old_ep, new_ep in zip(preprocessed_k.endpoints[node][position:], k.endpoints[node][position + 1:]):
            old_arc, new_arc = preprocessed_k.arcs[old_ep], k.arcs[new_ep]
            layout[new_ep], layout[new_arc] = old_layout[old_ep], old_layout[old_arc]
            circles[new_arc] = old_circles[old_arc]

    for ep in leaf_endpoints:
        _insert_leaf(k, preprocessed_k, layout, circles, ep)


def _unknot_packing(k: Diagram) -> tuple[dict, dict]:
    """Return the layout and the circles of a bivalent vertex with a loop, drawn as the unit circle."""
    node, = k.nodes
    ep1, ep2 = k.endpoints
    arc, = k.arcs
    face, _ = k.faces
    layout = {
        node: 1 + 0j,
        ep1: orient_arc(CircularArc(0j, 1, 0, math.pi / 2), start_point=1),
        ep2: orient_arc(CircularArc(0j, 1, 3 * math.pi / 2, 0), start_point=1),
        arc: CircularArc(0j, 1, math.pi / 2, 3 * math.pi / 2),
    }
    circles = {
        node: Circle(0j, 0.25),
        ep1: Circle(cmath.exp(0.25j * math.pi), 0.25),
        ep2: Circle(cmath.exp(-0.25j * math.pi), 0.25),
        arc: Circle(-1 + 0j, 0.5),
        face: Circle(0j, 0.25),
    }
    return layout, circles


def _bridge_packing(k: Diagram) -> tuple[dict, dict]:
    """Return the layout and the circles of two leaves connected by an arc, drawn as the unit vertical segment."""
    node1, node2 = k.nodes
    ep1, ep2 = k.endpoints[node1, 0], k.endpoints[node2, 0]
    arc, = k.arcs
    face, = k.faces
    layout = {
        node1: 0j,
        node2: 1j,
        ep1: Segment(0j, 0.25j),
        arc: Segment(0.25j, 0.75j),
        ep2: Segment(1j, 0.75j),
    }
    centers = {node1: 0j, node2: 1j, ep1: 0.125j, arc: 0.5j, ep2: 0.875j, face: 0.5j}
    return layout, {key: Circle(center, 1 / 8) for key, center in centers.items()}


def layout_circle_packing(k: Diagram, rotation: float = 0.0, return_circles: bool = False) -> dict | tuple[dict, dict]:
    """Return the layout of a connected diagram obtained by circle packing.

    The layout is a dictionary, where a node is given by a point (complex number), and an endpoint or an arc by a
    :class:`CircularArc` or a :class:`Segment`. The values of elements that are not drawn (e.g. faces) are None.

    Args:
        k: Connected diagram without kinks, loops, bridges, and cut-vertices, except leaves. The function
            :func:`~knotpy.drawing.draw.draw` does not need these conditions.
        rotation: Rotation in degrees, counterclockwise.
        return_circles: If True, return the pair (layout, circles), where the circles are the circles of the packing.

    Raises:
        ValueError: If the diagram is not suitable for circle packing.
    """
    if not sanity_check(k):
        raise ValueError("Diagram is not a valid knotted diagram.")

    if is_unknot(k):
        layout, circles = _unknot_packing(k)
    elif _is_bridge_graph(k):
        layout, circles = _bridge_packing(k)
    elif len(k) == 1 and not k.endpoints:  # isolated vertex
        node, = k.nodes
        layout, circles = {node: 0j}, {node: Circle(0j, external_node_radius)}
    else:
        preprocessed_k = _preprocess_knot(k)
        circles = canonically_rotate_circles(circle_packing(preprocessed_k), degree=rotation)
        layout = dict.fromkeys(chain(
            preprocessed_k.nodes, preprocessed_k.endpoints, preprocessed_k.arcs, preprocessed_k.faces
        ))
        _layout_arcs(preprocessed_k, circles, layout)
        _layout_endpoints(preprocessed_k, circles, layout)
        _post_process_layout(k, preprocessed_k, layout, circles)

        for node in k.nodes:
            if not _visible(k.nodes[node]):
                del layout[node]

    return (layout, circles) if return_circles else layout
