"""Dictionary of bounded size, used for storing intermediate results."""

from __future__ import annotations

from typing import Any, Hashable

__all__ = ["Cache"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


class Cache(dict[Hashable, Any]):
    """Dictionary with a bounded number of items and bounded key lengths.

    ``cache[key] = value`` does nothing if the key is longer than ``max_key_length`` or has no length.
    If the cache is full, the new item replaces the item with the longest key, but only if
    the new key is shorter. If the keys are diagrams, the length is the number of nodes, so
    the cache keeps the smallest diagrams.

    Args:
        max_cache_size: Maximal number of items. If 0, nothing is stored.
        max_key_length: Maximal length of a key.

    Example:
        >>> cache = Cache(max_cache_size=2, max_key_length=5)
        >>> cache["abcdef"] = 1  # too long
        >>> cache["abcd"] = 2
        >>> cache["abc"] = 3
        >>> cache["ab"] = 4  # replaces "abcd"
        >>> cache
        {'abc': 3, 'ab': 4}
    """

    def __init__(self, max_cache_size: int, max_key_length: int) -> None:
        super().__init__()
        self.max_cache_size = int(max_cache_size)
        self.max_key_length = int(max_key_length)

    def __setitem__(self, key: Hashable, value: Any) -> None:
        """Store or update an item, if the limits allow it."""
        try:
            key_length = len(key)
        except TypeError:
            return

        if self.max_cache_size <= 0 or key_length > self.max_key_length:
            return

        if key not in self and len(self) >= self.max_cache_size:
            longest_key = max(self, key=len)
            if key_length >= len(longest_key):
                return
            del self[longest_key]

        super().__setitem__(key, value)
