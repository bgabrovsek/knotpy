"""Helper functions for the tables."""

from __future__ import annotations

import gzip
import re
from collections.abc import Callable, Collection, Iterable
from pathlib import Path
from typing import Any, TextIO

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.symmetry import flip, mirror as mirror_diagram
from knotpy.classes.freezing import lock, unfreeze
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister.simplify import simplify_decreasing
from knotpy.reidemeister.space import crossing_non_increasing_space

_COMMENT = re.compile(r"(?:^|(?<=\s))#")


def _open_text(filename: str | Path, mode: str, newline: str | None = None) -> TextIO:
    """Open a text file, or a compressed one if the name ends with ``.gz``. The mode is ``"r"`` or ``"w"``."""
    opener = gzip.open if str(filename).endswith(".gz") else open
    # utf-8-sig ignores the byte order mark, which some editors add at the beginning of the file
    return opener(filename, mode + "t", encoding="utf-8-sig" if mode == "r" else "utf-8", newline=newline)


def _strip_comment(line: str) -> str:
    """Remove the comment and the whitespace at the end of a line.

    A comment starts with ``#`` at the beginning of the line or after a space, but not inside quotes. So the names of
    connected sums, e.g. ``3_1#4_1``, are not comments.
    """
    if "#" in line:
        for match in _COMMENT.finditer(line):
            before = line[:match.start()]
            if before.count("'") % 2 == 0 and before.count('"') % 2 == 0:
                return before.rstrip()
    return line.rstrip()


def _notation_name(header: str) -> str:
    """Return the notation from a header, e.g. "condensed pd" from "condensed pd notation"."""
    return header.strip().removesuffix("notation").strip().lower()


def _named(k: Diagram, name: str) -> Diagram:
    """Set the name and return the diagram."""
    k.name = name
    return k


def _without_attributes(k: Diagram) -> Diagram:
    """Return a copy without attributes (name, framing, colors, ...)."""
    k = unfreeze(k, inplace=False)
    k.attr.clear()
    for node in k.nodes:
        k.nodes[node].attr.clear()
    for ep in k.endpoints:
        ep.attr.clear()
    return k


def _selected_crossings(crossings: int | Iterable[int] | None, available: Collection[int], kind: str) -> list[int]:
    """Return the crossing numbers as a list, by default all the available ones.

    Raises:
        ValueError: If a crossing number is negative or larger than the available ones.
    """
    if crossings is None:
        return list(available)
    crossings = [crossings] if isinstance(crossings, int) else list(crossings)
    if too_large := [n for n in crossings if n > max(available)]:
        raise ValueError(
            f"Only {kind} with up to {max(available)} crossings are supported (got: {min(too_large)})"
        )
    if any(n < 0 for n in crossings):
        raise ValueError(f"{kind.capitalize()} with a negative number of crossings are not supported")
    return crossings


def _diagram_from_entry(entry: dict[str, Any], name: str, mirror: bool) -> Diagram:
    """Return a named diagram from an entry ``{"diagram": diagram, "symmetry": "chiral" or "amphicheiral"}``."""
    if mirror and entry["symmetry"] == "chiral":
        return _named(canonical(mirror_diagram(entry["diagram"], inplace=False)), name)
    return _named(unfreeze(entry["diagram"], inplace=False), name)


def _index_up_to_symmetry(entries: Iterable[tuple[str, dict[str, Any]]]) -> dict[Diagram, tuple[str, bool]]:
    """Return the dictionary {canonical diagram: (name, is mirror)} of the pairs (name, entry).

    Each diagram is also given as seen from the other side (:func:`flip`). The mirror image of an amphicheiral diagram
    is not marked as a mirror image.
    """
    index: dict[Diagram, tuple[str, bool]] = {}
    for name, entry in entries:
        k = _without_attributes(entry["diagram"])
        for variant, is_mirror in ((k, False), (mirror_diagram(k, inplace=False), entry["symmetry"] == "chiral")):
            for side in (variant, flip(variant, inplace=False)):
                index.setdefault(lock(canonical(side)), (name, is_mirror))
    return index


def _find_in_table(k: Diagram, lookup: Callable[[Diagram], str | None]) -> tuple[str | None, Diagram]:
    """Search for a diagram, its simplification, and the diagrams obtained by moves that do not add crossings.

    Returns:
        Pair (name or None, simplified diagram).
    """
    if (name := lookup(k)) is not None:
        return name, k
    k = simplify_decreasing(k, inplace=False)
    if (name := lookup(k)) is not None:
        return name, k
    space = sorted(crossing_non_increasing_space(k, greediness=1))
    return next((name for diagram in space if (name := lookup(diagram)) is not None), None), space[0]
