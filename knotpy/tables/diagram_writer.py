"""Write diagrams to text files. The format is described in :mod:`knotpy.tables.diagram_reader`."""

from __future__ import annotations

__all__ = ["DiagramWriter", "save_diagrams", "DiagramSetWriter", "save_diagram_sets"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from abc import ABC
from collections.abc import Iterable
from pathlib import Path

from knotpy.classes.planardiagram import Diagram
from knotpy.notation.dispatcher import to_notation_dispatcher
from knotpy.tables._utils import _open_text


class _BaseDiagramWriter(ABC):
    """Write the header and the comment, the file is closed at the end of the ``with`` block.

    Args:
        filename: Name of the file, compressed if it ends with ``.gz``. An existing file is overwritten.
        notation: Notation of the diagrams, see :func:`to_notation_dispatcher`.
        comment: Comment at the beginning of the file, it can have more lines.

    Raises:
        ValueError: If the notation is unknown.
    """

    def __init__(self, filename: str | Path, notation: str = "native", comment: str | None = None) -> None:
        self.filename = Path(filename)
        self.to_notation = to_notation_dispatcher(notation)  # before the file is overwritten
        self.file = _open_text(self.filename, "w")
        self.file.write(f"{notation} notation\n")
        if comment:
            for line in comment.strip().split("\n"):
                self.write_comment(line)

    def write_comment(self, comment: str) -> None:
        """Write a one-line comment."""
        self.file.write(f"# {comment}\n")

    def close(self) -> None:
        """Close the file."""
        self.file.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()


class DiagramWriter(_BaseDiagramWriter):
    """Write diagrams to a file, one per line.

    Example:
        >>> with DiagramWriter("knots.txt") as writer:  # doctest: +SKIP
        ...     for k in kp.knots_generator(5):
        ...         writer.write_diagram(k)
    """

    def write_diagram(self, diagram: Diagram) -> None:
        """Write a diagram."""
        self.file.write(f"{self.to_notation(diagram)}\n")

    def write_diagrams(self, diagrams: Iterable[Diagram]) -> None:
        """Write multiple diagrams."""
        for diagram in diagrams:
            self.write_diagram(diagram)


class DiagramSetWriter(_BaseDiagramWriter):
    """Write sets of diagrams to a file, one set per line."""

    def write_diagram_set(self, diagram_set: Iterable[Diagram]) -> None:
        """Write a set of diagrams, separated by ``&``."""
        self.file.write(" & ".join(str(self.to_notation(diagram)) for diagram in diagram_set) + "\n")


def save_diagrams(
    filename: str | Path, diagrams: Iterable[Diagram], notation: str = "native", comment: str | None = None
) -> None:
    """Save diagrams to a file, one per line. If there are no diagrams (an empty list), the file is not written.

    Args:
        filename: Name of the file, compressed if it ends with ``.gz``. An existing file is overwritten.
        diagrams: Diagrams.
        notation: Notation of the diagrams, e.g. ``"native"``, ``"pd"``, or ``"plantri"``. Only the native notation
            keeps the attributes, like the name and the framing.
        comment: Comment at the beginning of the file, it can have more lines.

    Raises:
        ValueError: If the notation is unknown.
    """
    if not diagrams:
        return
    with DiagramWriter(filename, notation, comment) as writer:
        writer.write_diagrams(diagrams)


def save_diagram_sets(
    filename: str | Path,
    diagram_sets: Iterable[Iterable[Diagram]],
    notation: str = "native",
    comment: str | None = None,
) -> None:
    """Save sets (or lists) of diagrams to a file, one set per line.

    The arguments are the same as in :func:`save_diagrams`, but the file is also written if there are no sets.
    """
    with DiagramSetWriter(filename, notation, comment) as writer:
        for diagram_set in diagram_sets:
            writer.write_diagram_set(diagram_set)
