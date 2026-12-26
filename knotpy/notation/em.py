"""Modified Ewing-Millett (EM) notation.

The EM notation is a dictionary that maps each node to the list of adjacent endpoints ``(node, position)``
in CCW order, e.g. ``{"a": [("b", 0), ("c", 1)], "b": [("a", 0), ("c", 0)], "c": [("b", 1), ("a", 1)]}``.

In the condensed EM notation, the nodes are named a, b, c, ... and only the adjacent endpoints are listed. The
condensed notation of the diagram above is ``"b0c1,a0c0,b1a1"``.

The notation does not distinguish crossings from vertices of degree 4: a node of degree 4 is always read as a crossing.
Attributes and orientation are not stored.
"""

import re
from ast import literal_eval
from collections.abc import Hashable, Iterable, Mapping

from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import PlanarDiagram
from knotpy.utils.string_utils import abcABC

__all__ = ["to_em_notation", "from_em_notation", "to_condensed_em_notation", "from_condensed_em_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


def to_em_notation(k: PlanarDiagram) -> dict[Hashable, list[tuple[Hashable, int]]]:
    """Return the EM notation of a diagram.

    Example:
        >>> k = PlanarDiagram()
        >>> k.set_arcs_from("a0b0,b1c0")
        >>> to_em_notation(k)["b"]
        [('a', 0), ('c', 0)]
    """
    return {node: [(ep.node, ep.position) for ep in k.nodes[node]] for node in k.nodes}


def from_em_notation(
    data: Mapping[Hashable, Iterable[tuple[Hashable, int]]] | str, oriented: bool = False
) -> PlanarDiagram:
    """Return a diagram from the EM notation.

    Args:
        data: Dictionary {node: adjacent endpoints} or its string representation.
        oriented: Not implemented.

    Raises:
        ValueError: If the notation is not valid.
        NotImplementedError: If ``oriented`` is True.

    Example:
        >>> k = from_em_notation({"a": [("b", 0)], "b": [("a", 0)]})
        >>> k
        Diagram a → V(b0), b → V(a0)
    """
    if oriented:
        raise NotImplementedError("Oriented EM notation is not implemented.")

    if isinstance(data, str):
        try:
            data = literal_eval(data.strip())
        except (ValueError, SyntaxError) as error:
            raise ValueError(f"Invalid EM notation: {data}") from error
    if not isinstance(data, Mapping):
        raise ValueError("EM notation must be a dictionary {node: [(adjacent node, adjacent position), ...]}.")

    adjacent_endpoints = {node: [tuple(ep) for ep in endpoints] for node, endpoints in data.items()}
    endpoints = {(node, position) for node, eps in adjacent_endpoints.items() for position in range(len(eps))}

    k = PlanarDiagram()
    for node, eps in adjacent_endpoints.items():
        k.add_node(node, create_using=Crossing if len(eps) == 4 else Vertex, degree=len(eps))
        for position, ep in enumerate(eps):
            if ep == (node, position) or ep not in endpoints or adjacent_endpoints[ep[0]][ep[1]] != (node, position):
                raise ValueError(f"Invalid EM notation, {ep} and {(node, position)} are not twins.")
            k.set_endpoint((node, position), ep)

    return k


def to_condensed_em_notation(k: PlanarDiagram, separator: str = ",") -> str:
    """Return the condensed EM notation of a diagram.

    The sorted nodes are renamed to a, b, c, ..., z, A, ..., Z.

    Args:
        k: Diagram with at most 52 nodes.
        separator: String between the nodes.

    Raises:
        ValueError: If there are more than 52 nodes.

    Example:
        >>> k = PlanarDiagram()
        >>> k.set_arcs_from("a0b0,b1c0")
        >>> to_condensed_em_notation(k)
        'b0,a0c0,b1'
    """
    if len(k) > len(abcABC):
        raise ValueError(f"Condensed EM notation is defined for at most {len(abcABC)} nodes.")

    names = dict(zip(sorted(k.nodes), abcABC))
    return separator.join("".join(f"{names[ep.node]}{ep.position}" for ep in k.nodes[node]) for node in names)


def from_condensed_em_notation(data: str, separator: str = ",", oriented: bool = False) -> PlanarDiagram:
    """Return a diagram from the condensed EM notation.

    Args:
        data: Condensed EM notation.
        separator: String between the nodes.
        oriented: Not implemented.

    Raises:
        ValueError: If the notation is not valid.
        NotImplementedError: If ``oriented`` is True.

    Example:
        >>> from_condensed_em_notation("b0,a0c0,b1")
        Diagram a → V(b0), b → V(a0 c0), c → V(b1)
    """
    if separator.isspace():
        nodes = data.split()
    else:
        data = "".join(data.split())
        nodes = data.split(separator.strip()) if data else []

    if len(nodes) > len(abcABC):
        raise ValueError(f"Condensed EM notation is defined for at most {len(abcABC)} nodes.")

    em = {}
    for name, node in zip(abcABC, nodes):
        if not re.fullmatch(r"([a-zA-Z]\d+)*", node):
            raise ValueError(f"Invalid condensed EM notation: {node!r}")
        em[name] = [(adj_node, int(position)) for adj_node, position in re.findall(r"([a-zA-Z])(\d+)", node)]

    return from_em_notation(em, oriented=oriented)
