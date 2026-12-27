"""Components of links, e.g. the trefoil knot has one component and the Hopf link has two."""

from __future__ import annotations

__all__ = ["number_of_link_components", "link_components_endpoints", "enumerate_link_components"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.utils.disjoint_union_set import DisjointSetUnion


def number_of_link_components(k: Diagram) -> int:
    """Return the number of components of a link. The edges that meet at a vertex belong to the same component.

    Example:
        >>> import knotpy as kp
        >>> kp.number_of_link_components(kp.knot("3_1")), kp.number_of_link_components(kp.link("L2a_1"))
        (1, 2)
    """
    return len(link_components_endpoints(k))


def link_components_endpoints(k: Diagram) -> list[set[Endpoint]]:
    """Return the sets of endpoints that belong to the same component."""
    dsu = DisjointSetUnion(k.endpoints)

    for ep1, ep2 in k.arcs:
        dsu[ep1] = ep2

    for inst in k.nodes.values():
        if isinstance(inst, (Crossing, VirtualCrossing)):
            dsu[inst[0]] = inst[2]
            dsu[inst[1]] = inst[3]
        else:
            for ep in inst:
                dsu[inst[0]] = ep

    return dsu.classes()


def enumerate_link_components(k: Diagram, keyword: str = "component", start: int = 0, inplace: bool = False) -> Diagram:
    """Number the components and store the number as an attribute of the endpoints.

    The components are sorted by length, starting with the longest one.

    Args:
        k: Diagram.
        keyword: Name of the attribute.
        start: Number of the first component.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    if not inplace:
        k = k.copy()

    components = [sorted(component) for component in link_components_endpoints(k)]
    components.sort(key=lambda component: (-len(component), component))
    for i, component in enumerate(components, start=start):
        for ep in component:
            ep.attr[keyword] = i

    return k
