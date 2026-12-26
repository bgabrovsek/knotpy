"""Plantri notation of planar graphs, see https://users.cecs.anu.edu.au/~bdm/plantri/.

Each vertex is given by its neighbors in clockwise order. The notation is alphabetical, e.g.
``"5 bcde,aedc,abd,acbe,adb"``, or numerical, e.g. ``"1: 1[2 3 4] 2[1 4 3] 3[1 2 4] 4[1 3 2]"``. The number at the
beginning (number of vertices or index of the graph) is optional.
"""

import re

from knotpy.classes.planardiagram import PlanarDiagram
from knotpy.notation._planar import planar_twins
from knotpy.utils.string_utils import abcABC

__all__ = ["from_plantri_notation", "to_plantri_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


def to_plantri_notation(k: PlanarDiagram) -> str:
    """Return the alphabetical plantri notation of a graph.

    The sorted nodes are renamed to a, b, c, ..., z, A, ..., Z. The types of nodes are not stored, so
    crossings are read back as vertices.

    Raises:
        ValueError: If there are more than 52 nodes.

    Example:
        >>> k = PlanarDiagram()
        >>> k.set_arcs_from("a0b0,a1c0,a2d0")
        >>> to_plantri_notation(k)
        '4 dcb,a,a,a'
    """
    if len(k) > len(abcABC):
        raise ValueError(f"Plantri notation is defined for at most {len(abcABC)} nodes.")

    names = dict(zip(sorted(k.nodes), abcABC))
    # the endpoints are in CCW order, plantri uses CW order
    return f"{len(k)} " + ",".join("".join(names[ep.node] for ep in reversed(list(k.nodes[node]))) for node in names)


def from_plantri_notation(graph_string: str) -> PlanarDiagram:
    """Return a planar graph from the plantri notation.

    The vertices are named a, b, c, .... If there are parallel edges, the notation does not tell which ends belong
    together, so they are chosen in a way that the graph is planar.

    Args:
        graph_string: Alphabetical or numerical plantri notation with at most 52 vertices.

    Raises:
        ValueError: If the notation is not valid.

    Example:
        >>> from_plantri_notation("4 dcb,a,a,a")
        Diagram a → V(b0 c0 d0), b → V(a0), c → V(a1), d → V(a2)
    """
    text = graph_string.strip()
    if not text:
        raise ValueError("Empty plantri notation.")

    if "[" in text:
        neighbors = [[int(i) - 1 for i in re.findall(r"\d+", vertex)] for vertex in re.findall(r"\[([^\]]*)\]", text)]
    else:
        text = re.sub(r"^\d+\s*:?\s*", "", text)
        if re.search(r"[^a-zA-Z,\s]", text):
            raise ValueError(f"Invalid plantri notation: {graph_string}")
        vertices = text.split(",") if "," in text else text.split()
        neighbors = [[abcABC.index(name) for name in vertex.strip()] for vertex in vertices]

    if len(neighbors) > len(abcABC):
        raise ValueError(f"Plantri notation is defined for at most {len(abcABC)} vertices.")

    # positions of the vertex v at the vertex u in CCW order
    positions = {}
    for u, u_neighbors in enumerate(neighbors):
        for position, v in enumerate(reversed(u_neighbors)):
            positions.setdefault((u, v), []).append((abcABC[u], position))

    for u, v in positions:
        if len(positions[u, v]) != len(positions.get((v, u), ())) or (u == v and len(positions[u, v]) % 2):
            raise ValueError(f"Invalid plantri notation, the neighbors do not match: {graph_string}")

    k = PlanarDiagram()
    for name, u_neighbors in zip(abcABC, neighbors):
        k.add_vertex(name, degree=len(u_neighbors))
    for ep, twin in planar_twins([(positions[u, v], positions[v, u]) for u, v in positions if u <= v]).items():
        k.set_endpoint(ep, twin)

    return k
