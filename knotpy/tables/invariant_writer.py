"""Write tables of invariants to CSV files. The format is described in :mod:`knotpy.tables.invariant_reader`."""

from __future__ import annotations

__all__ = ["InvariantTableWriter", "save_invariant_table"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import csv
from pathlib import Path
from typing import Any, TextIO

from knotpy.algorithms.attributes import clear_temporary_attributes
from knotpy.classes.freezing import unfreeze
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.notation.dispatcher import to_notation_dispatcher
from knotpy.tables._utils import _open_text


class InvariantTableWriter:
    """Write rows of invariants to an open file. The columns are given by the first row.

    Args:
        file_obj: File, opened in text mode with ``newline=""``.
        notation: Notation of the diagrams, see :func:`to_notation_dispatcher`.
        comment: Comment at the beginning of the file, it can have more lines.

    Raises:
        ValueError: If the notation is unknown.
    """

    def __init__(self, file_obj: TextIO, notation: str = "native", comment: str | None = None) -> None:
        self.file = file_obj
        self.notation_key = notation + " notation"
        self.to_notation = to_notation_dispatcher(notation)
        self.writer: csv.DictWriter | None = None
        if comment:
            for line in comment.strip().split("\n"):
                self.write_comment(line)

    def write_comment(self, comment: str) -> None:
        """Write a one-line comment."""
        self.file.write(f"# {comment}\n")

    def _diagram_to_string(self, k: Diagram) -> str:
        """Return the notation of a diagram without temporary attributes."""
        k = unfreeze(k, inplace=False)
        clear_temporary_attributes(k)
        return self.to_notation(k)

    def write_invariant(self, key: str | int | Diagram, invariant_dictionary: dict[str, Any]) -> None:
        """Write a row.

        Args:
            key: Name or diagram.
            invariant_dictionary: Dictionary {column: value}. The key ``diagram`` is used for a diagram.

        Raises:
            TypeError: If the key is not a name or a diagram.
            ValueError: If the row has a column that is not in the first row.
        """
        row = dict(invariant_dictionary)
        if isinstance(key, (str, int)):
            row["name"] = str(key)
        elif isinstance(key, PlanarDiagram):
            row["diagram"] = key
        else:
            raise TypeError(f"Invalid key type ({type(key)}); expected str or (Oriented)PlanarDiagram")

        if (k := row.pop("diagram", None)) is not None:
            row[self.notation_key] = self._diagram_to_string(k)

        if self.writer is None:
            columns = sorted(row, key=lambda column: (column != "name", column != self.notation_key))
            self.writer = csv.DictWriter(self.file, fieldnames=columns)
            self.writer.writeheader()
        self.writer.writerow({column: "None" if value is None else value for column, value in row.items()})


def save_invariant_table(
    filename: str | Path,
    table: dict[str | int | Diagram, dict[str, Any]] | list[dict[str, Any]] | tuple[dict[str, Any], ...],
    notation: str = "native",
    comment: str | None = None,
) -> None:
    """Save a table of invariants to a CSV file. If the table is empty, the file is not written.

    Args:
        filename: Name of the file, compressed if it ends with ``.gz``. An existing file is overwritten.
        table: Dictionary {name or diagram: {column: value}}, or a list of rows {column: value}, where each row has the
            key ``name`` or ``diagram``. All rows should have the same columns.
        notation: Notation of the diagrams.
        comment: Comment at the beginning of the file, it can have more lines.

    Raises:
        TypeError: If the table is not a dictionary, list, or tuple.
        ValueError: If the notation is unknown, or if a row has no key ``name`` or ``diagram``.

    Example:
        >>> table = {k.name: {"diagram": k, "jones": kp.jones(k)} for k in kp.knots(5)}  # doctest: +SKIP
        >>> save_invariant_table("jones.csv", table)  # doctest: +SKIP
    """
    if not table:
        return

    # check the arguments before the file is overwritten
    to_notation_dispatcher(notation)
    if isinstance(table, dict):
        rows = table.items()
    elif isinstance(table, (list, tuple)):
        if not all("name" in row or "diagram" in row for row in table):
            raise ValueError("The invariant list must contain dictionaries with either a 'name' or 'diagram' key.")
        rows = ((row["name"] if "name" in row else row["diagram"], row) for row in table)
    else:
        raise TypeError(f"Invalid table type ({type(table)}); should be dict, list, or tuple")

    with _open_text(filename, "w", newline="") as f:
        writer = InvariantTableWriter(f, notation, comment)
        for key, row in rows:
            writer.write_invariant(key, row)
