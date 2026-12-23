"""Import planar diagrams from Topoly's Ewing--Millett notation."""

from __future__ import annotations

import re

from knotpy.algorithms import sanity
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import PlanarDiagram

__all__ = ["from_topoly_em_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek"


_RECORD_PATTERN = re.compile(r"(\d+)([V+-])(.+)")
_ENDPOINT_PATTERN = re.compile(r"(\d+)([abcdV])")
_CROSSING_PORTS = "abcd"


def _node_name(index: int) -> str:
    """Return ``a``, ..., ``z``, ``aa``, ... for a zero-based index."""
    name = ""
    while True:
        index, remainder = divmod(index, 26)
        name = chr(ord("a") + remainder) + name
        if index == 0:
            return name
        index -= 1


def _knotpy_position(node_type: str, em_position: int, degree: int) -> int:
    """Convert a local Topoly EM position to a local KnotPy position."""
    if node_type == "V":
        return degree - 1 - em_position
    if node_type == "+":
        # Topoly's EM -> PD order for a positive crossing is [b, a, d, c].
        return (1, 0, 3, 2)[em_position]
    # Topoly's EM -> PD order for a negative crossing is [d, c, b, a].
    return (3, 2, 1, 0)[em_position]


def from_topoly_em_notation(data: str, oriented: bool = False) -> PlanarDiagram:
    """Create a planar diagram from Topoly Ewing--Millett notation.

    Topoly records are separated by semicolons. A record starts with a numeric
    node identifier followed by ``V`` for a spatial-graph vertex or ``+``/``-``
    for a classical crossing. Crossing incidences use ports ``a`` through ``d``;
    vertex incidences use ``V`` because Topoly does not number vertex endpoints.

    Node identifiers are converted, in record order, to ``a``, ``b``, ... .
    The crossing sign is encoded in the endpoint ordering using the same
    permutations as Topoly's own EM-to-PD conversion.

    Args:
        data: Topoly EM notation, for example
            ``"1V3c2V;2V1V3d;3+1V1V2V2V"``.
        oriented: Whether to construct an oriented diagram. Oriented Topoly EM
            import is currently not implemented.

    Returns:
        PlanarDiagram: Parsed, unoriented planar diagram.

    Raises:
        NotImplementedError: If ``oriented=True``.
        TypeError: If ``data`` is not a string.
        ValueError: If the notation is malformed or contains inconsistent edges.
    """
    if oriented:
        raise NotImplementedError("Oriented Topoly EM import is not implemented yet.")
    if not isinstance(data, str):
        raise TypeError("Topoly EM notation must be a string.")

    text = "".join(data.split())
    if not text:
        return PlanarDiagram()

    records: dict[int, tuple[str, list[tuple[int, str]]]] = {}
    node_order: list[int] = []

    for raw_record in text.split(";"):
        if not raw_record:
            continue

        match = _RECORD_PATTERN.fullmatch(raw_record)
        if match is None:
            raise ValueError(f"Invalid Topoly EM record: {raw_record!r}")

        node_id = int(match.group(1))
        node_type = match.group(2)
        connection_text = match.group(3)
        connections = [
            (int(remote_id), remote_port)
            for remote_id, remote_port in _ENDPOINT_PATTERN.findall(connection_text)
        ]

        reconstructed = "".join(
            f"{remote_id}{remote_port}" for remote_id, remote_port in connections
        )
        if reconstructed != connection_text:
            raise ValueError(f"Invalid endpoint list in Topoly EM record: {raw_record!r}")
        if node_id in records:
            raise ValueError(f"Duplicate Topoly EM node: {node_id}")
        if node_type != "V" and len(connections) != 4:
            raise ValueError(f"Crossing {node_id} must have exactly four endpoints.")

        records[node_id] = node_type, connections
        node_order.append(node_id)

    if not records:
        return PlanarDiagram()

    node_names = {node_id: _node_name(index) for index, node_id in enumerate(node_order)}
    port_to_position = {port: position for position, port in enumerate(_CROSSING_PORTS)}
    paired: dict[tuple[int, int], tuple[int, int]] = {}

    def endpoint_descriptor(node_id: int, em_position: int) -> tuple[int, str]:
        node_type, _ = records[node_id]
        return node_id, "V" if node_type == "V" else _CROSSING_PORTS[em_position]

    for node_id in node_order:
        _, connections = records[node_id]
        for em_position, (remote_id, remote_port) in enumerate(connections):
            endpoint = node_id, em_position
            if endpoint in paired:
                continue
            if remote_id not in records:
                raise ValueError(f"Endpoint refers to missing Topoly EM node {remote_id}.")

            remote_type, remote_connections = records[remote_id]
            expected_back_reference = endpoint_descriptor(node_id, em_position)

            if remote_port in port_to_position:
                if remote_type == "V":
                    raise ValueError(f"Vertex {remote_id} cannot have port {remote_port!r}.")
                remote_endpoint = remote_id, port_to_position[remote_port]
                if remote_connections[remote_endpoint[1]] != expected_back_reference:
                    raise ValueError(
                        f"Non-reciprocal Topoly EM edge from "
                        f"{endpoint_descriptor(node_id, em_position)!r} to "
                        f"{(remote_id, remote_port)!r}."
                    )
            else:
                if remote_type != "V":
                    raise ValueError(f"Topoly EM node {remote_id} is not a vertex.")

                candidates = [
                    (remote_id, candidate_position)
                    for candidate_position, candidate_reference in enumerate(remote_connections)
                    if candidate_reference == expected_back_reference
                    and (remote_id, candidate_position) != endpoint
                    and (remote_id, candidate_position) not in paired
                ]
                if not candidates:
                    raise ValueError(
                        "Cannot find the reciprocal vertex endpoint for "
                        f"{endpoint_descriptor(node_id, em_position)!r}."
                    )
                remote_endpoint = candidates[0]

            if remote_endpoint in paired:
                raise ValueError(f"Topoly EM endpoint {remote_endpoint!r} is connected twice.")
            paired[endpoint] = remote_endpoint
            paired[remote_endpoint] = endpoint

    diagram = PlanarDiagram()

    for node_id in node_order:
        node_type, connections = records[node_id]
        diagram.add_node(
            node_for_adding=node_names[node_id],
            create_using=Vertex if node_type == "V" else Crossing,
            degree=len(connections),
        )

    for node_id in node_order:
        node_type, connections = records[node_id]
        for em_position in range(len(connections)):
            remote_id, remote_em_position = paired[(node_id, em_position)]
            remote_type, remote_connections = records[remote_id]
            diagram.set_endpoint(
                (
                    node_names[node_id],
                    _knotpy_position(node_type, em_position, len(connections)),
                ),
                (
                    node_names[remote_id],
                    _knotpy_position(
                        remote_type,
                        remote_em_position,
                        len(remote_connections),
                    ),
                ),
                create_using=Endpoint,
            )

    return diagram


if __name__ == "__main__":
    s = "1V7c4d2V;2V1V5a7d;3-6c4c4b6d;4-7b3c3b1V;5-2V6b6a7a;6+5c5b3a3d;7+5d4a1V2V"
    k = from_topoly_em_notation(s)
    print(k)
    from knotpy import sanity_check, draw
    print(sanity_check(k))

    draw(k)