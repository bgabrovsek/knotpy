"""Power sets and leveled sets."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from itertools import chain, combinations
from typing import Generic, TypeVar

__all__ = ["powerset", "LeveledSet"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

T = TypeVar("T")  # type of items
I = TypeVar("I")  # type of stored items (often str)


def powerset(iterable: Iterable[T]) -> Iterator[tuple[T, ...]]:
    """Iterate over all subsets, as tuples ordered by size.

    Example:
        >>> list(powerset([1, 2, 3]))
        [(), (1,), (2,), (3,), (1, 2), (1, 3), (2, 3), (1, 2, 3)]
    """
    s = list(iterable)
    return chain.from_iterable(combinations(s, r) for r in range(len(s) + 1))


class LeveledSet(Generic[T, I]):
    """Disjoint union of sets L₀, L₁, L₂, ..., called levels.

    New items are added to the last level, unless they already appear in any of the levels. This is
    useful for exploring a space step by step, e.g. L₀ is a set of diagrams and Lₙ₊₁ are the new diagrams
    obtained from Lₙ by one Reidemeister move.

    Items can be stored in a compact form (e.g. as strings) if both conversion functions are given.

    Args:
        items: Items of level 0, or a single (non-iterable) item.
        to_string: Function that converts an item to its stored form.
        from_string: Inverse of ``to_string``.

    Example:
        >>> ls = LeveledSet([1, 2])
        >>> ls.new_level([2, 3])
        >>> ls.level_sizes()
        (2, 1)
    """

    def __init__(
        self,
        items: Iterable[T] | T | None = None,
        to_string: Callable[[T], I] | None = None,
        from_string: Callable[[I], T] | None = None,
    ) -> None:
        self._use_conversion = to_string is not None and from_string is not None
        self._to_string = to_string
        self._from_string = from_string
        self._levels: list[set[I | T]] = []
        self._global_set: set[I | T] = set()
        self.new_level(items)

    # Levels

    def number_of_levels(self) -> int:
        """Return the number of levels."""
        return len(self._levels)

    def level_sizes(self) -> tuple[int, ...]:
        """Return the number of items in each level."""
        return tuple(len(level) for level in self._levels)

    def number_of_items(self) -> int:
        """Return the number of items in all levels."""
        return len(self._global_set)

    def _level(self, level: int) -> set[I | T]:
        """Return the stored items of a level."""
        if not -len(self._levels) <= level < len(self._levels):
            raise IndexError(f"Level {level} out of range.")
        return self._levels[level]

    def is_level_empty(self, level: int) -> bool:
        """Return True if the level is empty. The index can be negative, as in lists."""
        return not self._level(level)

    def new_level(self, items: Iterable[T] | T | None = None) -> None:
        """Start a new level and add the items to it.

        If the last level is empty, it is used instead of a new one.

        Args:
            items: Iterable of items, or a single item. A string is a single item.
        """
        if not self._levels or self._levels[-1]:
            self._levels.append(set())

        if items is None:
            return
        if isinstance(items, Iterable) and not isinstance(items, (str, bytes)):
            self.extend(items)
        else:
            self.add(items)

    def remove_empty_levels(self) -> None:
        """Remove empty levels at the end."""
        while self._levels and not self._levels[-1]:
            self._levels.pop()

    def iter_level(self, level: int) -> Iterator[T]:
        """Iterate over the items of a level. The index can be negative, as in lists.

        The items are fixed at the time of the call, so new items can be added during the iteration.
        """
        return (self._out(s) for s in tuple(self._level(level)))

    # Conversion

    def _in(self, item: T) -> T | I:
        """Return the stored form of an item."""
        return self._to_string(item) if self._use_conversion else item

    def _out(self, item: T | I) -> T:
        """Return the item from its stored form."""
        return self._from_string(item) if self._use_conversion else item

    # Items

    def add(self, item: T) -> None:
        """Add an item to the last level, if it does not appear in any level."""
        stored = self._in(item)
        if stored not in self._global_set:
            if not self._levels:
                self._levels.append(set())
            self._levels[-1].add(stored)
            self._global_set.add(stored)

    def extend(self, items: Iterable[T]) -> None:
        """Add multiple items to the last level."""
        for item in items:
            self.add(item)

    def contains(self, item: T) -> bool:
        """Return True if the item appears in any level."""
        return self._in(item) in self._global_set

    def __iter__(self) -> Iterator[T]:
        """Iterate over the items of all levels."""
        return (self._out(s) for s in self._global_set)

    # Set operations (levels are ignored)

    def union(self, other: LeveledSet[T, I]) -> set[T]:
        """Return the union as a set."""
        return {self._out(x) for x in self._global_set | other._global_set}

    def intersection(self, other: LeveledSet[T, I], evaluate: bool = True) -> set[T | I]:
        """Return the intersection as a set. If ``evaluate`` is False, the items are left in the stored form."""
        common = self._global_set & other._global_set
        return {self._out(x) for x in common} if evaluate else common

    def difference(self, other: LeveledSet[T, I]) -> set[T]:
        """Return the difference as a set."""
        return {self._out(x) for x in self._global_set - other._global_set}

    def isdisjoint(self, other: LeveledSet[T, I]) -> bool:
        """Return True if the intersection is empty."""
        return self._global_set.isdisjoint(other._global_set)
