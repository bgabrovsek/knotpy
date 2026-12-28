"""Streaming Plantri-format output from the native KnotPy graph API."""

from __future__ import annotations

__all__ = ["write_planar_graphs"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Callable
from typing import BinaryIO, TextIO

from knotpy.classes.planardiagram import PlanarDiagram

from .generate import count_planar_graphs, generate_planar_graphs
from .formats import (
    EDGE_HEADER, GRAPH6_HEADER, PLANAR_HEADER, SPARSE6_HEADER,
    to_ascii_code, to_double_code, to_edge_code, to_graph6, to_planar_code, to_sparse6,
)
from .dart_map import DartMap
from .statistics import OutputStatistics

_ENCODERS = {
    "planar_code": to_planar_code,
    "edge_code": to_edge_code,
    "ascii": to_ascii_code,
    "double_code": to_double_code,
    "graph6": to_graph6,
    "sparse6": to_sparse6,
}
_HEADERS = {
    "planar_code": PLANAR_HEADER,
    "edge_code": EDGE_HEADER,
    "graph6": GRAPH6_HEADER,
    "sparse6": SPARSE6_HEADER,
}


def _disk_rooted_map(diagram: PlanarDiagram) -> DartMap:
    """Make the first directed edge border the marked outer face."""
    graph = DartMap.from_diagram(diagram)
    if "outer_face" not in diagram.attr:
        return graph
    names = list(diagram.nodes)
    vertex_ids = {name: index for index, name in enumerate(names)}
    endpoint = diagram.attr["outer_face"][0]
    vertex, position = endpoint
    old_vertex = vertex_ids[vertex]
    opposite = graph.rotations[old_vertex][len(graph.rotations[old_vertex]) - 1 - position]
    root = opposite ^ 1
    root_vertex = graph.origins[root]
    labels = {root_vertex: 0}
    order = [root_vertex]
    anchors = {root_vertex: root}
    rows = []
    for vertex in order:
        row = graph.rotations[vertex]
        offset = row.index(anchors[vertex])
        rotated = row[offset:] + row[:offset]
        rows.append(rotated)
        for dart in rotated:
            neighbor = graph.head(dart)
            if neighbor not in labels:
                labels[neighbor] = len(labels)
                anchors[neighbor] = dart ^ 1
                order.append(neighbor)
    if len(order) != graph.order:
        raise ValueError("disk diagram is disconnected")
    origins = tuple(labels[vertex] if vertex >= 0 else -1 for vertex in graph.origins)
    rooted = DartMap(tuple(rows), origins)
    rooted.validate()
    return rooted


def write_planar_graphs(
    output: BinaryIO | TextIO | None,
    vertices: int,
    *,
    format: str = "planar_code",
    header: bool | None = None,
    filter_fn: Callable[[PlanarDiagram], bool] | None = None,
    statistics: OutputStatistics | None = None,
    **options,
) -> int:
    """Write generated graphs in a Plantri format and return the count.

    ``format="none"`` counts without output, corresponding to ``-u``.
    ``filter_fn`` receives each KnotPy diagram before it is encoded.
    ``statistics`` records accepted diagrams in this same pass.
    """
    if format not in (*_ENCODERS, "none"):
        raise ValueError(f"unknown Plantri output format: {format}")
    if header is None:
        header = format in ("planar_code", "edge_code")
    if header and format not in _HEADERS:
        raise ValueError(f"format {format!r} has no header")
    if format == "none" and filter_fn is None and statistics is None:
        return count_planar_graphs(vertices, **options)
    if format != "none" and output is None:
        raise ValueError("output stream is required unless format='none'")
    if header:
        output.write(_HEADERS[format])
    count = 0
    for diagram in generate_planar_graphs(vertices, **options):
        if filter_fn is not None and not filter_fn(diagram):
            continue
        if statistics is not None:
            statistics.record(diagram, dual=options.get("dual", False))
        if format != "none":
            graph = _disk_rooted_map(diagram)
            code = _ENCODERS[format](graph)
            output.write(code if isinstance(code, bytes) else code + "\n")
        count += 1
    return count
