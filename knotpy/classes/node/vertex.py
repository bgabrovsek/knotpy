"""Vertices."""

from knotpy.classes.node.node import Node

__all__ = ["Vertex"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


class Vertex(Node):
    """Vertex of a graph, of any degree."""

    def __str__(self) -> str:
        return "V" + super().__str__()
