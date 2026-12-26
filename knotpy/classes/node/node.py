"""Base class of nodes."""

from __future__ import annotations

from abc import ABC
from collections.abc import Collection, Hashable, Iterable, Iterator, Sequence
from typing import Any

from knotpy.classes.endpoint import Endpoint, _compare_attributes
from knotpy.utils.decorators import total_ordering_from_compare

__all__ = ["Node"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


@total_ordering_from_compare
class Node(ABC):
    """Node of a planar diagram, i.e. the CCW sequence of adjacent endpoints.

    The endpoint at position i is the twin of the i-th endpoint of the node, i.e. the other end of the arc
    that emanates from the node at position i. It is None if the arc is not set yet.

    Nodes are equal if they have the same type and adjacent endpoints. The attributes are ignored.

    Args:
        incoming_node_data: Adjacent endpoints.
        degree: Degree of the node. The missing endpoints are set to None.
        **attr: Node attributes.

    Raises:
        ValueError: If there are more endpoints than the degree.

    Attributes:
        attr (dict[str, Any]): Node attributes (e.g., color).
        _inc (list[Endpoint | None]): Adjacent endpoints in CCW order.
    """

    attr: dict[str, Any]
    _inc: list[Endpoint | None]

    def __init__(
        self,
        incoming_node_data: Sequence[Endpoint] | None = None,
        degree: int | None = None,
        **attr: Any,
    ) -> None:
        self.attr = attr
        self._inc = list(incoming_node_data or [])

        if degree is not None:
            if len(self._inc) > degree:
                raise ValueError(f"Cannot create node {self._inc} larger than its degree ({degree})")
            self._inc.extend([None] * (degree - len(self._inc)))

    # Sequence of adjacent endpoints

    def __iter__(self) -> Iterator[Endpoint]:
        """Iterate over the adjacent endpoints in CCW order."""
        return iter(self._inc)

    def __getitem__(self, position: int) -> Endpoint:
        """Return the adjacent endpoint at a position."""
        return self._inc[position]

    def __setitem__(self, position: int, endpoint: Endpoint) -> None:
        """Set the adjacent endpoint at a position."""
        self._inc[position] = endpoint

    def __delitem__(self, position: int) -> None:
        """Delete a position. The positions that follow are shifted by one."""
        del self._inc[position]

    def append(self, item: Endpoint | None) -> None:
        """Add a position with the adjacent endpoint ``item``."""
        self._inc.append(item)

    def __len__(self) -> int:
        """Return the degree."""
        return len(self._inc)

    def degree(self) -> int:
        """Return the degree."""
        return len(self._inc)

    # Comparison

    def __hash__(self) -> int:
        return hash((type(self), *self._inc))

    def _compare(self, other: Node, compare_attributes: bool | Collection[str] = False) -> int:
        """Compare two nodes by degree, type name, adjacent endpoints, and (optionally) attributes.

        Args:
            other: Node to compare with.
            compare_attributes: If True, compare all attributes of the nodes and endpoints. If a
                collection, compare only these attributes.

        Returns:
            int: -1 if ``self < other``, 0 if they are equal, 1 if ``self > other``.
        """
        if len(self) != len(other):
            return -1 if len(self) < len(other) else 1

        self_name, other_name = type(self).__name__, type(other).__name__
        if self_name != other_name:
            return -1 if self_name < other_name else 1

        for ep, other_ep in zip(self, other):
            if ep is None or other_ep is None:  # an endpoint that is not set is the smallest
                result = (ep is not None) - (other_ep is not None)
            else:
                result = ep._compare(other_ep, compare_attributes)
            if result:
                return result

        return _compare_attributes(self.attr, other.attr, compare_attributes)

    def __str__(self) -> str:
        """Return a short description, e.g. ``(b0 c3 ?) color=red``, where ``?`` is an endpoint that is not set."""
        endpoints = " ".join("?" if ep is None else str(ep) for ep in self)
        return f"({endpoints})" + "".join(f" {key}={value}" for key, value in self.attr.items())


def _sorted_names(names: Iterable[Hashable]) -> list[Hashable]:
    """Return sorted node identifiers, also if they are of different types (e.g. integers and strings)."""
    names = list(names)
    try:
        return sorted(names)
    except TypeError:
        return sorted(names, key=lambda name: (type(name).__name__, str(name)))
