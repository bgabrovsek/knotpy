"""Read diagrams from text files.

The first line of a file is the header, e.g. ``native notation``, each of the other lines is a diagram, or a set of
diagrams separated by ``&``. Empty lines and comments, which start with ``#``, are ignored.
"""

from __future__ import annotations

__all__ = [
    "DiagramReader",
    "diagram_reader",
    "load_diagrams",
    "count_lines",
    "DiagramSetReader",
    "diagram_set_reader",
    "load_diagram_sets",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import gzip
from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from knotpy.classes.planardiagram import Diagram
from knotpy.notation.dispatcher import from_notation_dispatcher
from knotpy.tables._utils import _notation_name, _open_text, _strip_comment


class _BaseDiagramReader(ABC):
    """Iterator over the lines of a file, which is closed at the end of the ``with`` block.

    Args:
        filename: Name of the file, compressed if it ends with ``.gz``.
        notation: Notation of the diagrams, see :func:`from_notation_dispatcher`. If None, it is given by the header.

    Raises:
        ValueError: If the notation is unknown, or if it is not given and the file has no header.
    """

    def __init__(self, filename: str | Path, notation: str | None = None) -> None:
        self.filename = Path(filename)
        self._file = _open_text(self.filename, "r")
        try:
            self.from_notation = from_notation_dispatcher(notation or self._read_header())
        except Exception:
            self.close()
            raise

    def _read_header(self) -> str:
        """Read the first line and return the notation."""
        header = self._file.readline().strip()
        if not header.endswith("notation"):
            raise ValueError("Missing notation header")
        return _notation_name(header)

    @abstractmethod
    def _parse_line(self, line: str) -> Any:
        """Convert a (non-empty) line."""

    def __iter__(self) -> Iterator[Any]:
        for index, line in enumerate(self._file):
            line = _strip_comment(line).strip()
            # the header is still here if the notation is given as an argument
            if line and not (index == 0 and line.endswith("notation")):
                yield self._parse_line(line)

    def close(self) -> None:
        """Close the file."""
        self._file.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()


class DiagramReader(_BaseDiagramReader):
    """Iterator over the diagrams in a file.

    Example:
        >>> with DiagramReader("knots.txt") as reader:  # doctest: +SKIP
        ...     for k in reader:
        ...         print(k)
    """

    def _parse_line(self, line: str) -> Diagram:
        return self.from_notation(line)


class DiagramSetReader(_BaseDiagramReader):
    """Iterator over the sets (lists) of diagrams in a file, one set per line."""

    def _parse_line(self, line: str) -> list[Diagram]:
        return [self.from_notation(diagram.strip()) for diagram in line.split(" & ")]


def diagram_reader(filename: str | Path, notation: str | None = None) -> Iterator[Diagram]:
    """Iterate over the diagrams in a file, see :func:`load_diagrams`."""
    with DiagramReader(filename, notation) as reader:
        yield from reader


def diagram_set_reader(filename: str | Path, notation: str | None = None) -> Iterator[list[Diagram]]:
    """Iterate over the sets of diagrams in a file, see :func:`load_diagram_sets`."""
    with DiagramSetReader(filename, notation) as reader:
        yield from reader


def load_diagrams(filename: str | Path, notation: str | None = None) -> list[Diagram]:
    """Return the diagrams from a file, e.g. saved by :func:`save_diagrams`.

    Args:
        filename: Name of the file, compressed if it ends with ``.gz``.
        notation: Notation of the diagrams, e.g. ``"native"``, ``"pd"``, or ``"plantri"``. If None, it is given by the
            header.

    Raises:
        ValueError: If the notation is unknown, or if it is not given and the file has no header.
    """
    return list(diagram_reader(filename, notation))


def load_diagram_sets(filename: str | Path, notation: str | None = None) -> list[list[Diagram]]:
    """Return the sets (lists) of diagrams from a file, e.g. saved by :func:`save_diagram_sets`.

    The arguments are the same as in :func:`load_diagrams`.
    """
    return list(diagram_set_reader(filename, notation))


def count_lines(filename: str | Path) -> int:
    """Return the number of lines, without empty lines and comments. The header counts as a line."""
    opener = gzip.open if str(filename).endswith(".gz") else open
    with opener(filename, "rb") as f:
        return sum(1 for line in f if (stripped := line.strip()) and not stripped.startswith(b"#"))
