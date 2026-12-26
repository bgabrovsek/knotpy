"""Virtual crossings."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node.node import Node

__all__ = ["VirtualCrossing"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


class VirtualCrossing(Node):
    """Virtual crossing, a node of degree 4 without over/under information.

    Raises:
        ValueError: If the degree is not 4.
    """

    def __init__(self, incoming_node_data: Sequence[Endpoint] | None = None, degree: int | None = 4, **attr: Any) -> None:
        if degree not in (None, 4):
            raise ValueError("Cannot create a virtual crossing with degree not equal to four.")
        super().__init__(incoming_node_data, degree=4, **attr)

    def __str__(self) -> str:
        return "VX" + super().__str__()
