"""Endpoints of arcs."""

from __future__ import annotations

from collections.abc import Collection, Hashable, Iterator
from typing import Any

from knotpy.utils.decorators import total_ordering_from_compare
from knotpy.utils.dict_utils import compare_dicts

__all__ = ["Endpoint", "IngoingEndpoint", "OutgoingEndpoint", "Arc"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"


def _dict2str(d: dict[str, Any]) -> str:
    """Return attributes as a short string.

    Example:
        >>> _dict2str({"color": "red", "locked": True, "hidden": False})
        '[color=red,locked,!hidden]'
    """
    if not d:
        return ""
    items = []
    for key, value in d.items():
        if isinstance(value, bool):
            items.append(f"{key}" if value else f"!{key}")
        else:
            items.append(f"{key}={value}")
    return "[" + ",".join(items) + "]"


@total_ordering_from_compare
class Endpoint:
    """Endpoint of an arc, given by a node and a position at the node.

    The endpoints at a node of degree n have positions 0, 1, ..., n - 1 in CCW order. Every endpoint has a twin, the
    endpoint at the other end of the arc. In oriented diagrams, the subclasses :class:`IngoingEndpoint`
    and :class:`OutgoingEndpoint` are used.

    Endpoints are equal if they have the same type, node, and position. The attributes are ignored.

    Attributes:
        node (Hashable): Node identifier.
        position (int): Position at the node.
        attr (dict[str, Any]): Endpoint attributes (e.g., color).

    Example:
        >>> ep = Endpoint("a", 2, color="red")
        >>> node, position = ep
        >>> ep["color"]
        'red'
    """

    def __init__(self, node: Hashable, position: int, **attr: Any) -> None:
        self.node = node
        self.position = int(position)
        self.attr = attr

    def __iter__(self) -> Iterator:
        """Iterate over the pair (node, position)."""
        return iter((self.node, self.position))

    def __str__(self) -> str:
        """Return a short description, e.g. ``a2``, ``a2i[color=red]`` (ingoing), ``(5,2)o`` (outgoing)."""
        s = f"{self.node}{self.position}" if isinstance(self.node, str) else f"({self.node},{self.position})"
        if type(self) is IngoingEndpoint:
            s += "i"
        elif type(self) is OutgoingEndpoint:
            s += "o"
        return s + _dict2str(self.attr)

    def __repr__(self) -> str:
        return str(self)

    def __hash__(self) -> int:
        return hash((type(self), self.node, self.position))

    def _compare(self, other: Endpoint, compare_attributes: bool | Collection[str] = False) -> int:
        """Compare two endpoints by type (outgoing < ingoing), node, position, and (optionally) attributes.

        Args:
            other: Endpoint to compare with.
            compare_attributes: If True, compare all attributes. If a collection, compare only these attributes.

        Returns:
            int: -1 if ``self < other``, 0 if they are equal, 1 if ``self > other``.

        Raises:
            TypeError: If only one of the endpoints is oriented.
        """
        if type(self) is not type(other):
            if type(self) is Endpoint:
                raise TypeError("Cannot compare unoriented endpoints with oriented endpoints")
            if type(other) is Endpoint:
                raise TypeError("Cannot compare oriented endpoints with unoriented endpoints")
            return 1 if type(self) is IngoingEndpoint else -1

        if self.node != other.node:
            return 1 if self.node > other.node else -1

        if self.position != other.position:
            return 1 if self.position > other.position else -1

        return _compare_attributes(self.attr, other.attr, compare_attributes)

    # Attributes

    def __getitem__(self, key: str) -> Any:
        """Return an attribute, or None if it does not exist."""
        return self.attr.get(key)

    def __setitem__(self, key: str, value: Any) -> None:
        """Set an attribute."""
        self.attr[key] = value

    def __contains__(self, key: str) -> bool:
        """Return True if the attribute exists."""
        return key in self.attr

    def get(self, key: str, default: Any = None) -> Any:
        """Return an attribute, or ``default`` if it does not exist."""
        return self.attr.get(key, default)

    # Orientation

    @staticmethod
    def is_oriented() -> bool:
        """Return True for ingoing and outgoing endpoints."""
        return False

    @staticmethod
    def reverse_type() -> type[Endpoint]:
        """Return the endpoint type with the opposite orientation (for unoriented endpoints, the same type)."""
        return Endpoint


class IngoingEndpoint(Endpoint):
    """Endpoint at which the arc enters the node."""

    @staticmethod
    def is_oriented() -> bool:
        return True

    @staticmethod
    def reverse_type() -> type[OutgoingEndpoint]:
        return OutgoingEndpoint


class OutgoingEndpoint(Endpoint):
    """Endpoint at which the arc leaves the node."""

    @staticmethod
    def is_oriented() -> bool:
        return True

    @staticmethod
    def reverse_type() -> type[IngoingEndpoint]:
        return IngoingEndpoint


def _compare_attributes(attr1: dict, attr2: dict, compare_attributes: bool | Collection[str], exclude_keys=None) -> int:
    """Compare all attributes, or only those in the collection ``compare_attributes``."""
    if not compare_attributes:
        return 0
    if isinstance(compare_attributes, (set, frozenset, list, tuple)):
        return compare_dicts(attr1, attr2, exclude_keys=exclude_keys, include_only_keys=compare_attributes)
    return compare_dicts(attr1, attr2, exclude_keys=exclude_keys)


#: An arc is a pair of twin endpoints.
Arc = frozenset[Endpoint]
