"""Planar diagram (PD) notation, see https://katlas.org/wiki/Planar_Diagrams.

The arcs are enumerated by 1, 2, 3, ... along each component and each node is given by its arcs in CCW order. Crossings
start with the incoming under-arc. Supported formats are:

* KnotTheory (Mathematica): ``"PD[X[1,5,2,4],X[3,1,4,6],X[5,3,6,2]]"``, where crossings with a known sign can be given
  by ``Xp`` or ``Xm``, vertices of degree 2 by ``P[i,j]``, and components without crossings by ``Loop[i]``,
* KnotInfo: ``"[[1,5,2,4],[3,1,4,6],[5,3,6,2]]"``,
* Topoly: ``"V[0,1,2];X[0,3,4,1];..."``.

Vertices ``V`` are not part of the KnotTheory notation. In the condensed PD notation, the arcs are letters, e.g.
``"aebd cadf ecfb"``.
"""

import re
from ast import literal_eval
from collections import defaultdict
from collections.abc import Collection, Hashable, Iterable
from typing import Any

from knotpy.classes.endpoint import IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import OrientedPlanarDiagram, PlanarDiagram
from knotpy.notation._planar import Pair
from knotpy.utils.string_utils import abcABC

__all__ = ["from_pd_notation", "to_pd_notation", "to_condensed_pd_notation", "from_condensed_pd_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

_NODE_TYPES = {
    "X": Crossing,
    "XP": Crossing,
    "XM": Crossing,
    "XN": Crossing,  # the same as Xm
    "CROSSING": Crossing,
    "V": Vertex,
    "VERTEX": Vertex,
    "P": Vertex,
    "LOOP": Vertex,
}
_INGOING_POSITIONS = {"XP": (0, 3), "XM": (0, 1), "XN": (0, 1)}  # for other crossings only 0 is known

_DEGREES = {"X": 4, "XP": 4, "XM": 4, "XN": 4, "CROSSING": 4, "P": 2, "LOOP": 1}  # number of arcs

_NODE_PATTERN = re.compile(r"([A-Za-z]*)\s*[\[(]([^\[\]()]*)[\])]")


def _strands(k: PlanarDiagram, bivalent: Collection[Hashable] = ()) -> list[list[tuple[Pair, Pair]]]:
    """Return the arcs (start, end) along each strand, where an endpoint is a pair (node, position).

    A strand passes through crossings and the given bivalent vertices, so it is either closed or a path between other
    vertices. The strands of oriented diagrams respect the orientation.
    """
    endpoints = [(node, position) for node in k.nodes for position in range(k.degree(node))]
    endpoints.sort(key=lambda ep: ep[1])  # start with under-arcs
    is_end = {node: isinstance(k.nodes[node], Vertex) and node not in bivalent for node in k.nodes}
    starts = [ep for ep in endpoints if is_end[ep[0]]] + [tuple(k.twin(ep)) for ep in endpoints]
    if k.is_oriented():
        starts = [ep for ep in starts if isinstance(k.endpoint_from_pair(ep), OutgoingEndpoint)]

    strands = []
    used = set()
    for start in starts:
        strand = []
        while start not in used:
            end = node, position = tuple(k.twin(start))
            used |= {start, end}
            strand.append((start, end))
            if is_end[node]:
                break
            start = node, (position + k.degree(node) // 2) % k.degree(node)
        if strand:
            strands.append(strand)
    return strands


def _is_closed(k: PlanarDiagram, strand: list[tuple[Pair, Pair]]) -> bool:
    """Return True if the strand is a closed component."""
    (node, position), (end_node, end_position) = strand[0][0], strand[-1][1]
    return node == end_node and k.degree(node) in (2, 4) and abs(position - end_position) == k.degree(node) // 2


def _orient_strand(
    k: PlanarDiagram, strand: list[tuple[Pair, Pair]], labels: dict[Pair, int], ingoing: set[Pair]
) -> list[tuple[Pair, Pair]]:
    """Return the strand or the reversed strand, such that the given endpoints are ingoing and the labels increase."""
    outgoing = {(node, (position + 2) % 4) for node, position in ingoing}
    forward = any(end in ingoing or start in outgoing for start, end in strand)
    backward = any(start in ingoing or end in outgoing for start, end in strand)
    if forward and backward:
        raise ValueError("Cannot orient the PD notation, the first arcs of crossings are not ingoing under-arcs.")

    if not forward and not backward:  # there are no under-arcs
        steps = [labels[end] - labels[start] for (_, start), (end, _) in zip(strand, strand[1:])]
        if _is_closed(k, strand) and len(strand) <= 2:
            forward = True  # an unknot over other components, both orientations are isotopic
        else:
            forward, backward = steps.count(1) > steps.count(-1), steps.count(-1) > steps.count(1)
        if not forward and not backward:
            raise ValueError("The PD notation does not determine the orientation of all arcs.")

    return strand if forward else [(end, start) for start, end in reversed(strand)]


def _diagram_from_arcs(
    nodes: Iterable[tuple[str, Iterable[Hashable]]], node_type: Any, oriented: bool
) -> PlanarDiagram | OrientedPlanarDiagram:
    """Return a diagram from pairs (name of the node type, arcs). Without a name, nodes of degree 4 are crossings."""
    from knotpy.algorithms.naming import number_to_alpha  # avoids a circular import

    k = PlanarDiagram()
    endpoints = defaultdict(list)  # endpoints of each arc
    ingoing = set()  # known ingoing endpoints
    bivalent = set()
    for index, (name, arcs) in enumerate(nodes):
        node = number_to_alpha(index) if node_type is str else index
        create_using = _NODE_TYPES[name] if name else (Crossing if len(arcs) == 4 else Vertex)
        k.add_node(node, create_using, degree=len(arcs))
        if name in ("P", "LOOP"):
            bivalent.add(node)
        if create_using is Crossing:
            ingoing.update((node, position) for position in _INGOING_POSITIONS.get(name, (0,)))
        for position, arc in enumerate(arcs):
            endpoints[arc].append((node, position))

    for arc, pair in endpoints.items():
        if len(pair) != 2:
            raise ValueError(f"Invalid PD notation: the arc {arc} appears {len(pair)} times (expected 2).")
        k.set_arc(pair)

    if not oriented:
        return k

    labels = {ep: arc for arc, pair in endpoints.items() for ep in pair}
    k_oriented = OrientedPlanarDiagram()
    for node in k.nodes:
        k_oriented.add_node(node, type(k.nodes[node]), degree=k.degree(node))
    for strand in _strands(k, bivalent):
        for start, end in _orient_strand(k, strand, labels, ingoing):
            k_oriented.set_arc((OutgoingEndpoint(*start), IngoingEndpoint(*end)))
    return k_oriented


def from_pd_notation(
    text: str | list | tuple, node_type: type = str, oriented: bool = False, **attr: Any
) -> PlanarDiagram | OrientedPlanarDiagram:
    """Return a diagram from the PD notation.

    If the type of a node is not given, a node of degree 4 is a crossing, otherwise it is a vertex. A component
    without crossings, e.g. ``Loop[1]``, is a vertex of degree 2 with a loop.

    Args:
        text: PD notation, a string or a list of lists.
        node_type: If ``str``, the nodes are named a, b, c, ..., otherwise 0, 1, 2, ...
        oriented: If True, the diagram is oriented in the direction of increasing arcs. The first arc of each crossing
            must be the incoming under-arc.
        **attr: Diagram attributes (e.g., name, framing).

    Raises:
        ValueError: If the notation is not valid, or if ``oriented`` is True and the notation does not determine the
            orientation.

    Example:
        >>> from_pd_notation("V[1,2,3],V[3,2,1]", name="theta")
        Diagram named theta a → V(b2 b1 b0), b → V(a2 a1 a0)
    """
    text = str(text).strip()
    if text.upper().startswith("PD"):
        text = text[2:].strip()

    nodes = []
    if text not in ("", "[]", "()"):
        # only brackets and separators should remain without the nodes
        if re.search(r"[^\[\](),;\s]", _NODE_PATTERN.sub("", text)):
            raise ValueError(f"Invalid PD notation: {text}")

        for name, arcs in _NODE_PATTERN.findall(text):
            name = name.upper()
            if name and name not in _NODE_TYPES:
                raise ValueError(f"Invalid PD notation, unknown node type {name!r}.")
            try:
                arcs = literal_eval(f"[{arcs}]")
            except (ValueError, SyntaxError) as error:
                raise ValueError(f"Invalid PD notation: {name}[{arcs}]") from error
            if not all(type(arc) is int for arc in arcs):
                raise ValueError(f"Invalid PD notation, the arcs must be integers: {arcs}")
            if name in _DEGREES and len(arcs) != _DEGREES[name]:
                raise ValueError(f"Invalid PD notation, {name} must have {_DEGREES[name]} arcs: {arcs}")
            nodes.append((name, arcs * 2 if name == "LOOP" else arcs))

    k = _diagram_from_arcs(nodes, node_type, oriented)
    k.attr.update(attr)
    return k


def from_condensed_pd_notation(
    text: str, node_type: type = str, oriented: bool = False, **attr: Any
) -> PlanarDiagram:
    """Return a diagram from the condensed PD notation, e.g. ``"aebd cadf ecfb"``.

    Nodes of degree 4 are crossings, other nodes are vertices. For the arguments, see :func:`from_pd_notation`.

    Example:
        >>> from_condensed_pd_notation("abc cba")
        Diagram a → V(b2 b1 b0), b → V(a2 a1 a0)
    """
    if oriented:
        raise NotImplementedError("Oriented condensed PD notation is not implemented.")

    k = _diagram_from_arcs([("", node) for node in text.split()], node_type, oriented=False)
    k.attr.update(attr)
    return k


def _arcs_of_nodes(k: PlanarDiagram) -> dict[Hashable, list[int]]:
    """Return the enumerated arcs (1, 2, 3, ...) of each node in CCW order, starting with the incoming under-arc."""
    if k.virtual_crossings:
        raise ValueError("PD notation is not defined for virtual crossings.")

    labels = {}
    ingoing = set()
    for strand in _strands(k):
        if len(strand) == 2 and _is_closed(k, strand) and strand[0][1][1] % 2 == 0:
            strand.reverse()  # KnotTheory assumes that the over-arc goes from the smaller to the larger number
        for start, end in strand:
            labels[start] = labels[end] = len(labels) // 2 + 1
            ingoing.add(end)

    arcs = {node: [labels[node, position] for position in range(k.degree(node))] for node in k.nodes}
    for node in k.crossings:
        if (node, 0) not in ingoing:
            arcs[node] = arcs[node][2:] + arcs[node][:2]
    return arcs


def to_pd_notation(k: PlanarDiagram) -> str:
    """Return the PD notation of a diagram.

    Vertices are written as ``V``. The attributes are not stored. The numbers of arcs increase in the direction of the
    orientation, if the diagram is oriented.

    Raises:
        ValueError: If there are virtual crossings.

    Example:
        >>> k = PlanarDiagram()
        >>> k.set_arcs_from("a0b0,b1c0")
        >>> to_pd_notation(k)
        'V[1],V[1,2],V[2]'
    """
    return ",".join(
        f"{'X' if isinstance(k.nodes[node], Crossing) else 'V'}[{','.join(map(str, arcs))}]"
        for node, arcs in _arcs_of_nodes(k).items()
    )


def to_condensed_pd_notation(k: PlanarDiagram) -> str:
    """Return the condensed PD notation of a diagram.

    Raises:
        ValueError: If there are more than 52 arcs, or if the nodes cannot be read back, i.e. if there are virtual
            crossings, vertices of degree 4, or isolated vertices.

    Example:
        >>> k = PlanarDiagram()
        >>> k.set_arcs_from("a0b0,b1c0")
        >>> to_condensed_pd_notation(k)
        'a ab b'
    """
    if len(k.arcs) > len(abcABC):
        raise ValueError(f"Condensed PD notation is defined for at most {len(abcABC)} arcs.")
    if any(k.degree(node) in (0, 4) for node in k.vertices):
        raise ValueError("Condensed PD notation is not defined for vertices of degree 0 or 4.")

    return " ".join("".join(abcABC[arc - 1] for arc in arcs) for arcs in _arcs_of_nodes(k).values())
