"""Classical crossings."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from knotpy.classes.endpoint import Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node.node import Node

__all__ = ["Crossing"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


class Crossing(Node):
    """Classical crossing, a node of degree 4.

    The positions 0 and 2 belong to the under-arc, the positions 1 and 3 to the over-arc.

    Raises:
        ValueError: If the degree is not 4.
    """

    def __init__(self, incoming_node_data: Sequence[Endpoint] | None = None, degree: int | None = 4, **attr: Any) -> None:
        if degree not in (None, 4):
            raise ValueError("Cannot create a crossing with degree not equal to four.")
        super().__init__(incoming_node_data, degree=4, **attr)

    def sign(self) -> int:
        """Return the sign (+1 or -1) of an oriented crossing.

        Raises:
            TypeError: If the crossing is not oriented.
        """
        if not all(isinstance(ep, (IngoingEndpoint, OutgoingEndpoint)) for ep in self):
            raise TypeError("Cannot determine the sign of an unoriented crossing.")
        # the sign is -1 if the arcs at positions 0 and 1 are both ingoing or both outgoing
        return -1 if type(self[0]) is type(self[1]) else 1

    def __str__(self) -> str:
        return "X" + super().__str__()
