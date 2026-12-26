"""Decorator that defines all comparison operators from a single method ``_compare``."""

__all__ = ["total_ordering_from_compare"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from typing import TypeVar

T = TypeVar("T")


def total_ordering_from_compare(cls: type[T]) -> type[T]:
    """Add the operators ==, !=, <, <=, >, >= to a class with the method ``_compare``.

    The integer ``a._compare(b)`` must be negative if a < b, zero if a = b, and positive if a > b.
    If ``_compare`` raises a TypeError, the objects are not comparable. In this case, == is False and < raises
    the error. Objects of different types are never equal.

    Example::

        @total_ordering_from_compare
        class MyObject:
            def __init__(self, value):
                self.value = value

            def _compare(self, other):
                return self.value - other.value
    """

    def __eq__(self, other):
        if type(self) is not type(other):
            return NotImplemented
        try:
            return self._compare(other) == 0
        except TypeError:
            return False

    def __ne__(self, other):
        return not self == other

    def __lt__(self, other):
        return self._compare(other) < 0

    def __le__(self, other):
        return self._compare(other) <= 0

    def __gt__(self, other):
        return self._compare(other) > 0

    def __ge__(self, other):
        return self._compare(other) >= 0

    for operator in (__eq__, __ne__, __lt__, __le__, __gt__, __ge__):
        setattr(cls, operator.__name__, operator)

    return cls
