"""Planar diagrams of knots, links, spatial graphs, knotoids, and related structures."""

from __future__ import annotations

from collections.abc import Collection, Hashable, Iterable, Sequence
from functools import cached_property
from itertools import chain
from typing import Any

from knotpy.classes._abstractdiagram import _CrossingDiagram, _VertexDiagram, _VirtualCrossingDiagram
from knotpy.classes.endpoint import Endpoint, IngoingEndpoint, OutgoingEndpoint, _compare_attributes
from knotpy.classes.node import Node
from knotpy.classes.node.node import _sorted_names
from knotpy.classes.views import ArcView, EndpointView, FaceView, NodeView
from knotpy.utils.decorators import total_ordering_from_compare
from knotpy.utils.parsing import parse_arcs

__all__ = ["PlanarDiagram", "OrientedPlanarDiagram", "Diagram", "DiagramCollection", "UnorientedDiagramCollection"]
__version__ = "0.1.1"
__author__ = "Boštjan Gabrovšek"

# descriptions of the endpoints at an oriented crossing: (names, positions, endpoint type)
_ENDPOINT_DESCRIPTIONS = (
    (("oi", "io", "over ingoing", "ingoing over"), slice(1, None, 2), IngoingEndpoint),
    (("oo", "over outgoing", "outgoing over"), slice(1, None, 2), OutgoingEndpoint),
    (("ui", "iu", "under ingoing", "ingoing under"), slice(0, None, 2), IngoingEndpoint),
    (("uo", "ou", "under outgoing", "outgoing under"), slice(0, None, 2), OutgoingEndpoint),
)


class _NodeCachedPropertyResetter:
    """Data descriptor for ``_nodes`` that resets the cached views (nodes, arcs, crossings, ...).

    The views refer to the dictionary ``_nodes``, so they must be created again when ``_nodes`` is replaced by
    another dictionary. See https://docs.python.org/3/howto/descriptor.html.

    Args:
        *property_names: Names of the cached properties to reset.
    """

    def __init__(self, *property_names: str) -> None:
        self._property_names = property_names

    def __set__(self, obj: PlanarDiagram, value: dict[Hashable, Node]) -> None:
        """Set ``_nodes`` and reset the cached properties."""
        od = obj.__dict__
        od["_nodes"] = value
        for name in self._property_names:
            od.pop(name, None)


