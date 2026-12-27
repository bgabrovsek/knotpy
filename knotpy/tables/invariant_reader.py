"""Read tables of invariants from CSV files.

A table has the column ``name``, or a column with diagrams, e.g. ``native notation``. Empty lines and comments, which
start with ``#``, are ignored.
"""

from __future__ import annotations

__all__ = ["load_invariant_table"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import csv
from collections.abc import Callable, Iterable, Iterator
from functools import partial
from pathlib import Path
from typing import Any

import sympy as sp

from knotpy.classes.freezing import lock
from knotpy.classes.planardiagram import Diagram
from knotpy.invariants._symbols import SYMBOL_LOCALS
from knotpy.notation.dispatcher import from_notation_dispatcher
from knotpy.notation.native import from_knotpy_notation
from knotpy.tables._utils import _notation_name, _open_text, _strip_comment
from knotpy.utils.dict_utils import LazyDict


def _clean_csv_lines(file: Iterable[str]) -> Iterator[str]:
    """Iterate over the lines without empty lines and comments."""
    for line in file:
        if line := _strip_comment(line):
            yield line + "\n"


def _eval_diagram(value: str) -> Diagram:
    """Return the (locked) diagram from the native notation."""
    return lock(from_knotpy_notation(value))


def _eval_diagram_symmetry_dict(row: dict[str, str]) -> dict[str, Any]:
    """Return the diagram and the symmetry type from a row of the knot or theta table."""
    return {"diagram": _eval_diagram(row["native notation"]), "symmetry": row["symmetry"]}


def _eval_poly(value: str) -> sp.Expr:
    """Return the polynomial from a string."""
    return sp.sympify(value, locals=SYMBOL_LOCALS)


def _evaluate_value(field_name: str, value: str) -> Any:
    """Return the diagram, None, string, integer, or SymPy expression from a cell of the table.

    Words, e.g. ``fully amphicheiral``, values with an underscore, e.g. ``3_1``, and everything that is not a SymPy
    expression are left as strings.
    """
    value = value.strip()
    if "notation" in field_name.lower():
        return lock(from_notation_dispatcher(_notation_name(field_name))(value))
    if value.lower() == "none":
        return None
    if "_" in value or (len(value) > 1 and value.replace(" ", "").isalpha()):
        return value
    if value.lstrip("-").isdigit():
        return int(value)
    try:
        return _eval_poly(value)
    except Exception:  # sympify raises different types of errors
        return value


def _evaluate_dictionary(row: dict[str, str]) -> dict[str, Any]:
    """Evaluate the values of a row. The column with diagrams is renamed to ``diagram``."""
    return {
        "diagram" if "notation" in field_name else field_name: _evaluate_value(field_name, value)
        for field_name, value in row.items()
    }


def load_invariant_table(
    filename: str | Path, evaluate: bool = True, only_field_name: str | None = None
) -> dict[str | Diagram, Any]:
    """Return the table of invariants from a CSV file, e.g. saved by :func:`save_invariant_table`.

    Args:
        filename: Name of the file, compressed if it ends with ``.gz``.
        evaluate: If True, convert the values to (locked) diagrams, integers, and SymPy expressions. If False, the
            values are strings.
        only_field_name: If given, read only this column.

    Returns:
        dict: ``{name: {column: value}}``, or ``{name: value}`` if ``only_field_name`` is given. If there is no
        column ``name``, the keys are diagrams.

    Raises:
        ValueError: If there is neither a column with names nor a column with diagrams, or if the column
            ``only_field_name`` does not exist.
    """
    with _open_text(filename, "r") as f:
        reader = csv.DictReader(_clean_csv_lines(f))
        columns = reader.fieldnames
        if not columns:
            return {}
        if only_field_name is not None and only_field_name not in columns:
            raise ValueError(f"Cannot find column '{only_field_name}'")

        key_column = "name" if "name" in columns else next((name for name in columns if "notation" in name), None)
        if key_column is None:
            raise ValueError(
                "The table does not contain a column named 'name' or a column containing the string 'notation'"
            )

        table = {}
        for row in reader:
            key = row.pop(key_column)
            if key_column != "name":
                key = _evaluate_value(key_column, key)
            if only_field_name is None:
                table[key] = _evaluate_dictionary(row) if evaluate else row
            else:
                value = row[only_field_name]
                table[key] = _evaluate_value(only_field_name, value) if evaluate else value
    return table


def _lazy_table(filename: Path, eval_function: Callable[[Any], Any], only_field_name: str | None = None) -> LazyDict:
    """Return a table that is read on first use. Each value is evaluated on first access."""
    return LazyDict(
        partial(load_invariant_table, filename=filename, evaluate=False, only_field_name=only_field_name),
        eval_function,
    )
