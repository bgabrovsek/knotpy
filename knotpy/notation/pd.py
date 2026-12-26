"""Planar diagram (PD) notation, see https://katlas.org/wiki/Planar_Diagrams.

The arcs are enumerated and each node is given by its arcs in CCW order. Crossings start with an under-arc.
Supported formats are:

* KnotTheory (Mathematica): ``"PD[X[1,5,2,4],X[3,1,4,6],X[5,3,6,2]]"``, also with ``Xp`` and ``Xn``,
* KnotInfo: ``"[[1,5,2,4],[3,1,4,6],[5,3,6,2]]"``,
* Topoly: ``"V[0,1,2];X[0,3,4,1];..."``.

In the condensed PD notation, the arcs are letters, e.g. ``"abcd cafb edfa"``.
"""

import re
from ast import literal_eval
from collections import defaultdict
from collections.abc import Hashable, Iterable
from typing import Any

from knotpy.classes.node import Crossing, Node, Vertex, VirtualCrossing
from knotpy.classes.planardiagram import PlanarDiagram
from knotpy.utils.string_utils import abcABC

__all__ = ["from_pd_notation", "to_pd_notation", "to_condensed_pd_notation", "from_condensed_pd_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

_NODE_TYPES = {
    "X": Crossing,
    "XP": Crossing,
    "XN": Crossing,
    "CROSSING": Crossing,
    "V": Vertex,
    "VERTEX": Vertex,
    "VX": VirtualCrossing,
}
_NODE_ABBREVIATIONS = {Crossing: "X", Vertex: "V", VirtualCrossing: "VX"}

_NODE_PATTERN = re.compile(r"([A-Za-z]*)\s*[\[(]([^\[\]()]*)[\])]")


def _diagram_from_arcs(nodes: Iterable[tuple[type[Node] | None, Iterable[Hashable]]], node_type: Any) -> PlanarDiagram:
    """Return a diagram from pairs (type, arcs). If the type is None, nodes of degree 4 are crossings."""
    from knotpy.algorithms.naming import number_to_alpha  # avoids a circular import

    k = PlanarDiagram()
    endpoints = defaultdict(list)  # endpoints of each arc
    for index, (create_using, arcs) in enumerate(nodes):
        node = number_to_alpha(index) if node_type is str else index
        k.add_node(node, create_using or (Crossing if len(arcs) == 4 else Vertex), degree=len(arcs))
        for position, arc in enumerate(arcs):
            endpoints[arc].append((node, position))

    for arc, pair in endpoints.items():
        if len(pair) != 2:
            raise ValueError(f"Invalid PD notation: the arc {arc} appears {len(pair)} times (expected 2).")
        k.set_arc(pair)

    return k


def from_pd_notation(
    text: str | list | tuple, node_type: type = str, oriented: bool = False, **attr: Any
) -> PlanarDiagram:
    """Return a diagram from the PD notation.

    If the type of a node is not given, a node of degree 4 is a crossing, otherwise it is a vertex.

    Args:
        text: PD notation, a string or a list of lists.
        node_type: If ``str``, the nodes are named a, b, c, ..., otherwise 0, 1, 2, ...
        oriented: Not implemented.
        **attr: Diagram attributes (e.g., name, framing).

    Raises:
        ValueError: If the notation is not valid.
        NotImplementedError: If ``oriented`` is True.

    Example:
        >>> from_pd_notation("V[1,2,3],V[3,2,1]", name="theta")
        Diagram named theta a → V(b2 b1 b0), b → V(a2 a1 a0)
    """
    if oriented:
        raise NotImplementedError("Oriented PD notation is not implemented, use orient() on the unoriented diagram.")

    text = str(text).strip()
    if text.upper().startswith("PD"):
        text = text[2:].strip()

    nodes = []
    if text not in ("", "[]", "()"):
        # only brackets and separators should remain without the nodes
        if re.search(r"[^\[\](),;\s]", _NODE_PATTERN.sub("", text)):
            raise ValueError(f"Invalid PD notation: {text}")

        for name, arcs in _NODE_PATTERN.findall(text):
            if name and name.upper() not in _NODE_TYPES:
                raise ValueError(f"Invalid PD notation, unknown node type {name!r}.")
            try:
                arcs = literal_eval(f"[{arcs}]")
            except (ValueError, SyntaxError) as error:
                raise ValueError(f"Invalid PD notation: {name}[{arcs}]") from error
            if not all(type(arc) is int for arc in arcs):
                raise ValueError(f"Invalid PD notation, the arcs must be integers: {arcs}")
            nodes.append((_NODE_TYPES[name.upper()] if name else None, arcs))

    k = _diagram_from_arcs(nodes, node_type)
    k.attr.update(attr)
    return k


def from_condensed_pd_notation(
    text: str, node_type: type = str, oriented: bool = False, **attr: Any
) -> PlanarDiagram:
    """Return a diagram from the condensed PD notation, e.g. ``"abcd cafb edfa"``.

    Nodes of degree 4 are crossings, other nodes are vertices. For the arguments, see :func:`from_pd_notation`.

    Example:
        >>> from_condensed_pd_notation("abc cba")
        Diagram a → V(b2 b1 b0), b → V(a2 a1 a0)
    """
    if oriented:
        raise NotImplementedError("Oriented PD notation is not implemented, use orient() on the unoriented diagram.")

    k = _diagram_from_arcs([(None, node) for node in text.split()], node_type)
    k.attr.update(attr)
    return k


def _arcs_of_nodes(k: PlanarDiagram) -> dict[Hashable, list[int]]:
    """Return the enumerated arcs (0, 1, 2, ...) of each node in CCW order."""
    arc_numbers = {ep: number for number, arc in enumerate(k.arcs) for ep in arc}
    return {node: [arc_numbers[ep] for ep in k.nodes[node]] for node in k.nodes}


def to_pd_notation(k: PlanarDiagram) -> str:
    """Return the PD notation of a diagram. The attributes and orientation are not stored.

    Example:
        >>> k = PlanarDiagram()
        >>> k.set_arcs_from("a0b0,b1c0")
        >>> to_pd_notation(k)
        'V[0],V[0,1],V[1]'
    """
    return ",".join(
        f"{_NODE_ABBREVIATIONS[type(k.nodes[node])]}[{','.join(map(str, arcs))}]"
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
    if k.virtual_crossings:
        raise ValueError("Condensed PD notation is not defined for virtual crossings.")
    if any(k.degree(node) in (0, 4) for node in k.vertices):
        raise ValueError("Condensed PD notation is not defined for vertices of degree 0 or 4.")

    return " ".join("".join(abcABC[arc] for arc in arcs) for arcs in _arcs_of_nodes(k).values())
