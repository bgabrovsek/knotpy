"""Alternating diagrams."""

from __future__ import annotations

__all__ = ["is_alternating", "is_face_alternating"]
__version__ = "0.3"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Sequence

from knotpy.algorithms.topology import edges
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import Diagram


def is_alternating(k: Diagram) -> bool:
    """Return True if over- and under-crossings alternate along every edge, see :func:`edges`.

    An edge that starts and ends at a vertex is alternating if its consecutive crossings alternate. On a closed
    component, the last and the first crossing must also alternate. Virtual crossings are ignored.

    Example:
        >>> import knotpy as kp
        >>> kp.is_alternating(kp.knot("7_3")), kp.is_alternating(kp.knot("8_19"))
        (True, False)
    """
    for edge in edges(k):
        # parities of the endpoints at which the edge enters the crossings (0 is under, 1 is over)
        parities = [ep.position % 2 for ep in edge[1::2] if isinstance(k.nodes[ep.node], Crossing)]
        is_closed = not isinstance(k.nodes[edge[0].node], Vertex)
        if is_closed and parities:
            parities.append(parities[0])
        if any(a == b for a, b in zip(parities, parities[1:])):
            return False
    return True


def is_face_alternating(face: Sequence[Endpoint]) -> bool:
    """Return True if all arcs around a face alternate, i.e. all endpoints of the face have the same parity.

    Used, for example, to exclude faces where a Reidemeister 3 move is not possible.
    """
    return all(ep.position % 2 == face[0].position % 2 for ep in face)
