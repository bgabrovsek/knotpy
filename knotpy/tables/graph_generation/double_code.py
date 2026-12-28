"""Readers for Plantri's embedding-preserving reference formats."""

from __future__ import annotations

__all__ = ["from_double_code_line"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import Counter

from .dart_map import DartMap


def _cyclic_word(word: str) -> str:
    return min(word[i:] + word[:i] for i in range(len(word)))


def from_double_code_line(line: str) -> DartMap:
    """Read one ASCII double-code line (Plantri ``-T``).

    The first number gives the vertices, followed by clockwise edge lists.
    The trailing face lists are checked against the reconstructed embedding.
    """
    parts = line.split()
    if not parts:
        raise ValueError("Empty double-code line")
    vertices = int(parts[0])
    if vertices < 1 or len(parts) < vertices + 2:
        raise ValueError("Truncated double-code line")
    rows = parts[1:vertices + 1]
    faces = int(parts[vertices + 1])
    if len(parts) != vertices + faces + 2:
        raise ValueError("Wrong number of double-code face lists")
    darts: dict[str, int] = {}
    origins = []
    rotations = []
    for vertex, labels in enumerate(rows):
        row = []
        for label in labels:
            if label not in darts:
                dart = len(origins)
                darts[label] = dart
                origins.extend((vertex, -1))
            else:
                dart = darts[label] ^ 1
                if origins[dart] != -1:
                    raise ValueError(f"Edge {label!r} occurs more than twice")
                origins[dart] = vertex
            row.append(dart)
        rotations.append(tuple(row))
    if any(origin < 0 for origin in origins):
        raise ValueError("Unpaired double-code edge")
    graph = DartMap(tuple(rotations), tuple(origins))
    graph.validate()
    actual_faces = graph.faces()
    if len(actual_faces) != faces:
        raise ValueError("Face count does not match double code")
    edge_labels = {dart >> 1: label for row, labels in zip(graph.rotations, rows)
                   for dart, label in zip(row, labels)}
    expected = Counter(map(_cyclic_word, parts[vertices + 2:]))
    actual = Counter(_cyclic_word("".join(edge_labels[dart >> 1] for dart in reversed(face)))
                     for face in actual_faces)
    if expected != actual:
        raise ValueError("Face lists do not match double-code embedding")
    return graph
