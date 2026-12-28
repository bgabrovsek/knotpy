"""Plantri-compatible graph encodings for compact dart maps and KnotPy diagrams."""

from __future__ import annotations

__all__ = ["to_planar_code", "from_planar_code", "iter_planar_code", "to_ascii_code", "from_ascii_code",
           "to_edge_code",
           "from_edge_code", "iter_edge_code", "to_double_code", "to_graph6", "to_sparse6"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import defaultdict
from collections.abc import Iterator
from itertools import product

from knotpy.classes.planardiagram import PlanarDiagram

from .dart_map import DartMap

PLANAR_HEADER = b">>planar_code<<"
EDGE_HEADER = b">>edge_code<<"
GRAPH6_HEADER = ">>graph6<<"
SPARSE6_HEADER = ">>sparse6<<"


def _as_map(graph: DartMap | PlanarDiagram) -> DartMap:
    return graph if isinstance(graph, DartMap) else DartMap.from_diagram(graph)


def _planar_rows(graph: DartMap) -> tuple[tuple[int, ...], ...]:
    """Rotate rows to Plantri's first-parallel-edge pairing convention."""
    rows = [list(row) for row in graph.rotations]
    for vertex in range(1, graph.order):
        neighbors = [graph.head(dart) for dart in rows[vertex] if graph.head(dart) != vertex]
        if not neighbors:
            continue
        least = min(neighbors)
        first = next(dart for dart in rows[least] if graph.head(dart) == vertex)
        anchor = first ^ 1
        row = rows[vertex]
        at = row.index(anchor)
        rows[vertex] = row[at:] + row[:at]
    return tuple(map(tuple, rows))


def to_planar_code(graph: DartMap | PlanarDiagram, *, header: bool = False) -> bytes:
    """Encode one map in planar code (orders up to 255 vertices)."""
    graph = _as_map(graph)
    if not 1 <= graph.order <= 255:
        raise ValueError("one-byte planar code requires 1..255 vertices")
    body = bytearray((graph.order,))
    for row in _planar_rows(graph):
        body.extend(graph.head(dart) + 1 for dart in row)
        body.append(0)
    return (PLANAR_HEADER if header else b"") + body


def from_planar_code(data: bytes) -> DartMap:
    """Decode one planar-code record, including parallel edges and single loops."""
    if data.startswith(PLANAR_HEADER):
        data = data[len(PLANAR_HEADER):]
    if not data:
        raise ValueError("empty planar code")
    vertices = data[0]
    if vertices == 0:
        raise ValueError("extended planar code is not supported")
    rows: list[list[int]] = []
    position = 1
    for _ in range(vertices):
        end = data.find(b"\0", position)
        if end < 0:
            raise ValueError("truncated planar-code record")
        row = [value - 1 for value in data[position:end]]
        if any(value < 0 or value >= vertices for value in row):
            raise ValueError("invalid planar-code neighbor")
        rows.append(row)
        position = end + 1
    if position != len(data):
        raise ValueError("trailing planar-code data")

    slots: dict[tuple[int, int], list[int]] = defaultdict(list)
    for u, row in enumerate(rows):
        for index, v in enumerate(row):
            slots[u, v].append(index)
    fixed: list[tuple[tuple[int, int], tuple[int, int]]] = []
    alternatives: list[list[list[tuple[tuple[int, int], tuple[int, int]]]]] = []
    for u in range(vertices):
        for v in range(u, vertices):
            forward = slots[u, v]
            if u == v:
                if len(forward) > 2:
                    raise ValueError("planar code does not distinguish multiple loops at one vertex; use edge code")
                if len(forward) % 2:
                    raise ValueError("unpaired loop")
                fixed.extend([((u, forward[0]), (u, forward[1]))] if forward else [])
            else:
                backward = slots[v, u]
                if len(forward) != len(backward):
                    raise ValueError("asymmetric planar-code neighbors")
                if not forward:
                    continue
                shifts = (0,) if u == min(rows[v]) else range(len(forward))
                options = [[((u, forward[i]), (v, backward[(shift - i) % len(forward)]))
                            for i in range(len(forward))] for shift in shifts]
                if len(options) == 1:
                    fixed.extend(options[0])
                else:
                    alternatives.append(options)
    for selected in product(*alternatives):
        darts: dict[tuple[int, int], int] = {}
        origins: list[int] = []
        for ends in (*fixed, *(pair for group in selected for pair in group)):
            (u, i), (v, j) = ends
            dart = len(origins)
            darts[u, i] = dart
            darts[v, j] = dart ^ 1
            origins.extend((u, v))
        rotations = tuple(tuple(darts[u, i] for i in range(len(row))) for u, row in enumerate(rows))
        graph = DartMap(rotations, tuple(origins))
        try:
            graph.validate()
        except ValueError:
            continue
        return graph
    raise ValueError("planar-code neighbors do not describe a spherical map")


def iter_planar_code(data: bytes) -> Iterator[DartMap]:
    """Read a concatenated planar-code file, with an optional header."""
    if data.startswith(PLANAR_HEADER):
        data = data[len(PLANAR_HEADER):]
    position = 0
    while position < len(data):
        vertices = data[position]
        if vertices == 0:
            raise ValueError("extended planar code is not supported")
        end = position + 1
        for _ in range(vertices):
            end = data.find(b"\0", end)
            if end < 0:
                raise ValueError("truncated planar-code file")
            end += 1
        yield from_planar_code(data[position:end])
        position = end


def to_ascii_code(graph: DartMap | PlanarDiagram) -> str:
    """Encode clockwise neighbor lists as Plantri's ``-a`` text line."""
    graph = _as_map(graph)
    if graph.order > 26:
        raise ValueError("ASCII code uses single-letter names and supports at most 26 vertices")
    rows = ["".join(chr(97 + graph.head(dart)) for dart in row) for row in _planar_rows(graph)]
    return f"{graph.order} {','.join(rows)}"


def from_ascii_code(line: str) -> DartMap:
    """Decode one Plantri ``-a`` line using planar-code incidence rules."""
    try:
        order_text, body = line.strip().split(maxsplit=1)
        order = int(order_text)
    except ValueError as exc:
        raise ValueError("invalid ASCII-code line") from exc
    rows = body.split(",")
    if not 1 <= order <= 26 or len(rows) != order:
        raise ValueError("invalid ASCII-code order or row count")
    data = bytes((order,)) + b"".join(bytes(ord(char) - 96 for char in row) + b"\0" for row in rows)
    return from_planar_code(data)


def to_edge_code(graph: DartMap | PlanarDiagram, *, header: bool = False) -> bytes:
    """Encode one map in unambiguous binary edge code."""
    graph = _as_map(graph)
    labels: dict[int, int] = {}
    body = bytearray()
    for vertex, row in enumerate(graph.rotations):
        for dart in row:
            edge = dart >> 1
            if edge not in labels:
                labels[edge] = len(labels)
            body.append(labels[edge])
        if vertex + 1 < graph.order:
            body.append(255)
    if len(labels) > 255 or len(body) > 65535:
        raise ValueError("edge code supports at most 255 edges and 65535 body bytes")
    prefix = bytes((len(body),)) if len(body) < 256 else bytes((0, 0x21)) + len(body).to_bytes(2, "big")
    return (EDGE_HEADER if header else b"") + prefix + body


def from_edge_code(data: bytes) -> DartMap:
    """Decode one edge-code record, preserving loops and parallel edges."""
    if data.startswith(EDGE_HEADER):
        data = data[len(EDGE_HEADER):]
    if not data:
        raise ValueError("empty edge code")
    if data[0]:
        length, start = data[0], 1
    elif len(data) >= 4 and data[1] == 0x21:
        length, start = int.from_bytes(data[2:4], "big"), 4
    else:
        raise ValueError("unsupported edge-code header")
    if len(data) != start + length:
        raise ValueError("edge-code body length does not match header")
    rows = data[start:].split(b"\xff")
    occurrences: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for u, row in enumerate(rows):
        for index, edge in enumerate(row):
            occurrences[edge].append((u, index))
    if set(occurrences) != set(range(len(occurrences))):
        raise ValueError("edge numbers are not consecutive")
    darts: dict[tuple[int, int], int] = {}
    origins: list[int] = []
    for edge in range(len(occurrences)):
        ends = occurrences[edge]
        if len(ends) != 2:
            raise ValueError("edge number must occur exactly twice")
        dart = len(origins)
        darts[ends[0]] = dart
        darts[ends[1]] = dart ^ 1
        origins.extend((ends[0][0], ends[1][0]))
    graph = DartMap(tuple(tuple(darts[u, i] for i in range(len(row))) for u, row in enumerate(rows)),
                    tuple(origins))
    graph.validate()
    return graph


def iter_edge_code(data: bytes) -> Iterator[DartMap]:
    """Read concatenated edge-code records with an optional header."""
    if data.startswith(EDGE_HEADER):
        data = data[len(EDGE_HEADER):]
    position = 0
    while position < len(data):
        if data[position]:
            length, header_length = data[position], 1
        elif position + 4 <= len(data) and data[position + 1] == 0x21:
            length = int.from_bytes(data[position + 2:position + 4], "big")
            header_length = 4
        else:
            raise ValueError("unsupported edge-code header")
        end = position + header_length + length
        yield from_edge_code(data[position:end])
        position = end


def to_double_code(graph: DartMap | PlanarDiagram) -> str:
    """Encode vertex and face rotations with lettered edges (Plantri ``-T``)."""
    graph = _as_map(graph)
    labels: dict[int, str] = {}
    rows = []
    for row in graph.rotations:
        encoded = []
        for dart in row:
            edge = dart >> 1
            if edge not in labels:
                if len(labels) >= 62:
                    raise ValueError("printable double code supports at most 62 edges")
                labels[edge] = chr(65 + len(labels))
            encoded.append(labels[edge])
        rows.append("".join(encoded))
    faces = ["".join(labels[dart >> 1] for dart in reversed(face)) for face in graph.faces()]
    return " ".join((str(graph.order), *rows, str(len(faces)), *faces))


def _order_code(vertices: int) -> str:
    if vertices <= 62:
        return chr(vertices + 63)
    if vertices > 262143:
        raise ValueError("graph6/sparse6 order exceeds 262143")
    return "~" + "".join(chr(63 + ((vertices >> shift) & 63)) for shift in (12, 6, 0))


def _bit_chars(bits: list[int], *, pad: int = 0) -> str:
    bits.extend([pad] * (-len(bits) % 6))
    return "".join(chr(63 + sum(bit << (5 - index) for index, bit in enumerate(bits[i:i + 6])))
                   for i in range(0, len(bits), 6))


def to_graph6(graph: DartMap | PlanarDiagram, *, header: bool = False) -> str:
    """Encode the underlying simple graph, discarding loops and multiplicity."""
    graph = _as_map(graph)
    edges = {tuple(sorted((graph.origins[dart], graph.head(dart))))
             for dart in range(0, len(graph.origins), 2) if graph.origins[dart] >= 0}
    bits = [int((u, v) in edges) for v in range(1, graph.order) for u in range(v)]
    return (GRAPH6_HEADER if header else "") + _order_code(graph.order) + _bit_chars(bits)


def to_sparse6(graph: DartMap | PlanarDiagram, *, header: bool = False) -> str:
    """Encode the abstract multigraph, retaining loops and parallel edges."""
    graph = _as_map(graph)
    edges = []
    for vertex, row in enumerate(_planar_rows(graph)):
        loop_count = 0
        for dart in row:
            neighbor = graph.head(dart)
            if neighbor == vertex:
                loop_count += 1
            if neighbor < vertex or (neighbor == vertex and loop_count % 2):
                edges.append((neighbor, vertex))
    width = max(1, (graph.order - 1).bit_length())
    bits: list[int] = []
    last = 0

    def append(bit: int, value: int) -> None:
        bits.append(bit)
        bits.extend((value >> shift) & 1 for shift in reversed(range(width)))

    for u, v in edges:
        if v == last:
            append(0, u)
        else:
            append(1, v if v > last + 1 else u)
            if v > last + 1:
                append(0, u)
            last = v
    return (SPARSE6_HEADER if header else "") + ":" + _order_code(graph.order) + _bit_chars(bits, pad=1)
