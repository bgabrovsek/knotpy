"""Views of nodes, endpoints, arcs, and faces of a planar diagram.

A view does not store any data, it always reflects the current state of the diagram. As with dictionaries,
nodes should not be added or removed while iterating over a view.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Iterator, Mapping, Set
from itertools import chain
from typing import Any

from knotpy.classes.endpoint import Arc, Endpoint
from knotpy.classes.node import Node
from knotpy.classes.node.node import _sorted_names

__all__ = ["NodeView", "EndpointView", "FilteredNodeView", "FaceView", "ArcView"]


class NodeView(Mapping, Set):
    """View of the nodes, a mapping from node identifiers to nodes.

    Set operations, e.g. ``k.nodes - {"a"}``, act on the node identifiers and return a set.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
        >>> list(k.nodes)
        ['a', 'b']
        >>> k.nodes["a"][1]  # the endpoint adjacent to ("a", 1)
        b1
    """

    __slots__ = ("_nodes",)

    def __init__(self, nodes: dict[Hashable, Node]) -> None:
        self._nodes = nodes

    # Pickling

    def __getstate__(self) -> dict[str, Any]:
        return {"_nodes": self._nodes}

    def __setstate__(self, state: dict[str, Any]) -> None:
        self._nodes = state["_nodes"]

    # Mapping

    def __len__(self) -> int:
        """Return the number of nodes."""
        return len(self._nodes)

    def __iter__(self) -> Iterator[Hashable]:
        """Iterate over the node identifiers."""
        return iter(self._nodes)

    def __contains__(self, key: object) -> bool:
        """Return True if the node exists."""
        return key in self._nodes

    def __getitem__(self, key: Hashable | Endpoint) -> Node | Endpoint:
        """Return a node, or the twin of an endpoint.

        Raises:
            KeyError: If the node does not exist.
        """
        if key in self._nodes:
            return self._nodes[key]
        if isinstance(key, Endpoint):
            return self._nodes[key.node][key.position]
        raise KeyError(f"{key}")

    def __setitem__(self, key: Hashable | Endpoint, value: Node | Endpoint) -> None:
        """Set a node, or the twin of an endpoint."""
        if isinstance(key, Endpoint):
            self._nodes[key.node][key.position] = value
        else:
            self._nodes[key] = value

    # Set

    @classmethod
    def _from_iterable(cls, it: Iterable[Any]) -> set[Any]:
        """Return the result of a set operation."""
        return set(it)

    def __str__(self) -> str:
        return repr(self)

    def __repr__(self) -> str:
        return ", ".join(f"{node} → {self._nodes[node]}" for node in _sorted_names(self))


class FilteredNodeView(NodeView):
    """View of the nodes of a given type, e.g. crossings."""

    __slots__ = ("_node_type",)

    def __init__(self, nodes: dict[Hashable, Node], node_type: type[Node]) -> None:
        super().__init__(nodes)
        self._node_type = node_type

    def __getstate__(self) -> dict[str, Any]:
        return {"_nodes": self._nodes, "_node_type": self._node_type}

    def __setstate__(self, state: dict[str, Any]) -> None:
        super().__setstate__(state)
        self._node_type = state["_node_type"]

    def __len__(self) -> int:
        """Return the number of nodes of the given type."""
        return sum(1 for _ in self)

    def __bool__(self) -> bool:
        """Return True if there is a node of the given type."""
        return any(True for _ in self)

    def __iter__(self) -> Iterator[Hashable]:
        """Iterate over the identifiers of the nodes of the given type."""
        return (node for node, node_inst in self._nodes.items() if isinstance(node_inst, self._node_type))

    def __contains__(self, key: object) -> bool:
        """Return True if the node exists and is of the given type."""
        return key in self._nodes and isinstance(self._nodes[key], self._node_type)

    def __getitem__(self, key: Hashable) -> Node:
        """Return a node.

        Raises:
            KeyError: If the node does not exist or is not of the given type.
        """
        if key not in self:
            raise KeyError(f"{key}")
        return self._nodes[key]


class EndpointView(NodeView):
    """View of the endpoints.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
        >>> list(k.endpoints)
        [b0, b1, a0, a1]
        >>> k.endpoints["a"]  # endpoints at the node a
        [a0, a1]
        >>> k.endpoints["a", 1]
        a1
    """

    __slots__ = ()

    def __len__(self) -> int:
        """Return the number of endpoints."""
        return sum(len(node_inst) for node_inst in self._nodes.values())

    def __iter__(self) -> Iterator[Endpoint]:
        """Iterate over all endpoints."""
        return chain(*self._nodes.values())

    def __contains__(self, key: object) -> bool:
        """Return True if the endpoint, or the pair (node, position), exists."""
        try:
            node, position = key
            return node in self._nodes and 0 <= position < len(self._nodes[node])
        except (TypeError, ValueError):
            return False

    def __getitem__(self, key: Hashable | Endpoint | tuple[Hashable, int]) -> list[Endpoint] | Endpoint:
        """Return the endpoints at a node in CCW order, or the endpoint given by a pair (node, position).

        Raises:
            KeyError: If the node does not exist.
        """
        if key in self._nodes:
            return [self._nodes[ep.node][ep.position] for ep in self._nodes[key]]

        if isinstance(key, (tuple, Endpoint)):
            node, position = key
            twin = self._nodes[node][position]
            return self._nodes[twin.node][twin.position]

        raise KeyError(f"{key}")

    def __repr__(self) -> str:
        return ", ".join(
            f"{node} → ({' '.join(str(ep) for ep in self[node])})" for node in _sorted_names(self._nodes)
        )


class ArcView(NodeView):
    """View of the arcs. An arc is a frozenset of two endpoints.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
        >>> len(k.arcs)
        2
        >>> k.arcs["a", 1] == {k.endpoints["a", 1], k.endpoints["b", 1]}
        True
        >>> k.arcs["a"] == [k.arcs["a", 0], k.arcs["a", 1]]
        True
    """

    __slots__ = ()

    def __len__(self) -> int:
        """Return the number of arcs."""
        return sum(len(node_inst) for node_inst in self._nodes.values()) // 2

    def __iter__(self) -> Iterator[Arc]:
        """Iterate over all arcs."""
        visited: set[Endpoint] = set()
        for ep in chain(*self._nodes.values()):
            if ep not in visited:
                twin = self._nodes[ep.node][ep.position]
                visited.add(twin)
                yield frozenset((twin, ep))

    def __contains__(self, arc: object) -> bool:
        """Return True if the pair of endpoints is an arc."""
        try:
            ep1, ep2 = arc
            return self._nodes[ep1.node][ep1.position] == ep2 and self._nodes[ep2.node][ep2.position] == ep1
        except (TypeError, ValueError, AttributeError, LookupError):
            return False

    def __getitem__(self, key: Hashable | Endpoint | tuple[Hashable, int]) -> Arc | list[Arc]:
        """Return the arc of an endpoint, or the list of arcs at a node in CCW order (loops appear once).

        Args:
            key: Endpoint, pair (node, position), or node identifier.

        Raises:
            KeyError: If the node does not exist.
        """
        if key in self._nodes:
            arcs = []
            for position, ep in enumerate(self._nodes[key]):
                if ep.node != key or ep.position > position:
                    arcs.append(frozenset((self._nodes[ep.node][ep.position], ep)))
            return arcs

        if isinstance(key, (tuple, Endpoint)):
            node, position = key
            twin = self._nodes[node][position]
            return frozenset((self._nodes[twin.node][twin.position], twin))

        raise KeyError(f"{key}")

    def __repr__(self) -> str:
        return ", ".join(" ↔ ".join(str(ep) for ep in sorted(arc, key=str)) for arc in self)


class FaceView(NodeView):
    """View of the faces (regions). A face is a tuple of endpoints that lie on its boundary, in CCW order.

    From each arc on the boundary, the face contains the endpoint at which the arc ends when we travel around
    the face. The first endpoint is arbitrary.

    If the diagram is disconnected, the faces of each component are listed separately, as if
    the components were on different spheres. Nodes of degree 0 have no faces.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_knotpy_notation("a=V(b0 b1) b=V(a0 a1)")
        >>> sorted(sorted(face) for face in k.faces)
        [[a0, b1], [a1, b0]]
    """

    __slots__ = ()

    def __len__(self) -> int:
        """Return the number of faces."""
        return sum(1 for _ in self)

    def __iter__(self) -> Iterator[tuple[Endpoint, ...]]:
        """Iterate over all faces."""
        unused_endpoints: set[Endpoint] = set(chain(*self._nodes.values()))
        while unused_endpoints:
            ep = unused_endpoints.pop()
            face = []
            while True:
                face.append(ep)
                ep = self._nodes[ep.node][(ep.position - 1) % len(self._nodes[ep.node])]
                if ep not in unused_endpoints:
                    break
                unused_endpoints.remove(ep)
            yield tuple(face)

    def __contains__(self, face: object) -> bool:
        """Return True if the tuple of endpoints is a face, regardless of the first endpoint."""
        if not isinstance(face, tuple):
            return False
        return any(face in (f[i:] + f[:i] for i in range(len(f))) for f in self if len(f) == len(face))

    def __getitem__(self, key: Any) -> Any:
        """Not supported, faces do not have identifiers."""
        raise NotImplementedError("Faces do not have identifiers.")

    def __repr__(self) -> str:
        return ", ".join(f"({' '.join(str(ep) for ep in face)})" for face in self)
