"""Disjoint unions of diagrams.

A disjoint union (split sum) is obtained by placing diagrams side by side. The disjoint components of a diagram are
its connected components as a graph, e.g. the Hopf link has only one disjoint component.
"""

from __future__ import annotations

__all__ = [
    "number_of_disjoint_components",
    "disjoint_union_decomposition",
    "add_unknot",
    "is_disjoint_union",
    "disjoint_union",
]
__version__ = "0.3"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable
from typing import Any

from knotpy.algorithms.naming import generate_node_names, unique_new_node_name
from knotpy.classes.endpoint import IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node.node import _sorted_names
from knotpy.classes.planardiagram import Diagram
from knotpy.utils.disjoint_union_set import DisjointSetUnion


def add_unknot(
    k: Diagram, number_of_unknots: int = 1, inplace: bool = True, attr: dict[str, Any] | None = None
) -> Diagram:
    """Add disjoint unknots to a diagram. Each unknot is a bivalent vertex with a loop.

    Args:
        k: Diagram.
        number_of_unknots: Number of unknots to add.
        inplace: If True, change ``k``, otherwise return a copy.
        attr: Attributes of the endpoints of the unknots, e.g. ``{"color": "red"}``.
    """
    if not inplace:
        k = k.copy()

    for _ in range(number_of_unknots):
        node = unique_new_node_name(k)
        k.add_vertex(node, degree=2)
        if k.is_oriented():
            arc = OutgoingEndpoint(node, 0), IngoingEndpoint(node, 1)
        else:
            arc = (node, 0), (node, 1)
        k.set_arc(arc, **(attr or {}))

    return k


def _disjoint_components_nodes(k: Diagram) -> list[set[Hashable]]:
    """Return the sets of nodes of the disjoint components."""
    dsu = DisjointSetUnion(k.nodes)
    for ep1, ep2 in k.arcs:
        dsu[ep1.node] = ep2.node
    return dsu.classes()


def number_of_disjoint_components(k: Diagram) -> int:
    """Return the number of disjoint components.

    Example:
        >>> import knotpy as kp
        >>> kp.number_of_disjoint_components(kp.link("L2a_1"))
        1
    """
    return len(_disjoint_components_nodes(k))


def is_disjoint_union(k: Diagram) -> bool:
    """Return True if the diagram has at least two disjoint components."""
    return number_of_disjoint_components(k) > 1


def disjoint_union_decomposition(k: Diagram) -> list[Diagram]:
    """Return the disjoint components as separate diagrams, ordered by the names of their nodes.

    The attributes of the diagram are kept, except the name. The framing is placed on the first component, the
    others have framing 0.
    """
    # the components are ordered by the first of their nodes
    order = {node: i for i, node in enumerate(_sorted_names(k.nodes))}
    all_nodes = set(k.nodes)

    components = []
    for nodes in sorted(_disjoint_components_nodes(k), key=lambda nodes: min(order[node] for node in nodes)):
        component = k.copy()
        component.attr.pop("name", None)
        component.remove_nodes_from(all_nodes - nodes, remove_incident_endpoints=False)
        if k.framing is not None and components:
            component.framing = 0
        components.append(component)
    return components


def disjoint_union(*knots: Diagram, return_relabel_dicts: bool = False) -> Diagram | tuple[Diagram, list[dict]]:
    """Return the disjoint union of diagrams. The nodes are renamed to a, b, c, ...

    The framing is the sum of the framings. The union has no name, the other attributes of the diagrams are kept. A
    single diagram is only copied.

    Args:
        *knots: Diagrams of the same type.
        return_relabel_dicts: If True, return also the list of dictionaries {old name: new name}, one for each diagram.

    Raises:
        ValueError: If no diagrams are given.
        TypeError: If the diagrams are not of the same type.

    Example:
        >>> import knotpy as kp
        >>> k = kp.disjoint_union(kp.link("L2a_1"), kp.knot("0_1"))
        >>> k
        Diagram a → X(b3 b2 b1 b0), b → X(a3 a2 a1 a0), c → V(c1 c0)
    """
    if not knots:
        raise ValueError("No diagrams provided.")
    if len({type(k) for k in knots}) != 1:
        types = ", ".join(sorted({type(k).__name__ for k in knots}))
        raise TypeError(f"Cannot create a disjoint sum of different diagram types ({types}).")

    if len(knots) == 1:
        union, relabel_dicts = knots[0].copy(), [{node: node for node in knots[0].nodes}]
        return (union, relabel_dicts) if return_relabel_dicts else union

    union = type(knots[0])()
    names = iter(generate_node_names(sum(len(k) for k in knots)))
    relabel_dicts = [{node: next(names) for node in k.nodes} for k in knots]

    for k, relabel in zip(knots, relabel_dicts):
        union.attr.update((key, value) for key, value in k.attr.items() if key not in ("name", "framing"))
        for node, inst in k.nodes.items():
            union.add_node(relabel[node], create_using=type(inst), degree=len(inst), **inst.attr)
        for node, inst in k.nodes.items():
            for position, ep in enumerate(inst):
                union.set_endpoint(
                    (relabel[node], position), (relabel[ep.node], ep.position), create_using=type(ep), **ep.attr
                )

    if any(k.framing is not None for k in knots):
        union.framing = sum(k.framing or 0 for k in knots)

    return (union, relabel_dicts) if return_relabel_dicts else union
