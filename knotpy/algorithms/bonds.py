"""Bonded knots, i.e. trivalent graphs where every vertex lies on exactly one (colored) bond."""

from __future__ import annotations

__all__ = ["is_colored_bonded_knot", "bond_colorings"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from itertools import combinations
from typing import Any

from knotpy.algorithms.topology import edges
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import Diagram


def _validate_bonded_knot_candidate(k: Diagram, k_edges: list[list[Endpoint]]) -> None:
    """Raise a ValueError if ``k`` is not a trivalent graph without closed components."""
    if unsupported := [node for node in k.nodes if not isinstance(k.nodes[node], (Vertex, Crossing))]:
        raise ValueError(
            f"Bond colorings support only vertices and classical crossings; unsupported nodes: {unsupported}."
        )

    if not k.vertices:
        raise ValueError("A bonded-knot candidate must contain trivalent vertices.")

    if invalid := [(vertex, k.degree(vertex)) for vertex in k.vertices if k.degree(vertex) != 3]:
        raise ValueError(f"Every graph vertex must be trivalent; invalid vertex degrees: {invalid}.")

    if any(isinstance(k.nodes[edge[0].node], Crossing) for edge in k_edges):
        raise ValueError(
            "A bonded-knot candidate cannot contain closed components that do not start and end at graph vertices."
        )


def is_colored_bonded_knot(k: Diagram) -> bool:
    """Return True if every edge has only one color and every vertex lies on exactly one colored edge."""
    if any(len({ep.attr.get("color") for ep in edge}) != 1 for edge in edges(k)):
        return False
    return all(sum("color" in ep.attr for ep in k.endpoints[v]) == 1 for v in k.vertices)


def bond_colorings(bonded_knot: Diagram, bond_color: Any, non_bonded_color: Any) -> list[Diagram]:
    """Return all diagrams obtained by choosing the bonds, i.e. edges that cover every vertex exactly once.

    Args:
        bonded_knot: Trivalent graph without closed components.
        bond_color: Color of the bonds.
        non_bonded_color: Color of the other edges. If None, the other edges have no color.

    Raises:
        ValueError: If ``bond_color`` is None or if the diagram is not a trivalent graph.

    Example:
        >>> import knotpy as kp
        >>> len(kp.bond_colorings(kp.theta("t3_1"), "red", None))
        3
    """
    if bond_color is None:
        raise ValueError("bond_color cannot be None.")

    k_edges = edges(bonded_knot)
    _validate_bonded_knot_candidate(bonded_knot, k_edges)
    number_of_bonds = len(k_edges) // 3

    colorings = []
    for bonds in combinations(k_edges, number_of_bonds):
        if len({edge[i].node for edge in bonds for i in (0, -1)}) != 2 * number_of_bonds:
            continue  # two bonds share a vertex

        k = bonded_knot.copy()
        for ep in k.endpoints:
            if non_bonded_color is None:
                ep.attr.pop("color", None)
            else:
                ep.attr["color"] = non_bonded_color

        for edge in bonds:
            for ep in edge:
                k.endpoints[ep.node, ep.position].attr["color"] = bond_color

        colorings.append(k)

    return colorings
