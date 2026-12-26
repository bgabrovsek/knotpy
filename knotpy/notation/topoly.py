"""Ewing-Millett (EM) notation of the Python package Topoly.

The nodes are separated by semicolons, e.g. ``"1V2V3c;2V1V3d;3+3b3a1V2V"``. A node is given by its number, type
(``V`` for vertices, ``+`` or ``-`` for crossings), and adjacent endpoints. The endpoints of crossings are denoted by
``a``, ``b``, ``c``, ``d``, the endpoints of vertices are not enumerated and are all denoted by ``V``.
"""

import re

from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import PlanarDiagram
from knotpy.notation._planar import planar_twins

__all__ = ["from_topoly_em_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

# positions of the endpoints a, b, c, d at crossings, the same as in the conversion from EM to PD in Topoly
_CROSSING_POSITIONS = {"+": (1, 0, 3, 2), "-": (3, 2, 1, 0)}


def from_topoly_em_notation(data: str, oriented: bool = False) -> PlanarDiagram:
    """Return a diagram from the Topoly EM notation. The nodes are renamed to a, b, c, ....

    If there are parallel arcs between vertices, the notation does not tell which ends belong together, so they
    are chosen in a way that the diagram is planar.

    Args:
        data: Topoly EM notation.
        oriented: Not implemented.

    Raises:
        ValueError: If the notation is not valid.
        NotImplementedError: If ``oriented`` is True.

    Example:
        >>> from_topoly_em_notation("1V2V3c;2V1V3d;3+3b3a1V2V")
        Diagram a → V(c3 b1), b → V(c2 a1), c → X(c1 c0 b0 a0)
    """
    from knotpy.algorithms.naming import number_to_alpha  # avoids a circular import

    if oriented:
        raise NotImplementedError("Oriented Topoly EM notation is not implemented.")
    if not isinstance(data, str):
        raise TypeError("Topoly EM notation must be a string.")

    nodes = {}  # {number: (type, adjacent endpoints)}
    for node_str in "".join(data.split()).split(";"):
        if not node_str:
            continue
        match = re.fullmatch(r"(\d+)([V+-])((?:\d+[abcdV])*)", node_str)
        if match is None:
            raise ValueError(f"Invalid node in Topoly EM notation: {node_str!r}")
        number, node_type, endpoints = match.groups()
        endpoints = re.findall(r"(\d+)([abcdV])", endpoints)
        if number in nodes:
            raise ValueError(f"The node {number} appears twice.")
        if node_type != "V" and len(endpoints) != 4:
            raise ValueError(f"The crossing {number} must have four endpoints.")
        nodes[number] = node_type, endpoints

    names = {number: number_to_alpha(index) for index, number in enumerate(nodes)}

    # group the positions of endpoints (node, letter) by their adjacent endpoints
    positions = {}
    for number, (node_type, endpoints) in nodes.items():
        for index, adjacent in enumerate(endpoints):
            if node_type == "V":
                endpoint, position = (number, "V"), len(endpoints) - 1 - index  # Topoly uses CW order
            else:
                endpoint, position = (number, "abcd"[index]), _CROSSING_POSITIONS[node_type][index]
            positions.setdefault((endpoint, adjacent), []).insert(0, (names[number], position))

    for u, v in positions:
        if len(positions[u, v]) != len(positions.get((v, u), ())) or (u == v and len(positions[u, v]) % 2):
            raise ValueError(f"Invalid Topoly EM notation, {u[0] + u[1]} and {v[0] + v[1]} are not twins.")

    k = PlanarDiagram()
    for number, (node_type, endpoints) in nodes.items():
        k.add_node(names[number], create_using=Vertex if node_type == "V" else Crossing, degree=len(endpoints))
    for ep, twin in planar_twins([(positions[u, v], positions[v, u]) for u, v in positions if u <= v]).items():
        k.set_endpoint(ep, twin)

    return k
