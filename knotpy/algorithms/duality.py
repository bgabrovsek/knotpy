"""Dual graphs of planar diagrams."""

from __future__ import annotations

__all__ = ["dual_planar_diagram", "arc_face_graph"]
__version__ = "0.2"
__author__ = "Boštjan Gabrovšek"

from itertools import combinations

from knotpy.classes.endpoint import Arc
from knotpy.classes.node import Vertex
from knotpy.classes.planardiagram import Diagram, PlanarDiagram


def dual_planar_diagram(k: Diagram) -> PlanarDiagram:
    """Return the dual of a planar diagram.

    The vertices of the dual are the faces of ``k`` (tuples of endpoints). For each arc of ``k``, there is an arc
    between the two faces on its sides. The position i of a vertex corresponds to the i-th endpoint of the face.

    Example:
        >>> import knotpy as kp
        >>> dual = kp.dual_planar_diagram(kp.knot("3_1"))
        >>> kp.degree_sequence(dual)
        (2, 2, 2, 3, 3)
    """
    dual = PlanarDiagram()
    faces = list(k.faces)
    dual_endpoints = {ep: (face, position) for face in faces for position, ep in enumerate(face)}

    dual.add_nodes_from(faces, create_using=Vertex)
    for ep, dual_ep in dual_endpoints.items():
        dual.set_endpoint(dual_ep, dual_endpoints[k.twin(ep)])

    if k.name:
        dual.name = f"{k.name}^*"
    return dual


def arc_face_graph(k: Diagram) -> dict[Arc, set[Arc]]:
    """Return the graph whose vertices are arcs, where two arcs are adjacent if they lie on the same face.

    The graph is given by a dictionary that maps an arc to the set of adjacent arcs.
    """
    graph = {arc: set() for arc in k.arcs}
    for face in k.faces:
        for arc1, arc2 in combinations({k.arcs[ep] for ep in face}, 2):
            graph[arc1].add(arc2)
            graph[arc2].add(arc1)
    return graph