@total_ordering_from_compare
class PlanarDiagram(_CrossingDiagram, _VertexDiagram, _VirtualCrossingDiagram):
    """Planar diagram for spatial graphs, knots, links, and related structures.

    A diagram consists of nodes (vertices, crossings, and virtual crossings). A node of degree n has endpoints at the
    positions 0, 1, ..., n - 1 in CCW order. An arc is a pair of endpoints, called twins. The endpoint at
    the node v and position i can be given as the pair (v, i). At a crossing, the endpoints 0 and 2 belong
    to the under-arc.

    Diagrams are equal if they have the same nodes, arcs, framing, and attributes. They are not
    compared up to isotopy or relabeling of nodes, see :func:`canonical`.

    Args:
        incoming_diagram_data: Diagram to copy or the name of a knot, link, theta curve or handcuff link,
            e.g. ``"3_1"``. If omitted, the diagram is empty.
        **attr: Diagram attributes (e.g., ``name``, ``framing``).

    Attributes:
        _nodes (dict[Hashable, Node]): Mapping from node identifiers to nodes.
        attr (dict[str, Any]): Diagram attributes (e.g., name, framing).

    Example:
        >>> k = PlanarDiagram(name="Hopf link")
        >>> k.add_crossings_from(["a", "b"])
        >>> k.set_arcs_from("a0b3,a1b2,a2b1,a3b0")
        >>> k
        Diagram named Hopf link a → X(b3 b2 b1 b0), b → X(a3 a2 a1 a0)
    """

    _nodes: dict[Hashable, Node] = _NodeCachedPropertyResetter(
        "nodes", "endpoints", "arcs", "faces", "vertices", "crossings", "virtual_crossings"
    )

    def __init__(self, incoming_diagram_data: Any | None = None, **attr: Any) -> None:
        super().__init__()
        planar_diagram_from_data(incoming_data=incoming_diagram_data, create_using=self)
        self.attr.update(attr)

    def clear(self) -> None:
        """Remove all nodes and attributes from the diagram."""
        self._nodes = {}
        self.attr: dict[str, Any] = {}

    def copy(self, copy_using: type[PlanarDiagram] | None = None, **attr: Any) -> PlanarDiagram:
        """Return a copy of the diagram. The copy of a frozen diagram is not frozen.

        Args:
            copy_using: Type of the new diagram, by default the same type. If it is unoriented, the
                orientation is forgotten.
            **attr: Diagram attributes to add or change.

        Raises:
            ValueError: If the diagram is unoriented and ``copy_using`` is oriented, use :func:`orient` instead.
        """
        the_copy = planar_diagram_from_data(incoming_data=self, create_using=copy_using or type(self))
        the_copy.attr.update(attr)
        return the_copy

    # Views

    @cached_property
    def nodes(self) -> NodeView:
        """View of the nodes, see :class:`NodeView`."""
        return NodeView(self._nodes)

    @cached_property
    def endpoints(self) -> EndpointView:
        """View of the endpoints, see :class:`EndpointView`."""
        return EndpointView(self._nodes)

    @cached_property
    def arcs(self) -> ArcView:
        """View of the arcs (pairs of endpoints), see :class:`ArcView`."""
        return ArcView(self._nodes)

    @cached_property
    def faces(self) -> FaceView:
        """View of the faces (regions enclosed by arcs), see :class:`FaceView`."""
        return FaceView(self._nodes)

    # Comparison

    def __len__(self) -> int:
        """Return the number of nodes."""
        return len(self._nodes)

    def _compare(self, other: PlanarDiagram, compare_attributes: bool | Collection[str] = True) -> int:
        """Compare two diagrams by structure and (optionally) attributes.

        The ordering is defined by:
        1) number of nodes, 2) number of endpoints, 3) degree sequence, 4) node identifiers,
        5) nodes with adjacent endpoints, 6) framing (None is 0), 7) diagram attributes.

        The name and the diagram attributes that start with an underscore are ignored.

        Args:
            other: Diagram of the same type.
            compare_attributes: If True, compare all attributes of the diagram, nodes, and endpoints. If a
                collection, compare only these attributes. If False, ignore the attributes.

        Returns:
            int: -1 if ``self < other``, 0 if they are equal, 1 if ``self > other``.

        Raises:
            TypeError: If the diagrams are not of the same type.
        """
        if type(self) is not type(other):
            raise TypeError(f"Cannot compare {type(self)} with {type(other)}.")

        # 1) number of nodes
        if len(self) != len(other):
            return -1 if len(self) < len(other) else 1

        # 2) number of endpoints, 3) degree sequence
        self_degrees = sorted(len(node_inst) for node_inst in self._nodes.values())
        other_degrees = sorted(len(node_inst) for node_inst in other._nodes.values())
        if self_degrees != other_degrees:
            return -1 if (sum(self_degrees), self_degrees) < (sum(other_degrees), other_degrees) else 1

        # 4) node identifiers
        self_names = _sorted_names(self._nodes)
        other_names = _sorted_names(other._nodes)
        if self_names != other_names:
            return -1 if self_names < other_names else 1

        # 5) nodes
        for node in self_names:
            if result := self._nodes[node]._compare(other._nodes[node], compare_attributes=compare_attributes):
                return result

        # 6) framing
        self_framing, other_framing = self.framing or 0, other.framing or 0
        if self_framing != other_framing:
            return -1 if self_framing < other_framing else 1

        # 7) attributes
        exclude_keys = {"name", "framing", "frozen"}
        exclude_keys |= {key for key in chain(self.attr, other.attr) if isinstance(key, str) and key.startswith("_")}
        return _compare_attributes(self.attr, other.attr, compare_attributes, exclude_keys=exclude_keys)

    def __hash__(self) -> int:
        """Return a hash based on the structure, colors, and framing.

        The hash changes if the diagram changes, so freeze the diagram before using it in a set or
        as a key of a dictionary.
        """
        return hash(
            (
                self.framing or 0,
                *(
                    (
                        type(node_inst),
                        node_inst.attr.get("color"),
                        *((ep, ep.attr.get("color")) if ep is not None else None for ep in node_inst),
                    )
                    for node_inst in (self._nodes[node] for node in _sorted_names(self._nodes))
                ),
            )
        )

    # Node operations

    def add_node(
        self,
        node_for_adding: Hashable,
        create_using: type[Node],
        degree: int | None = None,
        **attr: Any,
    ) -> None:
        """Add a node or update the attributes of an existing node.

        Args:
            node_for_adding: Node identifier.
            create_using: Node type (e.g., ``Vertex`` or ``Crossing``).
            degree: Degree of a new node.
            **attr: Node attributes (e.g., color).

        Raises:
            TypeError: If ``create_using`` is not a type.
            ValueError: If ``node_for_adding`` is None.
            NotImplementedError: If a node of a different type exists, use :meth:`convert_node` instead.
        """
        if not isinstance(create_using, type):
            raise TypeError(f"The node type must be given (e.g. Vertex or Crossing), got {create_using!r}.")
        if node_for_adding is None:
            raise ValueError(f"None cannot be a {create_using.__name__.lower()}")

        if node_for_adding not in self._nodes:
            self._nodes[node_for_adding] = create_using(degree=degree)
        elif type(self._nodes[node_for_adding]) is not create_using:
            raise NotImplementedError("Node type change not implemented")

        self._nodes[node_for_adding].attr.update(attr)

    def add_nodes_from(
        self,
        nodes_for_adding: Iterable[Hashable] | dict[Hashable, Node],
        create_using: type[Node] | None = None,
        **attr: Any,
    ) -> None:
        """Add or update multiple nodes with common attributes.

        Args:
            nodes_for_adding: Node identifiers. If a dictionary {identifier: node} is given, the types, degrees, and
                attributes of the nodes are used, but the arcs are not copied.
            create_using: Node type, not needed for a dictionary.
            **attr: Node attributes, can include ``degree``.
        """
        if isinstance(nodes_for_adding, dict):
            for node, inst in nodes_for_adding.items():
                self.add_node(node, create_using=type(inst), **({"degree": len(inst)} | inst.attr | attr))
        else:
            for node in nodes_for_adding:
                self.add_node(node, create_using=create_using, **attr)

    def permute_node(self, node: Hashable, permutation: dict[int, int] | Sequence[int]) -> None:
        """Permute the endpoints of a node.

        The endpoint at position i moves to the position ``permutation[i]``. If ``permutation`` is
        ``{0: 0, 1: 2, 2: 3, 3: 1}`` (or ``[0, 2, 3, 1]``), the endpoints [a, b, c, d] become [a, d, b, c].

        Args:
            node: Node identifier.
            permutation: Mapping or sequence describing the new positions.
        """
        # change the positions in the twins
        for position, twin in enumerate(list(self._nodes[node])):
            if twin is not None:
                ep = self._nodes[twin.node][twin.position]
                self._nodes[twin.node][twin.position] = type(ep)(node, permutation[position], **ep.attr)

        for position, twin in enumerate(list(self._nodes[node])):
            self._nodes[node][permutation[position]] = twin

    def convert_node(self, node_for_converting: Hashable, node_type: type[Node]) -> None:
        """Change the type of a node (e.g., from vertex to crossing).

        Args:
            node_for_converting: Node identifier.
            node_type: New node type (e.g., ``Crossing``).
        """
        node_inst = self._nodes[node_for_converting]
        if type(node_inst) is not node_type:
            self._nodes[node_for_converting] = node_type(node_inst._inc, degree=len(node_inst), **node_inst.attr)

    def convert_nodes(self, nodes_for_converting: Iterable[Hashable], node_type: type[Node]) -> None:
        """Change the type of multiple nodes, see :meth:`convert_node`."""
        for node in list(nodes_for_converting):
            self.convert_node(node, node_type)

    def remove_node(self, node_for_removing: Hashable, remove_incident_endpoints: bool = True) -> PlanarDiagram:
        """Remove a node and the arcs that emanate from it.

        Args:
            node_for_removing: Node identifier.
            remove_incident_endpoints: If False, the endpoints at the other ends of the arcs are not removed. They
                must be set again by :meth:`set_endpoint`, otherwise the diagram is not valid.

        Returns:
            PlanarDiagram: The same (modified) diagram.
        """
        if remove_incident_endpoints:
            self.remove_endpoints_from([ep for ep in self._nodes[node_for_removing] if ep.node != node_for_removing])
        del self._nodes[node_for_removing]
        return self

    def remove_nodes_from(self, nodes_for_removal: Iterable[Hashable], remove_incident_endpoints: bool = True) -> None:
        """Remove multiple nodes, see :meth:`remove_node`."""
        for node in list(nodes_for_removal):
            self.remove_node(node, remove_incident_endpoints)

    def degree(self, node: Hashable) -> int:
        """Return the degree of a node."""
        return len(self._nodes[node])

    def relabel_nodes(self, mapping: dict[Hashable, Hashable]) -> None:
        """Relabel nodes.

        Args:
            mapping: Mapping from old to new identifiers. Other nodes keep their identifiers.

        Raises:
            ValueError: If two nodes would get the same identifier.
        """
        nodes = {mapping.get(node, node): node_inst for node, node_inst in self._nodes.items()}
        if len(nodes) < len(self._nodes):
            raise ValueError("Two nodes cannot have the same identifier.")
        self._nodes = nodes
        for ep in chain(*nodes.values()):
            if ep is not None:
                ep.node = mapping.get(ep.node, ep.node)

    # Endpoint operations

    def set_endpoint(
        self,
        endpoint_for_setting: Endpoint | tuple[Hashable, int],
        adjacent_endpoint: Endpoint | tuple[Hashable, int],
        create_using: type[Endpoint] = Endpoint,
        **attr: Any,
    ) -> None:
        """Set the twin of an endpoint.

        This sets only one direction. To get a valid diagram, the twin of ``adjacent_endpoint`` must also be set
        to ``endpoint_for_setting``, see :meth:`set_arc`.

        Args:
            endpoint_for_setting: Endpoint or pair (node, position). If the node has a smaller degree, the
                missing positions are added.
            adjacent_endpoint: Endpoint or pair (node, position), the new twin.
            create_using: Type of the twin. If omitted, the type of ``adjacent_endpoint`` is used.
            **attr: Attributes of the twin, added to the attributes of ``adjacent_endpoint``.

        Raises:
            TypeError: If ``create_using`` is not a type.
            ValueError: If the twin is oriented and the diagram is not, or vice versa.
        """
        if isinstance(adjacent_endpoint, Endpoint):
            attr = adjacent_endpoint.attr | attr
            if create_using is Endpoint:
                create_using = type(adjacent_endpoint)

        if not isinstance(create_using, type):
            raise TypeError("Creating endpoint with create_using instance not yet supported.")

        if self.is_oriented() and not create_using.is_oriented():
            raise ValueError(
                f"Cannot add an unoriented endpoint ({create_using.__name__}) to an oriented diagram ({type(self).__name__})"
            )
        if not self.is_oriented() and create_using.is_oriented():
            raise ValueError(
                f"Cannot add an oriented ({create_using.__name__}) endpoint to an unoriented diagram ({type(self).__name__})"
            )

        node, position = endpoint_for_setting
        node_inst = self._nodes[node]
        while len(node_inst) <= position:
            node_inst.append(None)

        node_inst[position] = create_using(*adjacent_endpoint, **attr)

    def twin(self, endpoint: Endpoint | tuple[Hashable, int]) -> Endpoint:
        """Return the twin of an endpoint, i.e. the endpoint at the other end of the arc.

        Args:
            endpoint: Endpoint or pair (node, position).
        """
        node, position = endpoint
        return self._nodes[node][position]

    def endpoint_from_pair(self, endpoint_pair: Endpoint | tuple[Hashable, int | str]) -> Endpoint:
        """Return the endpoint of the diagram given by a pair (node, position).

        In an oriented diagram, the position at a crossing can also be described by ``"over ingoing"``,
        ``"over outgoing"``, ``"under ingoing"``, ``"under outgoing"``, or by the initials, e.g. ``"oi"``. The order
        of the words is not important.

        Args:
            endpoint_pair: Pair (node, position) or (node, description). An endpoint is returned unchanged.

        Raises:
            ValueError: If the description is not valid, or if the node is not an oriented crossing.
        """
        if isinstance(endpoint_pair, Endpoint):
            return endpoint_pair

        node, position = endpoint_pair
        if not isinstance(position, str):
            return self.twin(self.twin(endpoint_pair))

        if node not in self.crossings or not self.is_oriented():
            raise ValueError(f"Cannot get a descriptive endpoint from a node that is not an oriented crossing: {node}")

        for descriptions, positions, endpoint_type in _ENDPOINT_DESCRIPTIONS:
            if position.strip().lower() in descriptions:
                return next(ep for ep in self.endpoints[node][positions] if type(ep) is endpoint_type)

        raise ValueError(f"Unknown description {position} for endpoint {endpoint_pair}")

    def remove_endpoint(self, endpoint_for_removal: Endpoint | tuple[Hashable, int]) -> None:
        """Remove an endpoint. The positions of the endpoints that follow at the node are decreased by one.

        The twin is not removed, so the diagram is not valid until the twin is also removed, see :meth:`remove_arc`.

        Args:
            endpoint_for_removal: Endpoint or pair (node, position).
        """
        node, position = endpoint_for_removal
        node_inst = self._nodes[node]
        del node_inst[position]

        # shift the endpoints that follow, they are stored at their twins
        for twin in node_inst[position:]:
            if twin is None:
                continue
            twin_node, twin_position = twin
            if twin_node == node:  # loop
                if twin_position == position:
                    continue  # the twin of the removed endpoint
                if twin_position > position:
                    twin_position -= 1
            ep = self._nodes[twin_node][twin_position]
            self._nodes[twin_node][twin_position] = type(ep)(ep.node, ep.position - 1, **ep.attr)

    def remove_endpoints_from(self, endpoints_for_removal: Iterable[Endpoint | tuple[Hashable, int]]) -> None:
        """Remove multiple endpoints. The given positions are the positions before the removal.

        Args:
            endpoints_for_removal: Endpoints or pairs (node, position).
        """
        pairs = dict.fromkeys(tuple(self.endpoint_from_pair(ep)) for ep in endpoints_for_removal)
        # start with the largest position, so that the positions of the remaining endpoints do not change
        for pair in sorted(pairs, key=lambda pair: pair[1], reverse=True):
            self.remove_endpoint(pair)

    # Arc operations

    def set_arc(
        self,
        arc_for_setting: tuple[Endpoint | tuple[Hashable, int], Endpoint | tuple[Hashable, int]],
        **attr: Any,
    ) -> None:
        """Set an arc, i.e. set two endpoints as twins of each other.

        Args:
            arc_for_setting: Pair of endpoints, each is an endpoint or a pair (node, position). In an oriented
                diagram, the endpoints must be oriented.
            **attr: Attributes of both endpoints (e.g., color).

        Example:
            >>> k = PlanarDiagram()
            >>> k.add_vertices_from("ab")
            >>> k.set_arc((("a", 0), ("b", 0)), color="red")
        """
        v_endpoint, u_endpoint = arc_for_setting
        self.set_endpoint(v_endpoint, u_endpoint, **attr)
        self.set_endpoint(u_endpoint, v_endpoint, **attr)

    def set_arcs_from(
        self,
        arcs_for_adding: Iterable[tuple[Endpoint | tuple[Hashable, int], Endpoint | tuple[Hashable, int]]] | str,
        **attr: Any,
    ) -> None:
        """Set multiple arcs with common attributes.

        Args:
            arcs_for_adding: Pairs of endpoints or a string, e.g. ``"a1b4,c2d3"``. If a string is
                given, the missing nodes are added as vertices.
            **attr: Attributes of the endpoints.
        """
        if isinstance(arcs_for_adding, str):
            arcs_for_adding = parse_arcs(arcs_for_adding)
            self.add_vertices_from(node for arc in arcs_for_adding for node, _ in arc if node not in self._nodes)

        for arc in arcs_for_adding:
            self.set_arc(arc, **attr)

    def remove_arc(
        self, arc_for_removing: tuple[Endpoint | tuple[Hashable, int], Endpoint | tuple[Hashable, int]]
    ) -> None:
        """Remove an arc, given by its two endpoints. The degrees of the nodes decrease."""
        self.remove_endpoints_from(arc_for_removing)

    def remove_arcs_from(
        self, arcs_for_removing: Iterable[tuple[Endpoint | tuple[Hashable, int], Endpoint | tuple[Hashable, int]]]
    ) -> None:
        """Remove multiple arcs, see :meth:`remove_arc`."""
        self.remove_endpoints_from(chain(*arcs_for_removing))

    # Properties

    @staticmethod
    def is_oriented() -> bool:
        """Return True if the diagram is oriented."""
        return False

    @property
    def name(self) -> str:
        """Name of the diagram (empty if not set)."""
        return self.attr.get("name", "")

    @name.setter
    def name(self, name: str) -> None:
        self.attr["name"] = name

    @property
    def framing(self) -> int | None:
        """Blackboard framing, None if the diagram is unframed."""
        return self.attr.get("framing")

    @framing.setter
    def framing(self, framing: int | None) -> None:
        if self.is_frozen():
            raise RuntimeError("Cannot set framing of frozen diagram.")
        self.attr["framing"] = framing

    def is_framed(self) -> bool:
        """Return True if the diagram has a framing."""
        return self.framing is not None

    @property
    def number_of_nodes(self) -> int:
        """Number of nodes."""
        return len(self._nodes)

    @property
    def number_of_crossings(self) -> int:
        """Number of classical crossings."""
        return len(self.crossings)

    @property
    def number_of_vertices(self) -> int:
        """Number of vertices."""
        return len(self.vertices)

    @property
    def number_of_virtual_crossings(self) -> int:
        """Number of virtual crossings."""
        return len(self.virtual_crossings)

    @property
    def number_of_endpoints(self) -> int:
        """Number of endpoints."""
        return len(self.endpoints)

    @property
    def number_of_arcs(self) -> int:
        """Number of arcs."""
        return len(self.arcs)

    def __str__(self) -> str:
        """Return a description with the name, nodes, framing, and attributes."""
        attributes = " ".join(f"{key}={value}" for key, value in self.attr.items() if key not in {"name", "framing"})
        return "".join(
            [
                "Oriented diagram " if self.is_oriented() else "Diagram ",
                f"named {self.name} " if self.name else "",
                f"{self.nodes}" if self.nodes else "and no adjacencies",
                f" with framing {self.framing}" if self.framing is not None else "",
                f" ({attributes})" if attributes else "",
                " (frozen)" if self.is_frozen() else "",
            ]
        )

    def __repr__(self) -> str:
        return str(self)


