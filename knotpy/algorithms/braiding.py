"""Conversion of knots and links to braids by the Yamada-Vogel algorithm.

See [P. Vogel, Representation of links by braids: a new algorithm, Comment. Math. Helv. 65 (1990)] and [S. Yamada, The
minimal number of Seifert circles equals the braid index of a link, Invent. Math. 89 (1987)].
"""

from __future__ import annotations

__all__ = ["to_braid"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from heapq import heapify, heappop, heappush
from itertools import combinations, pairwise

from knotpy.algorithms.disjoint_union import disjoint_union_decomposition
from knotpy.algorithms.orientation import orient
from knotpy.algorithms.remove import remove_bivalent_vertices
from knotpy.algorithms.topology import is_link
from knotpy.classes.braid import Braid
from knotpy.classes.endpoint import Endpoint, IngoingEndpoint
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram


def _left_ingoing_position(k: OrientedPlanarDiagram, crossing) -> int:
    """Return the position of the left ingoing endpoint. The right ingoing endpoint is the next one in CCW order."""
    ingoing = [isinstance(ep, IngoingEndpoint) for ep in k.endpoints[crossing]]
    return next(i for i in range(4) if ingoing[i] and ingoing[(i + 1) % 4])


def _seifert_circles(k: OrientedPlanarDiagram) -> list[list[Endpoint]]:
    """Return the Seifert circles of a diagram with crossings, given by the ingoing endpoints in their order."""
    next_endpoint = {}
    for crossing in k.crossings:
        left = _left_ingoing_position(k, crossing)
        for ingoing, outgoing in ((left, left - 1), (left + 1, left + 2)):
            next_endpoint[k.endpoints[crossing, ingoing % 4]] = k.twin((crossing, outgoing % 4))

    circles = []
    while next_endpoint:
        ep = next(iter(next_endpoint))
        circle = []
        while ep in next_endpoint:
            circle.append(ep)
            ep = next_endpoint.pop(ep)
        circles.append(circle)
    return circles


def _circle_of_endpoint(k: OrientedPlanarDiagram, circles: list[list[Endpoint]]) -> dict[Endpoint, int]:
    """Return the index of the Seifert circle for both endpoints of each arc."""
    return {ep: i for i, circle in enumerate(circles) for ingoing in circle for ep in (ingoing, k.twin(ingoing))}


def _find_incoherent_arcs(k: OrientedPlanarDiagram) -> tuple[Endpoint, Endpoint] | None:
    """Return two endpoints of a face, whose arcs lie on different Seifert circles and go around the face in the same
    direction, or None if the Seifert circles are nested as in a closed braid.
    """
    circle = _circle_of_endpoint(k, _seifert_circles(k))
    for face in k.faces:
        for ep1, ep2 in combinations(face, 2):
            if type(ep1) is type(ep2) and circle[ep1] != circle[ep2]:
                return ep1, ep2
    return None


def _nest_seifert_circles(k: OrientedPlanarDiagram) -> OrientedPlanarDiagram:
    """Return a connected diagram in which the Seifert circles are nested, obtained by R2 moves.

    The number s of Seifert circles does not change, and at most (s - 1)(s - 2) / 2 moves are made.
    """
    from knotpy.invariants._utils import _temporary_settings  # avoids a circular import
    from knotpy.reidemeister.reidemeister_2 import reidemeister_2_poke

    k = k.copy()
    with _temporary_settings(allowed_moves="R2", trace_moves=False):
        while arcs := _find_incoherent_arcs(k):
            reidemeister_2_poke(k, arcs, inplace=True)
    return k


def _read_braid(k: OrientedPlanarDiagram) -> Braid:
    """Return the braid of a connected diagram with crossings, in which the Seifert circles are nested."""
    circles = _seifert_circles(k)
    circle = _circle_of_endpoint(k, circles)

    # The circles from left to right (in the direction of the braid) are the strands. In the closure, the strands are
    # numbered from the other side, so it is the flipped diagram, which represents the same link.
    right_circle = {}
    for crossing in k.crossings:
        left = _left_ingoing_position(k, crossing)
        right_circle[circle[k.endpoints[crossing, left]]] = circle[k.endpoints[crossing, (left + 1) % 4]]
    (strand,) = set(right_circle) - set(right_circle.values())
    strands = [strand]
    while strand in right_circle:
        strand = right_circle[strand]
        strands.append(strand)

    # Cut the closed braid along a path that crosses each circle once. The face that contains an ingoing endpoint is on
    # the left side of the arc, and the face with an outgoing endpoint is on the right side.
    face_of_endpoint = {ep: face for face in k.faces for ep in face}
    cut = [circles[strands[0]][0]]
    for strand in strands[1:]:
        face = face_of_endpoint[k.twin(cut[-1])]
        cut.append(next(ep for ep in face if circle[ep] == strand))

    # a crossing can be read when it is the next one on both of its strands
    generator = {}
    sequences = []
    for i, (strand, start) in enumerate(zip(strands, cut), start=1):
        j = circles[strand].index(start)
        sequences.append([ep.node for ep in circles[strand][j:] + circles[strand][:j]])
        for node in sequences[-1]:
            generator.setdefault(node, i * k.sign(node))

    next_crossings = {node: [] for node in generator}
    number_of_previous = dict.fromkeys(generator, 0)
    for sequence in sequences:
        for node, next_node in pairwise(sequence):
            next_crossings[node].append(next_node)
            number_of_previous[next_node] += 1

    order = {node: i for i, node in enumerate(generator)}
    ready = [(abs(generator[node]), order[node], node) for node in generator if not number_of_previous[node]]
    heapify(ready)
    word = []
    while ready:
        *_, node = heappop(ready)
        word.append(generator[node])
        for next_node in next_crossings[node]:
            number_of_previous[next_node] -= 1
            if not number_of_previous[next_node]:
                heappush(ready, (abs(generator[next_node]), order[next_node], next_node))
    return Braid(word, len(strands))


def to_braid(k: Diagram) -> Braid:
    """Return a braid whose closure is the given knot or link.

    The number of strands is the number of Seifert circles of the diagram, and the sum of the exponents is the writhe. The
    braid is not always the shortest one or the one with the fewest strands, so simplify the diagram first if possible.

    Args:
        k: Diagram of a knot or link. If it is not oriented, the orientation from :func:`orient` is used. The braid of a
            link can depend on the orientations of the components. Bivalent vertices, attributes, and the framing are
            ignored.

    Raises:
        ValueError: If the diagram is empty, or if it has virtual crossings or vertices that are not bivalent.

    Example:
        >>> import knotpy as kp
        >>> kp.to_braid(kp.knot("4_1"))
        σ₁⁻¹σ₂σ₁⁻¹σ₂
    """
    if len(k) == 0:
        raise ValueError("Cannot convert an empty diagram to a braid.")
    if k.virtual_crossings:
        raise ValueError("Cannot convert a diagram with virtual crossings to a braid.")
    k = k.copy()
    remove_bivalent_vertices(k)
    if not is_link(k):
        raise ValueError("Cannot convert a diagram with vertices to a braid, only knots and links are closed braids.")
    if not k.is_oriented():
        k = orient(k)

    # the braids of disjoint components are placed side by side
    word, strands = [], 0
    for component in disjoint_union_decomposition(k):
        braid = _read_braid(_nest_seifert_circles(component)) if component.crossings else Braid()
        word += [i + strands if i > 0 else i - strands for i in braid.word]
        strands += braid.strands
    return Braid(word, strands)
