"""Check if a diagram is valid."""

from __future__ import annotations

__all__ = ["sanity_check", "sanity_check_raise_exception"]
__version__ = "0.2"
__author__ = "Boštjan Gabrovšek"

from knotpy.classes.endpoint import Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node import Crossing, VirtualCrossing
from knotpy.classes.planardiagram import Diagram, DiagramCollection, PlanarDiagram


def sanity_check_raise_exception(k: Diagram | DiagramCollection) -> bool:
    """Raise a ValueError if the diagram is not valid, otherwise return True.

    A diagram is valid if

    - the endpoints exist and twins are paired, i.e. the twin of the twin of an endpoint is the endpoint itself,
    - the crossings have degree 4,
    - the diagram is planar, i.e. each component has Euler characteristic 2,
    - in an oriented diagram, each arc has an outgoing and an ingoing endpoint, and each arc that enters a crossing
      leaves it at the opposite position.

    Args:
        k: Diagram or a collection of diagrams.

    Raises:
        TypeError: If ``k`` is not a diagram or a collection of diagrams.
        ValueError: If the diagram, or one of the diagrams, is not valid.
    """
    from knotpy.algorithms.disjoint_union import number_of_disjoint_components  # avoids a circular import

    if isinstance(k, (list, set, frozenset, tuple)):
        return all(sanity_check_raise_exception(diagram) for diagram in k)
    if not isinstance(k, PlanarDiagram):
        raise TypeError(f"Expected a PlanarDiagram/OrientedPlanarDiagram, got {type(k)}")

    # endpoints and twins
    endpoint_types = (OutgoingEndpoint, IngoingEndpoint) if k.is_oriented() else (Endpoint,)
    for node in k.nodes:
        for position, twin in enumerate(k.nodes[node]):
            if twin is None:
                raise ValueError(f"The endpoint {(node, position)} is not connected")
            if type(twin) not in endpoint_types:
                raise ValueError(f"The endpoint {twin} has a wrong type {type(twin).__name__} for {type(k).__name__}")
            if twin.node not in k.nodes:
                raise ValueError(f"The endpoint {(node, position)} is connected to a missing node {twin.node}")
            if not 0 <= twin.position < k.degree(twin.node):
                raise ValueError(f"The endpoint {(node, position)} is connected to a missing endpoint {twin}")
            if tuple(twin) == (node, position):
                raise ValueError(f"The endpoint {(node, position)} is connected to itself")
            ep = k.nodes[twin.node][twin.position]
            if ep is None or tuple(ep) != (node, position):
                raise ValueError(f"The endpoint {(node, position)} is connected to {twin}, which is connected to {ep}")
            if k.is_oriented() and type(ep) is type(twin):
                raise ValueError(f"The arc between {ep} and {twin} is not oppositely oriented")

    # crossings
    for node, inst in k.nodes.items():
        if isinstance(inst, (Crossing, VirtualCrossing)):
            if len(inst) != 4:
                raise ValueError(f"The crossing {node} has degree {len(inst)}")
            if k.is_oriented() and (type(inst[0]) is type(inst[2]) or type(inst[1]) is type(inst[3])):
                raise ValueError(f"The opposite endpoints of the crossing {node} must have opposite orientations")

    # planarity (nodes of degree 0 are isolated and have no faces)
    isolated = sum(len(inst) == 0 for inst in k.nodes.values())
    components = number_of_disjoint_components(k) - isolated
    euler_characteristic = len(k) - isolated - len(k.arcs) + sum(1 for _ in k.faces)
    if euler_characteristic != 2 * components:
        raise ValueError(
            f"The diagram is not planar, Euler characteristic {euler_characteristic} != {2 * components} "
            f"(2 × components). Diagram: {k}"
        )

    return True


def sanity_check(k: Diagram | DiagramCollection) -> bool:
    """Return True if the diagram, or all diagrams of a collection, are valid.

    See :func:`sanity_check_raise_exception` for the conditions.
    """
    try:
        return sanity_check_raise_exception(k)
    except ValueError:
        return False