class OrientedPlanarDiagram(PlanarDiagram):
    """Oriented planar diagram.

    Each arc consists of an :class:`OutgoingEndpoint` (where the arc starts) and
    an :class:`IngoingEndpoint` (where the arc ends).
    """

    @staticmethod
    def is_oriented() -> bool:
        return True


def planar_diagram_from_data(
    incoming_data: PlanarDiagram | str | None, create_using: type[PlanarDiagram] | PlanarDiagram | None
) -> PlanarDiagram:
    """Return a planar diagram, given by another diagram or by name.

    Args:
        incoming_data: Diagram to copy, name (e.g. ``"3_1"``), or None for an empty diagram.
        create_using: Type of the new diagram, or an existing diagram to overwrite. If None, a
            :class:`PlanarDiagram` is created.

    Returns:
        PlanarDiagram: The new (or overwritten) diagram.

    Raises:
        TypeError: If ``create_using`` is not a planar diagram or its type, or ``incoming_data`` is not supported.
        ValueError: If there is no diagram with the given name, or if an unoriented diagram is copied to
            an oriented diagram.
    """
    if create_using is None:
        create_using = PlanarDiagram
    k = create_using() if isinstance(create_using, type) else create_using
    if not isinstance(k, PlanarDiagram):
        raise TypeError("create_using is not a valid planar diagram type or instance")

    if isinstance(incoming_data, str):
        from knotpy.tables.name import diagram_from_name  # avoids a circular import

        try:
            incoming_data = diagram_from_name(incoming_data)
        except ValueError as error:
            raise ValueError(f"There is no diagram with the name {incoming_data!r}: {error}") from error

    k.clear()
    if incoming_data is None:
        return k
    if not isinstance(incoming_data, PlanarDiagram):
        raise TypeError(f"Cannot create a planar diagram from {type(incoming_data).__name__}")

    k.attr.update(incoming_data.attr)
    k.add_nodes_from(incoming_data._nodes)
    for node, node_inst in incoming_data._nodes.items():
        for position, ep in enumerate(node_inst):
            if ep is not None:
                endpoint_type = type(ep) if k.is_oriented() else Endpoint
                k.set_endpoint((node, position), tuple(ep), create_using=endpoint_type, **ep.attr)

    return k


#: Planar diagram, unoriented or oriented.
Diagram = PlanarDiagram | OrientedPlanarDiagram

#: Collections of diagrams.
DiagramCollection = list[Diagram] | set[Diagram] | tuple[Diagram, ...]
UnorientedDiagramCollection = list[PlanarDiagram] | set[PlanarDiagram] | tuple[PlanarDiagram, ...]
