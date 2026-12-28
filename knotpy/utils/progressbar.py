"""Progress of long loops, shown as a percentage."""

from __future__ import annotations

__all__ = ["bar"]
__version__ = "2.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import sys
from collections.abc import Iterable, Iterator
from typing import TypeVar

T = TypeVar("T")


def bar(iterable: Iterable[T], *, total: int | None = None, comment: str | None = None) -> Iterator[T]:
    """Loop over an iterable and show the percentage of finished items.

    Args:
        iterable: Iterable to loop over.
        total: Number of items. Can be omitted if ``iterable`` has a length.
        comment: Text shown before the percentage.

    Example::

        for k in bar(diagrams, comment="simplifying"):
            simplify(k)
    """
    total = len(iterable) if total is None else total
    text = f"{comment}: " if comment else ""
    shown = None
    for i, item in enumerate(iterable):
        percent = min(100, 100 * i // max(1, total))
        if percent != shown:
            print(f"\r{text}{percent}%", end="", file=sys.stderr, flush=True)
            shown = percent
        yield item
    print(f"\r{text}100%", file=sys.stderr, flush=True)
