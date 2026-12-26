"""Parsers for small pieces of notation: endpoints ("a12"), arcs ("a1b5"), and rows of integers."""

from __future__ import annotations

import re

__all__ = [
    "parse_endpoint",
    "parse_arc",
    "parse_arcs",
    "parse_spaced_rows",
    "universal_list_of_lists_parser",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

_ENDPOINT_RE = re.compile(r"\s*([A-Za-z])\s*(\d+)\s*")
_ARC_RE = re.compile(_ENDPOINT_RE.pattern * 2)


def parse_endpoint(endpoint: str) -> tuple[str, int]:
    """Parse an endpoint (a letter and a number), e.g. ``"a9"`` to ``("a", 9)``.

    Raises:
        ValueError: If the format is invalid.
    """
    m = _ENDPOINT_RE.fullmatch(endpoint)
    if not m:
        raise ValueError(f"Invalid endpoint format: {endpoint!r}")
    return m[1], int(m[2])


def parse_arc(arc: str) -> tuple[tuple[str, int], tuple[str, int]]:
    """Parse an arc (two endpoints), e.g. ``"a1b5"`` to ``(("a", 1), ("b", 5))``.

    Raises:
        ValueError: If the string is not a pair of endpoints.
    """
    m = _ARC_RE.fullmatch(arc)
    if not m:
        raise ValueError(f"Invalid arc format (need exactly 2 endpoints): {arc!r}")
    return (m[1], int(m[2])), (m[3], int(m[4]))


def parse_arcs(arcs: str) -> list[tuple[tuple[str, int], tuple[str, int]]]:
    """Parse arcs separated by commas.

    Example:
        >>> parse_arcs("a6b6, a9u8")
        [(('a', 6), ('b', 6)), (('a', 9), ('u', 8))]
    """
    return [parse_arc(part) for part in arcs.split(",") if part.strip()]


def universal_list_of_lists_parser(input_str: str) -> list[list[int | str]]:
    """Parse a list of lists, written with or without brackets.

    The forms ``"[1 2 3], [4 5 6]"``, ``"(1,2,3) (4,5,6)"``, ``"1 2 3, 4 5 6"`` and ``"1 2 3; 4 5 6"``
    are equivalent. Items that are not integers are kept as strings.
    """
    s = input_str.replace("(", "[").replace(")", "]")
    groups = re.findall(r"\[([^\[\]]+)\]", s) or re.split(r"[;,]", s)

    result = []
    for group in groups:
        items = [item for item in re.split(r"[,\s]+", group) if item]
        if items:
            result.append([_int_or_str(item) for item in items])
    return result


def _int_or_str(item: str) -> int | str:
    """Return the item as an integer, if possible."""
    try:
        return int(item)
    except ValueError:
        return item


def parse_spaced_rows(data_str: str) -> list[list[int]]:
    """Parse rows of integers. Integers are separated by spaces, rows by commas or semicolons.

    Example:
        >>> parse_spaced_rows("1 2 3, 4 5 -6")
        [[1, 2, 3], [4, 5, -6]]
        >>> parse_spaced_rows("1 2 3")
        [[1, 2, 3]]
    """
    return [[int(num) for num in row.split()] for row in re.split(r"[;,]", data_str) if row.strip()]
